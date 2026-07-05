from fastapi import APIRouter, Depends, HTTPException, Header, Path
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import uuid

from ..database import SessionLocal, Payment, PaymentAllocation, Invoice, Customer, JournalEntry
from ..schemas import PaymentCreate, PaymentResponse
from ..accounting import AccountingEngine
from ..utils.audit import AuditLogger
from ..utils.idempotency import IdempotencyHandler
from ..utils.currency import CurrencyConverter

router = APIRouter(prefix="/payments", tags=["Payments"])
idempotency_handler = IdempotencyHandler()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/", response_model=PaymentResponse, status_code=201)
def record_payment(
        payment_data: PaymentCreate,
        db: Session = Depends(get_db),
        x_tenant_id: str = Header(...)
):
    """Record a payment and allocate to one or more invoices"""

    # Check idempotency
    cached = idempotency_handler.get_cached_response(payment_data.idempotency_key)
    if cached:
        return cached["response"]

    # Validate tenant
    tenant = db.query(Tenant).filter(Tenant.id == payment_data.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Validate customer
    customer = db.query(Customer).filter(
        Customer.id == payment_data.customer_id,
        Customer.tenant_id == payment_data.tenant_id
    ).first()

    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    # Generate payment number
    payment_number = f"PAY-{datetime.now().strftime('%Y%m')}-{uuid.uuid4().hex[:6].upper()}"

    # Create payment
    payment = Payment(
        id=uuid.uuid4(),
        tenant_id=payment_data.tenant_id,
        entity_id=payment_data.entity_id,
        customer_id=payment_data.customer_id,
        payment_number=payment_number,
        payment_date=payment_data.payment_date,
        payment_method=payment_data.payment_method,
        payment_reference=payment_data.payment_reference,
        currency=payment_data.currency,
        exchange_rate=payment_data.exchange_rate,
        total_amount=payment_data.amount,
        unallocated_amount=payment_data.amount,
        status=PaymentStatus.PENDING,
        created_by="system",
        created_at=datetime.utcnow()
    )

    db.add(payment)
    db.flush()

    # Get open invoices
    open_invoices = db.query(Invoice).filter(
        Invoice.customer_id == payment_data.customer_id,
        Invoice.tenant_id == payment_data.tenant_id,
        Invoice.status.in_([InvoiceStatus.APPROVED, InvoiceStatus.SENT, InvoiceStatus.PARTIALLY_PAID]),
        Invoice.remaining_amount > 0
    ).order_by(Invoice.due_date.asc()).all()

    if not open_invoices:
        payment.status = PaymentStatus.PENDING
        payment.unallocated_amount = payment_data.amount
        db.commit()
        raise HTTPException(
            status_code=400,
            detail="No open invoices found for this customer"
        )

    # Allocate payment
    allocated_amount = 0.0
    allocations = []

    remaining = payment_data.amount

    if payment_data.allocation_strategy == "SPECIFIC" and payment_data.allocations:
        # Manual allocation
        for alloc in payment_data.allocations:
            invoice = db.query(Invoice).filter(
                Invoice.id == alloc["invoice_id"],
                Invoice.customer_id == payment_data.customer_id,
                Invoice.tenant_id == payment_data.tenant_id
            ).first()

            if not invoice:
                continue

            amount_to_apply = min(alloc["amount"], invoice.remaining_amount, remaining)

            if amount_to_apply > 0:
                allocation = PaymentAllocation(
                    id=uuid.uuid4(),
                    tenant_id=payment_data.tenant_id,
                    payment_id=payment.id,
                    invoice_id=invoice.id,
                    amount_applied=amount_to_apply,
                    discount_taken=alloc.get("discount_taken", 0),
                    allocation_date=datetime.utcnow()
                )
                db.add(allocation)
                allocations.append(allocation)
                remaining -= amount_to_apply
                allocated_amount += amount_to_apply

                # Update invoice balance
                invoice.paid_amount += amount_to_apply
                invoice.remaining_amount -= amount_to_apply

                if invoice.remaining_amount == 0:
                    invoice.status = InvoiceStatus.PAID
                else:
                    invoice.status = InvoiceStatus.PARTIALLY_PAID

                db.add(invoice)

    else:
        # FIFO allocation (oldest invoices first)
        for invoice in open_invoices:
            if remaining <= 0:
                break

            amount_to_apply = min(remaining, invoice.remaining_amount)

            # Check for early payment discount
            discount = 0.0
            days_early = (invoice.due_date - payment_data.payment_date).days
            if days_early > 0 and days_early <= 10:
                discount = amount_to_apply * 0.02  # 2% early payment discount

            allocation = PaymentAllocation(
                id=uuid.uuid4(),
                tenant_id=payment_data.tenant_id,
                payment_id=payment.id,
                invoice_id=invoice.id,
                amount_applied=amount_to_apply,
                discount_taken=discount,
                allocation_date=datetime.utcnow()
            )
            db.add(allocation)
            allocations.append(allocation)

            remaining -= amount_to_apply
            allocated_amount += amount_to_apply

            # Update invoice balance
            invoice.paid_amount += amount_to_apply
            invoice.remaining_amount -= amount_to_apply

            if invoice.remaining_amount == 0:
                invoice.status = InvoiceStatus.PAID
            else:
                invoice.status = InvoiceStatus.PARTIALLY_PAID

            db.add(invoice)

    # Update payment status
    payment.unallocated_amount = remaining
    if remaining == 0:
        payment.status = PaymentStatus.APPLIED
    elif allocated_amount > 0:
        payment.status = PaymentStatus.PARTIALLY_APPLIED
    else:
        payment.status = PaymentStatus.PENDING

    db.commit()

    # Generate GL entries for payment
    if allocations:
        try:
            journal_entry = AccountingEngine.generate_payment_entries(db, payment, allocations)

            # Link journal entries to allocations
            for allocation in allocations:
                allocation.gl_journal_entry_id = journal_entry.id
                db.add(allocation)
            db.commit()

        except Exception as e:
            print(f"Failed to generate GL entries: {str(e)}")
            # Continue without GL entries for prototype

    db.refresh(payment)

    # Audit log
    AuditLogger.log_operation(
        db=db,
        table_name="payments",
        record_id=payment.id,
        operation="CREATE",
        tenant_id=payment.tenant_id,
        after_state=AuditLogger.serialize_record(payment),
        user_id="system"
    )

    response = PaymentResponse(
        id=payment.id,
        payment_number=payment.payment_number,
        total_amount=payment.total_amount,
        unallocated_amount=payment.unallocated_amount,
        status=payment.status,
        payment_date=payment.payment_date,
        allocations=[{
            "invoice_id": str(alloc.invoice_id),
            "invoice_number": alloc.invoice.invoice_number,
            "amount": alloc.amount_applied,
            "discount_taken": alloc.discount_taken
        } for alloc in allocations],
        created_at=payment.created_at
    )

    # Cache response for idempotency
    idempotency_handler.cache_response(
        payment_data.idempotency_key,
        response.dict(),
        201
    )

    return response


@router.get("/{payment_id}", response_model=PaymentResponse)
def get_payment(
        payment_id: UUID = Path(...),
        db: Session = Depends(get_db),
        x_tenant_id: str = Header(...)
):
    """Get payment details"""

    payment = db.query(Payment).filter(
        Payment.id == payment_id,
        Payment.tenant_id == x_tenant_id
    ).first()

    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    allocations = []
    for alloc in payment.allocations:
        allocations.append({
            "invoice_id": str(alloc.invoice_id),
            "invoice_number": alloc.invoice.invoice_number if alloc.invoice else "Unknown",
            "amount": alloc.amount_applied,
            "discount_taken": alloc.discount_taken
        })

    return PaymentResponse(
        id=payment.id,
        payment_number=payment.payment_number,
        total_amount=payment.total_amount,
        unallocated_amount=payment.unallocated_amount,
        status=payment.status,
        payment_date=payment.payment_date,
        allocations=allocations,
        created_at=payment.created_at
    )