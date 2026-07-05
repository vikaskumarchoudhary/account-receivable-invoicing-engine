from fastapi import APIRouter, Depends, HTTPException, Header, Path, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
import uuid

from ..database import SessionLocal, Customer, Invoice
from ..schemas import AgingSummary

router = APIRouter(prefix="/customers", tags=["Customers"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/{customer_id}/aging", response_model=AgingSummary)
def get_customer_aging(
        customer_id: UUID = Path(...),
        as_of_date: Optional[datetime] = Query(None),
        db: Session = Depends(get_db),
        x_tenant_id: str = Header(...)
):
    """Return AR aging summary for a customer"""

    # Validate customer
    customer = db.query(Customer).filter(
        Customer.id == customer_id,
        Customer.tenant_id == x_tenant_id
    ).first()

    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    as_of = as_of_date or datetime.utcnow()

    # Get open invoices
    open_invoices = db.query(Invoice).filter(
        Invoice.customer_id == customer_id,
        Invoice.tenant_id == x_tenant_id,
        Invoice.status.in_([InvoiceStatus.APPROVED, InvoiceStatus.SENT, InvoiceStatus.PARTIALLY_PAID]),
        Invoice.remaining_amount > 0
    ).all()

    # Initialize aging buckets
    aging = {
        "current": 0.0,
        "days_30": 0.0,
        "days_60": 0.0,
        "days_90": 0.0,
        "days_90_plus": 0.0
    }

    total_balance = 0.0

    for invoice in open_invoices:
        days_overdue = (as_of - invoice.due_date).days

        if days_overdue <= 0:
            aging["current"] += invoice.remaining_amount
        elif days_overdue <= 30:
            aging["days_30"] += invoice.remaining_amount
        elif days_overdue <= 60:
            aging["days_60"] += invoice.remaining_amount
        elif days_overdue <= 90:
            aging["days_90"] += invoice.remaining_amount
        else:
            aging["days_90_plus"] += invoice.remaining_amount

        total_balance += invoice.remaining_amount

    return AgingSummary(
        customer_id=customer.id,
        customer_name=customer.name,
        total_balance=total_balance,
        current=aging["current"],
        days_30=aging["days_30"],
        days_60=aging["days_60"],
        days_90=aging["days_90"],
        days_90_plus=aging["days_90_plus"]
    )


@router.get("/{customer_id}/invoices")
def get_customer_invoices(
        customer_id: UUID = Path(...),
        status: Optional[InvoiceStatus] = Query(None),
        db: Session = Depends(get_db),
        x_tenant_id: str = Header(...)
):
    """Get all invoices for a customer"""

    customer = db.query(Customer).filter(
        Customer.id == customer_id,
        Customer.tenant_id == x_tenant_id
    ).first()

    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    query = db.query(Invoice).filter(
        Invoice.customer_id == customer_id,
        Invoice.tenant_id == x_tenant_id
    )

    if status:
        query = query.filter(Invoice.status == status)

    invoices = query.order_by(Invoice.invoice_date.desc()).all()

    return [{
        "id": inv.id,
        "invoice_number": inv.invoice_number,
        "invoice_date": inv.invoice_date,
        "due_date": inv.due_date,
        "total_amount": inv.total_amount,
        "remaining_amount": inv.remaining_amount,
        "status": inv.status
    } for inv in invoices]