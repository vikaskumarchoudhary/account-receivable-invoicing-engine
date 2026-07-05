from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime
import uuid

from ..database import SessionLocal, Invoice, InvoiceLine, Customer, JournalEntry, AuditLog
from ..schemas import InvoiceCreate, InvoiceResponse, InvoiceApproveRequest
from ..accounting import AccountingEngine
from ..utils.audit import AuditLogger
from ..utils.idempotency import IdempotencyHandler

router = APIRouter(prefix="/invoices", tags=["Invoices"])
idempotency_handler = IdempotencyHandler()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/", response_model=InvoiceResponse, status_code=201)
def create_invoice(
        invoice_data: InvoiceCreate,
        db: Session = Depends(get_db),
        x_tenant_id: str = Header(...)
):
    """Create a new invoice with line items"""

    # Tenant validation
    tenant = db.query(Tenant).filter(Tenant.id == invoice_data.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Validate customer
    customer = db.query(Customer).filter(
        Customer.id == invoice_data.customer_id,
        Customer.tenant_id == invoice_data.tenant_id
    ).first()

    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    # Validate entity
    entity = db.query(LegalEntity).filter(
        LegalEntity.id == invoice_data.entity_id,
        LegalEntity.tenant_id == invoice_data.tenant_id
    ).first()

    if not entity:
        raise HTTPException(status_code=404, detail="Legal entity not found")

    # Generate invoice number
    invoice_number = f"INV-{datetime.now().strftime('%Y%m')}-{uuid.uuid4().hex[:6].upper()}"

    # Calculate totals
    subtotal = 0.0
    tax_amount = 0.0

    for line in invoice_data.lines:
        line_total = line.quantity * line.unit_price * (1 - line.discount_percentage / 100)
        tax_amount += line_total * line.tax_percentage / 100
        subtotal += line_total

    total_amount = subtotal + tax_amount

    # Create invoice
    invoice = Invoice(
        id=uuid.uuid4(),
        tenant_id=invoice_data.tenant_id,
        entity_id=invoice_data.entity_id,
        customer_id=invoice_data.customer_id,
        invoice_number=invoice_number,
        invoice_date=invoice_data.invoice_date,
        due_date=invoice_data.due_date,
        currency=invoice_data.currency,
        exchange_rate=invoice_data.exchange_rate,
        subtotal=subtotal,
        tax_amount=tax_amount,
        total_amount=total_amount,
        remaining_amount=total_amount,
        paid_amount=0.0,
        is_intercompany=invoice_data.is_intercompany,
        intercompany_partner_id=invoice_data.intercompany_partner_id,
        status=InvoiceStatus.DRAFT,
        customer_po_number=invoice_data.customer_po_number,
        sales_order_ref=invoice_data.sales_order_ref,
        created_by="system",
        version=1
    )

    db.add(invoice)
    db.flush()

    # Create invoice lines
    for idx, line_data in enumerate(invoice_data.lines, 1):
        line_total = line_data.quantity * line_data.unit_price * (1 - line_data.discount_percentage / 100)
        line_tax = line_total * line_data.tax_percentage / 100

        invoice_line = InvoiceLine(
            id=uuid.uuid4(),
            invoice_id=invoice.id,
            line_number=idx,
            product_code=line_data.product_code,
            description=line_data.description,
            quantity=line_data.quantity,
            unit_price=line_data.unit_price,
            discount_percentage=line_data.discount_percentage,
            line_total=line_total,
            tax_percentage=line_data.tax_percentage,
            tax_amount=line_tax,
            revenue_recognition_method=line_data.revenue_recognition_method,
            revenue_account_id=line_data.revenue_account_id,
            deferred_amount=line_total if line_data.revenue_recognition_method in ["TIME_BASED", "MILESTONE"] else 0.0,
            recognized_amount=0.0
        )
        db.add(invoice_line)

    db.commit()
    db.refresh(invoice)

    # Audit log
    AuditLogger.log_operation(
        db=db,
        table_name="invoices",
        record_id=invoice.id,
        operation="CREATE",
        tenant_id=invoice.tenant_id,
        after_state=AuditLogger.serialize_record(invoice),
        user_id="system"
    )

    return InvoiceResponse(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        status=invoice.status,
        subtotal=invoice.subtotal,
        tax_amount=invoice.tax_amount,
        total_amount=invoice.total_amount,
        paid_amount=invoice.paid_amount,
        remaining_amount=invoice.remaining_amount,
        currency=invoice.currency,
        invoice_date=invoice.invoice_date,
        due_date=invoice.due_date,
        customer_id=invoice.customer_id,
        customer_name=customer.name,
        version=invoice.version,
        created_at=invoice.created_at,
        updated_at=invoice.updated_at,
        lines=[{
            "id": line.id,
            "line_number": line.line_number,
            "description": line.description,
            "quantity": line.quantity,
            "unit_price": line.unit_price,
            "line_total": line.line_total,
            "tax_amount": line.tax_amount
        } for line in invoice.lines],
        payment_history=[],
        journal_entries=[]
    )


@router.get("/{invoice_id}", response_model=InvoiceResponse)
def get_invoice(
        invoice_id: UUID = Path(...),
        db: Session = Depends(get_db),
        x_tenant_id: str = Header(...)
):
    """Retrieve invoice with current balance and payment history"""

    invoice = db.query(Invoice).filter(
        Invoice.id == invoice_id,
        Invoice.tenant_id == x_tenant_id
    ).first()

    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    customer = db.query(Customer).filter(Customer.id == invoice.customer_id).first()

    # Get payment history
    payment_history = []
    for allocation in invoice.allocations:
        if allocation.payment:
            payment_history.append({
                "payment_id": allocation.payment.id,
                "payment_number": allocation.payment.payment_number,
                "payment_date": allocation.payment.payment_date,
                "amount": allocation.amount_applied,
                "discount_taken": allocation.discount_taken,
                "status": allocation.payment.status
            })

    # Get journal entries
    journal_entries = []
    for je in invoice.journal_entries:
        journal_entries.append({
            "id": je.id,
            "journal_entry_number": je.journal_entry_number,
            "entry_date": je.entry_date,
            "description": je.description,
            "total_debit": je.total_debit,
            "total_credit": je.total_credit,
            "is_posted": je.is_posted
        })

    return InvoiceResponse(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        status=invoice.status,
        subtotal=invoice.subtotal,
        tax_amount=invoice.tax_amount,
        total_amount=invoice.total_amount,
        paid_amount=invoice.paid_amount,
        remaining_amount=invoice.remaining_amount,
        currency=invoice.currency,
        invoice_date=invoice.invoice_date,
        due_date=invoice.due_date,
        customer_id=invoice.customer_id,
        customer_name=customer.name if customer else "Unknown",
        version=invoice.version,
        created_at=invoice.created_at,
        updated_at=invoice.updated_at,
        lines=[{
            "id": line.id,
            "line_number": line.line_number,
            "description": line.description,
            "quantity": line.quantity,
            "unit_price": line.unit_price,
            "line_total": line.line_total,
            "tax_amount": line.tax_amount
        } for line in invoice.lines],
        payment_history=payment_history,
        journal_entries=journal_entries
    )


@router.post("/{invoice_id}/approve")
def approve_invoice(
        invoice_id: UUID = Path(...),
        approval_data: InvoiceApproveRequest = None,
        db: Session = Depends(get_db),
        x_tenant_id: str = Header(...)
):
    """Transition invoice from Draft to Approved and generate GL entries"""

    invoice = db.query(Invoice).filter(
        Invoice.id == invoice_id,
        Invoice.tenant_id == x_tenant_id
    ).first()

    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    # Validate status
    if invoice.status != InvoiceStatus.DRAFT:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot approve invoice in {invoice.status} status"
        )

    # Validate all required fields are present
    if not invoice.customer_id or not invoice.invoice_date:
        raise HTTPException(
            status_code=400,
            detail="Invoice missing required fields (customer or date)"
        )

    # Store before state for audit
    before_state = AuditLogger.serialize_record(invoice)

    # Update invoice status
    invoice.status = InvoiceStatus.APPROVED
    invoice.posting_date = datetime.utcnow()
    invoice.updated_at = datetime.utcnow()
    invoice.updated_by = "system"

    db.commit()
    db.refresh(invoice)

    # Generate GL entries
    try:
        journal_entry = AccountingEngine.generate_invoice_entries(db, invoice)
    except Exception as e:
        # Rollback status change if GL generation fails
        invoice.status = InvoiceStatus.DRAFT
        db.commit()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate GL entries: {str(e)}"
        )

    # Audit log
    AuditLogger.log_operation(
        db=db,
        table_name="invoices",
        record_id=invoice.id,
        operation="UPDATE",
        tenant_id=invoice.tenant_id,
        before_state=before_state,
        after_state=AuditLogger.serialize_record(invoice),
        changed_fields={"status": {"before": "DRAFT", "after": "APPROVED"}},
        user_id="system",
        reason=approval_data.approval_reason if approval_data else None
    )

    return {
        "message": "Invoice approved successfully",
        "invoice_id": str(invoice.id),
        "status": invoice.status,
        "journal_entry_id": str(journal_entry.id),
        "journal_entry_number": journal_entry.journal_entry_number
    }


