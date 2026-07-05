from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List
from uuid import UUID
from enum import Enum

class InvoiceStatus(str, Enum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
    SENT = "SENT"
    PARTIALLY_PAID = "PARTIALLY_PAID"
    PAID = "PAID"
    VOID = "VOID"
    WRITTEN_OFF = "WRITTEN_OFF"

class PaymentStatus(str, Enum):
    PENDING = "PENDING"
    APPLIED = "APPLIED"
    PARTIALLY_APPLIED = "PARTIALLY_APPLIED"
    REJECTED = "REJECTED"

# Request/Response Models
class InvoiceLineCreate(BaseModel):
    product_code: Optional[str] = None
    description: str
    quantity: float = 1.0
    unit_price: float
    discount_percentage: float = 0.0
    tax_percentage: float = 0.0
    revenue_recognition_method: str = "POINT_IN_TIME"
    revenue_account_id: UUID

class InvoiceCreate(BaseModel):
    tenant_id: UUID
    entity_id: UUID
    customer_id: UUID
    invoice_date: datetime
    due_date: datetime
    currency: str = "USD"
    exchange_rate: float = 1.0
    lines: List[InvoiceLineCreate]
    customer_po_number: Optional[str] = None
    sales_order_ref: Optional[str] = None
    is_intercompany: bool = False
    intercompany_partner_id: Optional[UUID] = None

class InvoiceResponse(BaseModel):
    id: UUID
    invoice_number: str
    status: InvoiceStatus
    subtotal: float
    tax_amount: float
    total_amount: float
    paid_amount: float
    remaining_amount: float
    currency: str
    invoice_date: datetime
    due_date: datetime
    customer_id: UUID
    customer_name: str
    version: int
    created_at: datetime
    updated_at: datetime
    lines: List[dict]
    payment_history: List[dict] = []
    journal_entries: List[dict] = []

class InvoiceApproveRequest(BaseModel):
    approval_reason: Optional[str] = None

class PaymentCreate(BaseModel):
    tenant_id: UUID
    entity_id: UUID
    customer_id: UUID
    payment_date: datetime
    payment_method: str
    payment_reference: Optional[str] = None
    amount: float
    currency: str = "USD"
    exchange_rate: float = 1.0
    allocation_strategy: str = "FIFO"  # FIFO, SPECIFIC
    allocations: Optional[List[dict]] = None  # For SPECIFIC strategy
    idempotency_key: str

class PaymentResponse(BaseModel):
    id: UUID
    payment_number: str
    total_amount: float
    unallocated_amount: float
    status: PaymentStatus
    payment_date: datetime
    allocations: List[dict]
    created_at: datetime

class AgingSummary(BaseModel):
    customer_id: UUID
    customer_name: str
    total_balance: float
    current: float
    days_30: float
    days_60: float
    days_90: float
    days_90_plus: float

class JournalEntryResponse(BaseModel):
    id: UUID
    journal_entry_number: str
    entry_date: datetime
    description: str
    source_type: str
    source_id: UUID
    is_posted: bool
    total_debit: float
    total_credit: float
    lines: List[dict]
    created_at: datetime