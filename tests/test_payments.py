import pytest
from fastapi.testclient import TestClient
import uuid
from datetime import datetime, timedelta

from src.models import Invoice, InvoiceStatus, PaymentStatus


def test_record_payment_fifo(client: TestClient, db_session, test_tenant, test_entity, test_customer, test_gl_accounts):
    """Test recording a payment with FIFO allocation"""

    # Create an approved invoice
    from src.models import Invoice
    import uuid

    invoice = Invoice(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_entity.id,
        customer_id=test_customer.id,
        invoice_number="INV-FIFO-001",
        invoice_date=datetime.now() - timedelta(days=10),
        due_date=datetime.now() + timedelta(days=20),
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
    db_session.add(invoice)
    db_session.commit()

    # Record payment
    payment_data = {
        "tenant_id": str(test_tenant.id),
        "entity_id": str(test_entity.id),
        "customer_id": str(test_customer.id),
        "payment_date": datetime.now().isoformat(),
        "payment_method": "WIRE",
        "payment_reference": "BANK-REF-001",
        "amount": 1100.00,
        "currency": "USD",
        "exchange_rate": 1.0,
        "allocation_strategy": "FIFO",
        "idempotency_key": f"test-key-{uuid.uuid4()}"
    }

    response = client.post(
        "/payments/",
        json=payment_data,
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 201
    data = response.json()
    assert data["payment_number"].startswith("PAY-")
    assert data["total_amount"] == 1100.0
    assert data["unallocated_amount"] == 0.0
    assert data["status"] == "APPLIED"
    assert len(data["allocations"]) >= 1

    # Verify invoice status updated
    db_session.refresh(invoice)
    assert invoice.status == "PAID"
    assert invoice.paid_amount == 1100.0
    assert invoice.remaining_amount == 0.0


def test_record_payment_partial(client: TestClient, db_session, test_tenant, test_entity, test_customer,
                                test_gl_accounts):
    """Test recording a partial payment"""

    # Create an approved invoice
    from src.models import Invoice
    import uuid

    invoice = Invoice(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_entity.id,
        customer_id=test_customer.id,
        invoice_number="INV-PARTIAL-001",
        invoice_date=datetime.now() - timedelta(days=10),
        due_date=datetime.now() + timedelta(days=20),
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
    db_session.add(invoice)
    db_session.commit()

    # Record partial payment
    payment_data = {
        "tenant_id": str(test_tenant.id),
        "entity_id": str(test_entity.id),
        "customer_id": str(test_customer.id),
        "payment_date": datetime.now().isoformat(),
        "payment_method": "WIRE",
        "payment_reference": "BANK-REF-002",
        "amount": 500.00,  # Partial payment
        "currency": "USD",
        "exchange_rate": 1.0,
        "allocation_strategy": "FIFO",
        "idempotency_key": f"test-key-{uuid.uuid4()}"
    }

    response = client.post(
        "/payments/",
        json=payment_data,
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 201
    data = response.json()
    assert data["total_amount"] == 500.0
    assert data["unallocated_amount"] == 0.0
    assert data["status"] == "APPLIED"

    # Verify invoice status updated to PARTIALLY_PAID
    db_session.refresh(invoice)
    assert invoice.status == "PARTIALLY_PAID"
    assert invoice.paid_amount == 500.0
    assert invoice.remaining_amount == 600.0


def test_record_payment_specific_allocation(client: TestClient, db_session, test_tenant, test_entity, test_customer,
                                            test_gl_accounts):
    """Test recording a payment with specific invoice allocation"""

    # Create two approved invoices
    from src.models import Invoice
    import uuid

    invoice1 = Invoice(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_entity.id,
        customer_id=test_customer.id,
        invoice_number="INV-SPEC-001",
        invoice_date=datetime.now() - timedelta(days=20),
        due_date=datetime.now() + timedelta(days=10),
        currency="USD",
        exchange_rate=1.0,
        subtotal=500.00,
        tax_amount=50.00,
        total_amount=550.00,
        paid_amount=0.0,
        remaining_amount=550.00,
        status="APPROVED",
        version=1,
        created_by="system"
    )
    db_session.add(invoice1)

    invoice2 = Invoice(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_entity.id,
        customer_id=test_customer.id,
        invoice_number="INV-SPEC-002",
        invoice_date=datetime.now() - timedelta(days=5),
        due_date=datetime.now() + timedelta(days=25),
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
    db_session.add(invoice2)
    db_session.commit()

    # Record payment with specific allocation
    payment_data = {
        "tenant_id": str(test_tenant.id),
        "entity_id": str(test_entity.id),
        "customer_id": str(test_customer.id),
        "payment_date": datetime.now().isoformat(),
        "payment_method": "CHECK",
        "payment_reference": "CHECK-001",
        "amount": 1000.00,
        "currency": "USD",
        "exchange_rate": 1.0,
        "allocation_strategy": "SPECIFIC",
        "allocations": [
            {
                "invoice_id": str(invoice1.id),
                "amount": 550.00,
                "discount_taken": 0
            },
            {
                "invoice_id": str(invoice2.id),
                "amount": 450.00,
                "discount_taken": 0
            }
        ],
        "idempotency_key": f"test-key-{uuid.uuid4()}"
    }

    response = client.post(
        "/payments/",
        json=payment_data,
        headers={"x-tenant-id": str(test_tenant.id)}
    )

    assert response.status_code == 201
    data = response.json()
    assert data["total_amount"] == 1000.0
    assert data["unallocated_amount"] == 0.0
    assert data["status"] == "APPLIED"

    # Verify both invoices updated
    db_session.refresh(invoice1)
    db_session.refresh(invoice2)
    assert invoice1.status == "PAID"
    assert invoice1.remaining_amount == 0.0
    assert invoice2.status == "PARTIALLY_PAID"
    assert invoice2.remaining_amount == 650.0


def test_record_payment_idempotency(client: TestClient, db_session, test_tenant, test_entity, test_customer,
                                    test_gl_accounts):
    """Test idempotency for payment operations"""

    # Create an approved invoice
    from src.models import Invoice
    import uuid

    invoice = Invoice(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        entity_id=test_entity.id,
        customer_id=test_customer.id,
        invoice_number="INV-IDEM-001",
        invoice_date=datetime.now() - timedelta(days=10),
        due_date=datetime.now() + timedelta(days=20),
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
    db_session.add(invoice)
    db_session.commit()

    idempotency_key = f"idem-test-{uuid.uuid4()}"

    payment_data = {
        "tenant_id": str(test_tenant.id),
        "entity_id": str(test_entity.id),
        "customer_id": str(test_customer.id),
        "payment_date": datetime.now().isoformat(),
        "payment_method": "WIRE",
        "payment_reference": "BANK-REF-003",
        "amount": 1100.00,
        "currency": "USD",
        "exchange_rate": 1.0,
        "allocation_strategy": "FIFO",
        "idempotency_key": idempotency_key
    }

    # First request
    response1 = client.post(
        "/payments/",
        json=payment_data,
        headers={"x-tenant-id": str(test_tenant.id)}
    )
    assert response1.status_code == 201

    # Second request with same idempotency key
    response2 = client.post(
        "/payments/",
        json=payment_data,
        headers={"x-tenant-id": str(test_tenant.id)}
    )
    assert response2.status_code == 201

    # Should return same response
    assert response1.json() == response2.json()

    # Should not create duplicate payment
    from src.models import Payment
    payments = db_session.query(Payment).filter(
        Payment.customer_id == test_customer.id
    ).all()
    assert len(payments) == 1  # Only one payment created