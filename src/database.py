from sqlalchemy import create_engine, Column, String, Integer, Float, Boolean, DateTime, ForeignKey, Text, JSON, \
    Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from datetime import datetime
import uuid
import os
from enum import Enum

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://ar_user:ar_password@localhost:5432/ar_db")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Enums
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


class CreditMemoStatus(str, Enum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
    APPLIED = "APPLIED"
    CANCELLED = "CANCELLED"


class JournalEntryStatus(str, Enum):
    DRAFT = "DRAFT"
    POSTED = "POSTED"
    REVERSED = "REVERSED"


# Models
class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False)
    base_currency = Column(String(3), nullable=False, default="USD")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class LegalEntity(Base):
    __tablename__ = "legal_entities"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    parent_entity_id = Column(UUID(as_uuid=True), ForeignKey("legal_entities.id"), nullable=True)
    name = Column(String(100), nullable=False)
    functional_currency = Column(String(3), nullable=False, default="USD")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    entity_id = Column(UUID(as_uuid=True), ForeignKey("legal_entities.id"), nullable=False)
    name = Column(String(200), nullable=False)
    customer_code = Column(String(50), nullable=False)
    email = Column(String(100))
    default_currency = Column(String(3), nullable=False, default="USD")
    credit_terms_days = Column(Integer, default=30)
    credit_limit = Column(Float, default=100000)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        # Unique constraint per tenant
    )


