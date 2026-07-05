import pytest
from fastapi.testclient import TestClient
import uuid
from datetime import datetime, timedelta


def test_get_journal_entries_by_invoice(client: TestClient, db_session, test_tenant, test_invoice):
    """Test retrieving GL entries for an invoice"""

    # First approve invoice to generate GL entries
    client.post(
        f"/invoices/{test_invoice.id}/approve",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    # Get journal entries for the invoice
    response = client.get(
        f"/journal-entries/?invoice_id={test_invoice.id}",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1

    journal_entry = data[0]
    assert journal_entry["source_type"] == "INVOICE"
    assert journal_entry["source_id"] == str(test_invoice.id)
    assert journal_entry["is_posted"] == True
    assert journal_entry["total_debit"] == journal_entry["total_credit"]
    assert len(journal_entry["lines"]) >= 2  # At least AR debit and Revenue credit

    # Verify lines
    has_debit = False
    has_credit = False
    for line in journal_entry["lines"]:
        if line["debit_amount"] > 0:
            has_debit = True
        if line["credit_amount"] > 0:
            has_credit = True

    assert has_debit
    assert has_credit


def test_get_journal_entries_by_type(client: TestClient, db_session, test_tenant, test_invoice):
    """Test filtering journal entries by source type"""

    # Create and approve invoice
    client.post(
        f"/invoices/{test_invoice.id}/approve",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    # Get all journal entries
    response = client.get(
        "/journal-entries/",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1

    # Filter by source type
    response = client.get(
        "/journal-entries/?source_type=INVOICE",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    for entry in data:
        assert entry["source_type"] == "INVOICE"


def test_get_journal_entries_no_results(client: TestClient, db_session, test_tenant):
    """Test getting journal entries with no results"""

    response = client.get(
        f"/journal-entries/?invoice_id={uuid.uuid4()}",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert data == []


def test_journal_entry_balance_validation(client: TestClient, db_session, test_tenant, test_entity, test_customer,
                                          test_gl_accounts):
    """Test that journal entries are always balanced"""

    # Create invoice with multiple lines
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
                "description": "Service 1",
                "quantity": 5,
                "unit_price": 100.0,
                "discount_percentage": 0,
                "tax_percentage": 10.0,
                "revenue_recognition_method": "POINT_IN_TIME",
                "revenue_account_id": str(test_gl_accounts[1].id)
            },
            {
                "description": "Service 2",
                "quantity": 3,
                "unit_price": 200.0,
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

    assert response.status_code == 201
    invoice_id = response.json()["id"]

    # Approve invoice
    response = client.post(
        f"/invoices/{invoice_id}/approve",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200

    # Get journal entries
    response = client.get(
        f"/journal-entries/?invoice_id={invoice_id}",
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1

    journal_entry = data[0]
    assert journal_entry["total_debit"] == journal_entry["total_credit