@router.get("/", response_model=List[InvoiceResponse])
def list_invoices(
        status: Optional[InvoiceStatus] = Query(None),
        customer_id: Optional[UUID] = Query(None),
        from_date: Optional[datetime] = Query(None),
        to_date: Optional[datetime] = Query(None),
        db: Session = Depends(get_db),
        x_tenant_id: str = Header(...)
):
    """List all invoices with optional filters"""

    query = db.query(Invoice).filter(Invoice.tenant_id == x_tenant_id)

    if status:
        query = query.filter(Invoice.status == status)

    if customer_id:
        query = query.filter(Invoice.customer_id == customer_id)

    if from_date:
        query = query.filter(Invoice.invoice_date >= from_date)

    if to_date:
        query = query.filter(Invoice.invoice_date <= to_date)

    invoices = query.order_by(Invoice.created_at.desc()).limit(100).all()

    results = []
    for invoice in invoices:
        customer = db.query(Customer).filter(Customer.id == invoice.customer_id).first()
        results.append(InvoiceResponse(
            id=invoice.id,
            invoice_number=invoice.invoice_number,
            status=invoice.status,
            subtotal=invoice.subtotal,
            tax_amount=invoice.tax_amount,
            total_amount=invoice.total_amount,
            paid_amount=invoice.paid_amount,
            remaining_amount=invoice.remaining_amount,
            currency=invoice.currency,
            invoice_date=invoice.invoice_date,
            due_date=invoice.due_date,
            customer_id=invoice.customer_id,
            customer_name=customer.name if customer else "Unknown",
            version=invoice.version,
            created_at=invoice.created_at,
            updated_at=invoice.updated_at,
            lines=[],
            payment_history=[],
            journal_entries=[]
        ))

    return results