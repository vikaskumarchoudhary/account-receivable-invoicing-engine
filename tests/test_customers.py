import pytest
from fastapi.testclient import TestClient
import uuid
from datetime import datetime, timedelta

from src.models import Invoice, InvoiceStatus


def test_get_customer_aging(client: TestClient, db_session, test_tenant, test_entity, test_customer, test_gl_accounts):
    """Test getting customer aging summary"""

    # Create multiple invoices with different aging buckets
    from src.models import Invoice
    import uuid

    # Current invoice (not overdue)
    invoice1 = Invoice(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_entity.id,
        customer_id=test_customer.id,
        invoice_number="INV-AGING-001",
        invoice_date=datetime.now() - timedelta(days=5),
        due_date=datetime.now() + timedelta(days=25),  # Not overdue
        currency="USD",
        exchange_rate=1.0,
        subtotal=1000.00,
        tax_amount=100.00,
        total_amount=1100.00,
        paid_amount=0.0,
        remaining_amount=1100.00,
        status="APPROVED",
        version=1,
        created_by="system"
    )
    db_session.add(invoice1)

    # 30 days overdue
    invoice2 = Invoice(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_entity.id,
        customer_id=test_customer.id,
        invoice_number="INV-AGING-002",
        invoice_date=datetime.now() - timedelta(days=40),
        due_date=datetime.now() - timedelta(days=10),  # 10 days overdue
        currency="USD",
        exchange_rate=1.0,
        subtotal=2000.00,
        tax_amount=200.00,
        total_amount=2200.00,
        paid_amount=0.0,
        remaining_amount=2200.00,
        status="APPROVED",
        version=1,
        created_by="system"
    )
    db_session.add(invoice2)

    # 60 days overdue
    invoice3 = Invoice(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_entity.id,
        customer_id=test_customer.id,
        invoice_number="INV-AGING-003",
        invoice_date=datetime.now() - timedelta(days=70),
        due_date=datetime.now() - timedelta(days=40),  # 40 days overdue
        currency="USD",
        exchange_rate=1.0,
        subtotal=3000.00,
        tax_amount=300.00,
        total_amount=3300.00,
        paid_amount=0.0,
        remaining_amount=3300.00,
        status="APPROVED",
        version=1,
        created_by="system"
    )
    db_session.add(invoice3)

    db_session.commit()

    # Get aging summary
    response = client.get(
        f"/customers/{test_customer.id}/aging",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["customer_id"] == str(test_customer.id)
    assert data["customer_name"] == test_customer.name
    assert data["total_balance"] > 0

    # Verify aging buckets
    assert data["current"] == 1100.0
    assert data["days_30"] == 2200.0  # Invoice2 is 10 days overdue
    assert data["days_60"] == 3300.0  # Invoice3 is 40 days overdue
    assert data["days_90"] == 0.0
    assert data["days_90_plus"] == 0.0


def test_get_customer_aging_no_invoices(client: TestClient, db_session, test_tenant, test_customer):
    """Test aging summary with no invoices"""

    response = client.get(
        f"/customers/{test_customer.id}/aging",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total_balance"] == 0.0
    assert data["current"] == 0.0
    assert data["days_30"] == 0.0
    assert data["days_60"] == 0.0
    assert data["days_90"] == 0.0
    assert data["days_90_plus"] == 0.0


def test_get_customer_aging_customer_not_found(client: TestClient, db_session, test_tenant):
    """Test aging summary for non-existent customer"""

    response = client.get(
        f"/customers/{uuid.uuid4()}/aging",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 404
    assert "Customer not found" in response.json()["detail"]


def test_get_customer_invoices(client: TestClient, db_session, test_tenant, test_entity, test_customer,
                               test_gl_accounts):
    """Test getting customer invoices"""

    # Create multiple invoices
    from src.models import Invoice
    import uuid
    from datetime import datetime, timedelta

    invoices = []
    for i in range(3):
        invoice = Invoice(
            id=uuid.uuid4(),
            tenant_id=test_tenant.id,
            entity_id=test_entity.id,
            customer_id=test_customer.id,
            invoice_number=f"INV-CUST-{i + 1:03d}",
            invoice_date=datetime.now() - timedelta(days=i * 10),
            due_date=datetime.now() + timedelta(days=30 - i * 5),
            currency="USD",
            exchange_rate=1.0,
            subtotal=1000.00 + (i * 100),
            tax_amount=100.00 + (i * 10),
            total_amount=1100.00 + (i * 110),
            paid_amount=0.0,
            remaining_amount=1100.00 + (i * 110),
            status="APPROVED" if i < 2 else "PAID",
            version=1,
            created_by="system"
        )
        db_session.add(invoice)
        invoices.append(invoice)

    db_session.commit()

    # Get all invoices
    response = client.get(
        f"/customers/{test_customer.id}/invoices",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3

    # Filter by status
    response = client.get(
        f"/customers/{test_customer.id}/invoices?status=APPROVED",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    for invoice in data:
        assert invoice["status"] == "APPROVED"