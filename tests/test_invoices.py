import pytest
from fastapi.testclient import TestClient
import uuid
from datetime import datetime, timedelta


def test_create_invoice(client: TestClient, db_session, test_tenant, test_entity, test_customer, test_gl_accounts):
    """Test creating a new invoice"""

    invoice_data = {
        "tenant_id": str(test_tenant.id),
        "entity_id": str(test_entity.id),
        "customer_id": str(test_customer.id),
        "invoice_date": datetime.now().isoformat(),
        "due_date": (datetime.now() + timedelta(days=30)).isoformat(),
        "currency": "USD",
        "exchange_rate": 1.0,
        "lines": [
            {
                "description": "Consulting Services",
                "quantity": 10,
                "unit_price": 100.0,
                "discount_percentage": 0,
                "tax_percentage": 10.0,
                "revenue_recognition_method": "POINT_IN_TIME",
                "revenue_account_id": str(test_gl_accounts[1].id)
            }
        ],
        "customer_po_number": "PO-12345"
    }

    response = client.post(
        "/invoices/",
        json=invoice_data,
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 201
    data = response.json()
    assert data["invoice_number"].startswith("INV-")
    assert data["status"] == "DRAFT"
    assert data["subtotal"] == 1000.0
    assert data["tax_amount"] == 100.0
    assert data["total_amount"] == 1100.0
    assert data["remaining_amount"] == 1100.0
    assert data["customer_id"] == str(test_customer.id)


def test_create_invoice_invalid_customer(client: TestClient, db_session, test_tenant, test_entity, test_gl_accounts):
    """Test creating invoice with invalid customer"""

    invoice_data = {
        "tenant_id": str(test_tenant.id),
        "entity_id": str(test_entity.id),
        "customer_id": str(uuid.uuid4()),  # Non-existent customer
        "invoice_date": datetime.now().isoformat(),
        "due_date": (datetime.now() + timedelta(days=30)).isoformat(),
        "currency": "USD",
        "exchange_rate": 1.0,
        "lines": [
            {
                "description": "Consulting Services",
                "quantity": 10,
                "unit_price": 100.0,
                "discount_percentage": 0,
                "tax_percentage": 10.0,
                "revenue_recognition_method": "POINT_IN_TIME",
                "revenue_account_id": str(test_gl_accounts[1].id)
            }
        ]
    }

    response = client.post(
        "/invoices/",
        json=invoice_data,
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 404
    assert "Customer not found" in response.json()["detail"]


def test_get_invoice(client: TestClient, db_session, test_tenant, test_invoice, test_customer):
    """Test retrieving an invoice"""

    response = client.get(
        f"/invoices/{test_invoice.id}",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(test_invoice.id)
    assert data["invoice_number"] == test_invoice.invoice_number
    assert data["status"] == "DRAFT"
    assert data["total_amount"] == 1100.0
    assert data["remaining_amount"] == 1100.0
    assert data["customer_id"] == str(test_customer.id)
    assert len(data["lines"]) == 1


def test_get_invoice_not_found(client: TestClient, db_session, test_tenant):
    """Test retrieving non-existent invoice"""

    response = client.get(
        f"/invoices/{uuid.uuid4()}",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 404
    assert "Invoice not found" in response.json()["detail"]


def test_approve_invoice(client: TestClient, db_session, test_tenant, test_invoice):
    """Test approving an invoice"""

    response = client.post(
        f"/invoices/{test_invoice.id}/approve",
        json={"approval_reason": "Approved for processing"},
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Invoice approved successfully"
    assert data["status"] == "APPROVED"
    assert "journal_entry_id" in data
    assert "journal_entry_number" in data

    # Verify invoice status updated
    from src.models import Invoice
    invoice = db_session.query(Invoice).filter(Invoice.id == test_invoice.id).first()
    assert invoice.status == "APPROVED"
    assert invoice.posting_date is not None

    # Verify GL entries created
    from src.models import JournalEntry
    journal_entries = db_session.query(JournalEntry).filter(
        JournalEntry.invoice_id == test_invoice.id
    ).all()
    assert len(journal_entries) == 1
    assert journal_entries[0].total_debit == journal_entries[0].total_credit


def test_approve_invoice_already_approved(client: TestClient, db_session, test_tenant, test_invoice):
    """Test approving an already approved invoice"""

    # First approval
    client.post(
        f"/invoices/{test_invoice.id}/approve",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    # Second approval attempt
    response = client.post(
        f"/invoices/{test_invoice.id}/approve",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 400
    assert "Cannot approve invoice in APPROVED status" in response.json()["detail"]


def test_list_invoices(client: TestClient, db_session, test_tenant, test_invoice):
    """Test listing invoices with filters"""

    # Create another invoice
    from tests.conftest import test_customer
    from src.models import Invoice
    import uuid
    from datetime import datetime, timedelta

    invoice2 = Invoice(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_invoice.entity_id,
        customer_id=test_invoice.customer_id,
        invoice_number="INV-TEST-002",
        invoice_date=datetime.now(),
        due_date=datetime.now() + timedelta(days=45),
        currency="USD",
        exchange_rate=1.0,
        subtotal=2000.00,
        tax_amount=200.00,
        total_amount=2200.00,
        paid_amount=0.0,
        remaining_amount=2200.00,
        status="DRAFT",
        version=1,
        created_by="system"
    )
    db_session.add(invoice2)
    db_session.commit()

    # List all invoices
    response = client.get(
        "/invoices/",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 2

    # Filter by status
    response = client.get(
        "/invoices/?status=DRAFT",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    for invoice in data:
        assert invoice["status"] == "DRAFT"