class GLAccount(Base):
    __tablename__ = "gl_accounts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    entity_id = Column(UUID(as_uuid=True), ForeignKey("legal_entities.id"), nullable=False)
    account_code = Column(String(20), nullable=False)
    account_name = Column(String(100), nullable=False)
    account_type = Column(String(20), nullable=False)  # ASSET, LIABILITY, REVENUE, EXPENSE, EQUITY
    normal_balance = Column(String(1), nullable=False)  # D or C
    is_control_account = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    entity_id = Column(UUID(as_uuid=True), ForeignKey("legal_entities.id"), nullable=False)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)

    invoice_number = Column(String(50), nullable=False, unique=True)
    invoice_date = Column(DateTime, nullable=False)
    due_date = Column(DateTime, nullable=False)
    posting_date = Column(DateTime, nullable=True)

    currency = Column(String(3), nullable=False, default="USD")
    exchange_rate = Column(Float, default=1.0)

    subtotal = Column(Float, default=0.0)
    tax_amount = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)
    paid_amount = Column(Float, default=0.0)
    remaining_amount = Column(Float, default=0.0)

    is_intercompany = Column(Boolean, default=False)
    intercompany_partner_id = Column(UUID(as_uuid=True), ForeignKey("legal_entities.id"), nullable=True)

    status = Column(SQLEnum(InvoiceStatus), default=InvoiceStatus.DRAFT)
    version = Column(Integer, default=1)

    customer_po_number = Column(String(100))
    sales_order_ref = Column(String(100))

    created_by = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_by = Column(String(100))
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    lines = relationship("InvoiceLine", back_populates="invoice", cascade="all, delete-orphan")
    allocations = relationship("PaymentAllocation", back_populates="invoice")
    journal_entries = relationship("JournalEntry", back_populates="invoice")


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    invoice_id = Column(UUID(as_uuid=True), ForeignKey("invoices.id"), nullable=False)

    line_number = Column(Integer, nullable=False)
    product_code = Column(String(50))
    description = Column(Text)
    quantity = Column(Float, default=1.0)
    unit_price = Column(Float, default=0.0)
    discount_percentage = Column(Float, default=0.0)
    line_total = Column(Float, default=0.0)

    tax_percentage = Column(Float, default=0.0)
    tax_amount = Column(Float, default=0.0)

    revenue_recognition_method = Column(String(20), default="POINT_IN_TIME")
    deferred_amount = Column(Float, default=0.0)
    recognized_amount = Column(Float, default=0.0)

    revenue_account_id = Column(UUID(as_uuid=True), ForeignKey("gl_accounts.id"))
    deferred_revenue_account_id = Column(UUID(as_uuid=True), ForeignKey("gl_accounts.id"), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    invoice = relationship("Invoice", back_populates="lines")


class Payment(Base):
    __tablename__ = "payments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    entity_id = Column(UUID(as_uuid=True), ForeignKey("legal_entities.id"), nullable=False)
    customer_id = Column(UUID(as_uuid=True), ForeignKey("customers.id"), nullable=False)

    payment_number = Column(String(50), nullable=False, unique=True)
    payment_date = Column(DateTime, nullable=False)
    payment_method = Column(String(20))  # WIRE, CHECK, ACH, CREDIT_CARD, CASH
    payment_reference = Column(String(100))

    currency = Column(String(3), nullable=False, default="USD")
    exchange_rate = Column(Float, default=1.0)

    total_amount = Column(Float, nullable=False)
    unallocated_amount = Column(Float, default=0.0)

    status = Column(SQLEnum(PaymentStatus), default=PaymentStatus.PENDING)

    bank_account_id = Column(String(100))
    transaction_id = Column(String(100))
    is_reconciled = Column(Boolean, default=False)

    created_by = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    allocations = relationship("PaymentAllocation", back_populates="payment")


class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)

    payment_id = Column(UUID(as_uuid=True), ForeignKey("payments.id"), nullable=False)
    invoice_id = Column(UUID(as_uuid=True), ForeignKey("invoices.id"), nullable=False)

    amount_applied = Column(Float, nullable=False)
    discount_taken = Column(Float, default=0.0)
    write_off_amount = Column(Float, default=0.0)

    allocation_date = Column(DateTime, default=datetime.utcnow)
    is_reversed = Column(Boolean, default=False)

    gl_journal_entry_id = Column(UUID(as_uuid=True), ForeignKey("journal_entries.id"), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    payment = relationship("Payment", back_populates="allocations")
    invoice = relationship("Invoice", back_populates="allocations")


class JournalEntry(Base):
    __tablename__ = "journal_entries"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    entity_id = Column(UUID(as_uuid=True), ForeignKey("legal_entities.id"), nullable=False)

    journal_entry_number = Column(String(50), nullable=False, unique=True)
    entry_date = Column(DateTime, nullable=False)
    posting_date = Column(DateTime, nullable=True)
    description = Column(Text)

    source_type = Column(String(30))  # INVOICE, PAYMENT, CREDIT_MEMO, REVENUE_RECOGNITION
    source_id = Column(UUID(as_uuid=True))  # Foreign key to source document

    invoice_id = Column(UUID(as_uuid=True), ForeignKey("invoices.id"), nullable=True)

    is_posted = Column(Boolean, default=False)
    is_reversal = Column(Boolean, default=False)
    reversal_journal_entry_id = Column(UUID(as_uuid=True), ForeignKey("journal_entries.id"), nullable=True)

    total_debit = Column(Float, default=0.0)
    total_credit = Column(Float, default=0.0)

    created_by = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    posted_by = Column(String(100))
    posted_at = Column(DateTime, nullable=True)

    lines = relationship("JournalEntryLine", back_populates="journal_entry")
    invoice = relationship("Invoice", back_populates="journal_entries")


class JournalEntryLine(Base):
    __tablename__ = "journal_entry_lines"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    journal_entry_id = Column(UUID(as_uuid=True), ForeignKey("journal_entries.id"), nullable=False)
    account_id = Column(UUID(as_uuid=True), ForeignKey("gl_accounts.id"), nullable=False)

    line_number = Column(Integer, nullable=False)
    debit_amount = Column(Float, default=0.0)
    credit_amount = Column(Float, default=0.0)

    currency = Column(String(3))
    foreign_currency_amount = Column(Float)
    exchange_rate = Column(Float)

    description = Column(Text)
    reference_id = Column(UUID(as_uuid=True))
    reference_type = Column(String(30))

    created_at = Column(DateTime, default=datetime.utcnow)

    journal_entry = relationship("JournalEntry", back_populates="lines")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    table_name = Column(String(50), nullable=False)
    record_id = Column(UUID(as_uuid=True), nullable=False)
    operation = Column(String(10), nullable=False)  # CREATE, UPDATE, DELETE

    before_state = Column(JSONB)
    after_state = Column(JSONB)
    changed_fields = Column(JSONB)

    user_id = Column(String(100))
    user_ip = Column(String(45))
    reason = Column(Text)
    transaction_id = Column(UUID(as_uuid=True))
    version_number = Column(Integer)

    created_at = Column(DateTime, default=datetime.utcnow)


class ExchangeRate(Base):
    __tablename__ = "exchange_rates"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    from_currency = Column(String(3), nullable=False)
    to_currency = Column(String(3), nullable=False)
    rate = Column(Float, nullable=False)
    rate_date = Column(DateTime, nullable=False)
    rate_type = Column(String(20), default="SPOT")  # SPOT, AVERAGE, CLOSING
    source = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)