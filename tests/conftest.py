import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
import uuid
from datetime import datetime, timedelta

from src.database import Base, SessionLocal
from src.main import app
from src.models import Tenant, LegalEntity, Customer, GLAccount, Invoice, InvoiceLine

# Test database
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture
def db_session():
    # Create tables
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()

    # Clean up after tests
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def test_tenant(db_session):
    tenant = Tenant(
        id=uuid.uuid4(),
        name="Test Tenant",
        base_currency="USD"
    )
    db_session.add(tenant)
    db_session.commit()
    db_session.refresh(tenant)
    return tenant


@pytest.fixture
def test_entity(db_session, test_tenant):
    entity = LegalEntity(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        name="Test Entity",
        functional_currency="USD"
    )
    db_session.add(entity)
    db_session.commit()
    db_session.refresh(entity)
    return entity


@pytest.fixture
def test_customer(db_session, test_tenant, test_entity):
    customer = Customer(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_entity.id,
        name="Test Customer",
        customer_code="CUST001",
        email="test@customer.com",
        default_currency="USD",
        credit_terms_days=30,
        credit_limit=100000,
        is_active=True
    )
    db_session.add(customer)
    db_session.commit()
    db_session.refresh(customer)
    return customer


@pytest.fixture
def test_gl_accounts(db_session, test_tenant, test_entity):
    accounts = [
        GLAccount(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            entity_id=test_entity.id,
            account_code="1200",
            account_name="Accounts Receivable",
            account_type="ASSET",
            normal_balance="D",
            is_control_account=True,
            is_active=True
        ),
        GLAccount(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            entity_id=test_entity.id,
            account_code="4000",
            account_name="Revenue - Services",
            account_type="REVENUE",
            normal_balance="C",
            is_control_account=False,
            is_active=True
        ),
        GLAccount(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            entity_id=test_entity.id,
            account_code="2200",
            account_name="Sales Tax Payable",
            account_type="LIABILITY",
            normal_balance="C",
            is_control_account=False,
            is_active=True
        ),
        GLAccount(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            entity_id=test_entity.id,
            account_code="1010",
            account_name="Cash",
            account_type="ASSET",
            normal_balance="D",
            is_control_account=False,
            is_active=True
        )
    ]
    for account in accounts:
        db_session.add(account)
    db_session.commit()
    return accounts


@pytest.fixture
def test_invoice(db_session, test_tenant, test_entity, test_customer, test_gl_accounts):
    invoice = Invoice(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_entity.id,
        customer_id=test_customer.id,
        invoice_number="INV-TEST-001",
        invoice_date=datetime.now(),
        due_date=datetime.now() + timedelta(days=30),
        currency="USD",
        exchange_rate=1.0,
        subtotal=1000.00,
        tax_amount=100.00,
        total_amount=1100.00,
        paid_amount=0.0,
        remaining_amount=1100.00,
        status="DRAFT",
        version=1,
        created_by="system"
    )
    db_session.add(invoice)
    db_session.commit()
    db_session.refresh(invoice)

    # Add invoice lines
    line = InvoiceLine(
        id=uuid.uuid4(),
        invoice_id=invoice.id,
        line_number=1,
        description="Test Service",
        quantity=1.0,
        unit_price=1000.00,
        line_total=1000.00,
        tax_percentage=10.0,
        tax_amount=100.00,
        revenue_account_id=test_gl_accounts[1].id,
        revenue_recognition_method="POINT_IN_TIME"
    )
    db_session.add(line)
    db_session.commit()

    return invoice