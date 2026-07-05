#!/usr/bin/env python
"""
Seed script to populate initial data for the AR Invoicing Prototype.
Run this script to set up test data including tenants, customers, and GL accounts.
"""

import sys
import os
import uuid
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.database import SessionLocal, engine, Base
from src.models import (
    Tenant, LegalEntity, Customer, GLAccount,
    Invoice, InvoiceLine, ExchangeRate,
    InvoiceStatus, PaymentStatus
)


def seed_database():
    """Seed the database with initial test data"""

    print("🌱 Starting database seeding...")

    # Create tables
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        # 1. Create Tenant
        print("📦 Creating tenant...")
        tenant = Tenant(
            id=uuid.uuid4(),
            name="Acme Corporation",
            base_currency="USD",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.add(tenant)
        db.flush()

        # 2. Create Legal Entities
        print("🏢 Creating legal entities...")

        parent_entity = LegalEntity(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            parent_entity_id=None,
            name="Acme Corporation - Parent",
            functional_currency="USD",
            is_active=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.add(parent_entity)
        db.flush()

        subsidiary_a = LegalEntity(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            parent_entity_id=parent_entity.id,
            name="Acme Europe GmbH",
            functional_currency="EUR",
            is_active=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.add(subsidiary_a)

        subsidiary_b = LegalEntity(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            parent_entity_id=parent_entity.id,
            name="Acme Asia Pte Ltd",
            functional_currency="SGD",
            is_active=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.add(subsidiary_b)
        db.flush()

        # 3. Create GL Accounts
        print("📊 Creating GL accounts...")

        gl_accounts = []
        accounts_data = [
            ("1000", "Cash - Operating", "ASSET", "D", False),
            ("1010", "Cash - USD Account", "ASSET", "D", False),
            ("1020", "Cash - EUR Account", "ASSET", "D", False),
            ("1200", "Accounts Receivable", "ASSET", "D", True),
            ("1210", "Intercompany Receivable", "ASSET", "D", False),
            ("1300", "Inventory", "ASSET", "D", False),
            ("2000", "Accounts Payable", "LIABILITY", "C", True),
            ("2100", "Intercompany Payable", "LIABILITY", "C", False),
            ("2200", "Sales Tax Payable", "LIABILITY", "C", False),
            ("2300", "Deferred Revenue", "LIABILITY", "C", False),
            ("2400", "Accrued Expenses", "LIABILITY", "C", False),
            ("4000", "Revenue - Services", "REVENUE", "C", False),
            ("4010", "Revenue - Products", "REVENUE", "C", False),
            ("4020", "Intercompany Revenue", "REVENUE", "C", False),
            ("5000", "Cost of Goods Sold", "EXPENSE", "D", False),
            ("5100", "Operating Expenses", "EXPENSE", "D", False),
            ("5400", "Discount Given", "EXPENSE", "D", False),
            ("6000", "Bad Debt Expense", "EXPENSE", "D", False),
        ]

        # Create accounts for each entity
        for entity in [parent_entity, subsidiary_a, subsidiary_b]:
            for code, name, account_type, normal_balance, is_control in accounts_data:
                # Skip some accounts for subsidiaries to simulate different chart structures
                if entity != parent_entity and code in ["1000", "1010", "1210", "2100"]:
                    continue

                account = GLAccount(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    entity_id=entity.id,
                    account_code=code,
                    account_name=name,
                    account_type=account_type,
                    normal_balance=normal_balance,
                    is_control_account=is_control,
                    is_active=True,
                    created_at=datetime.utcnow()
                )
                db.add(account)
                gl_accounts.append(account)

        db.flush()

        # 4. Create Customers
        print("👥 Creating customers...")

        customers = []
        customer_data = [
            ("CUST-001", "TechCorp Solutions", "techcorp@example.com", "USD", 30, 100000),
            ("CUST-002", "Global Retail Inc", "retail@example.com", "USD", 45, 50000),
            ("CUST-003", "EuroServices GmbH", "euro@example.com", "EUR", 30, 75000),
            ("CUST-004", "AsiaTrading Pte Ltd", "asia@example.com", "SGD", 30, 60000),
            ("CUST-005", "MegaMart Corporation", "megamart@example.com", "USD", 15, 200000),
        ]

        for code, name, email, currency, terms, limit in customer_data:
            # Assign appropriate entity
            if currency == "EUR":
                entity = subsidiary_a
            elif currency == "SGD":
                entity = subsidiary_b
            else:
                entity = parent_entity

            customer = Customer(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                entity_id=entity.id,
                name=name,
                customer_code=code,
                email=email,
                default_currency=currency,
                credit_terms_days=terms,
                credit_limit=limit,
                is_active=True,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            db.add(customer)
            customers.append(customer)

        db.flush()

        # 5. Create Exchange Rates
        print("💱 Creating exchange rates...")

        rates = [
            ("USD", "EUR", 0.85, datetime.now() - timedelta(days=1)),
            ("USD", "EUR", 0.84, datetime.now() - timedelta(days=7)),
            ("USD", "GBP", 0.73, datetime.now() - timedelta(days=1)),
            ("USD", "SGD", 1.35, datetime.now() - timedelta(days=1)),
            ("EUR", "USD", 1.18, datetime.now() - timedelta(days=1)),
            ("EUR", "GBP", 0.86, datetime.now() - timedelta(days=1)),
            ("SGD", "USD", 0.74, datetime.now() - timedelta(days=1)),
        ]

        for from_cur, to_cur, rate, date in rates:
            exchange_rate = ExchangeRate(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                from_currency=from_cur,
                to_currency=to_cur,
                rate=rate,
                rate_date=date,
                rate_type="SPOT",
                source="SEED",
                created_at=datetime.utcnow()
            )
            db.add(exchange_rate)

        db.flush()

        # 6. Create Invoices
        print("📄 Creating invoices...")

        # Map customers to their GL accounts
        def get_revenue_account(entity_id):
            account = db.query(GLAccount).filter(
                GLAccount.entity_id == entity_id,
                GLAccount.account_code == "4000"
            ).first()
            return account.id if account else gl_accounts[0].id

        def get_ar_account(entity_id):
            account = db.query(GLAccount).filter(
                GLAccount.entity_id == entity_id,
                GLAccount.account_code == "1200"
            ).first()
            return account.id if account else gl_accounts[0].id

        invoices = []

        # Create invoices for each customer
        for i, customer in enumerate(customers):
            # Create 2-3 invoices per customer
            num_invoices = 2 + (i % 2)  # 2 or 3 invoices

            for j in range(num_invoices):
                invoice_date = datetime.now() - timedelta(days=i * 15 + j * 7)
                due_date = invoice_date + timedelta(days=customer.credit_terms_days)

                # Different statuses for variety
                if j == 0:
                    status = "PAID"
                    paid_amount = 1100.00
                elif j == 1:
                    status = "PARTIALLY_PAID"
                    paid_amount = 400.00
                else:
                    status = "APPROVED"
                    paid_amount = 0.0

                invoice = Invoice(
                    id=uuid.uuid4(),
                    tenant_id=tenant.id,
                    entity_id=customer.entity_id,
                    customer_id=customer.id,
                    invoice_number=f"INV-{datetime.now().strftime('%Y%m')}-{i + 1:02d}{j + 1:02d}",
                    invoice_date=invoice_date,
                    due_date=due_date,
                    posting_date=invoice_date if status != "DRAFT" else None,
                    currency=customer.default_currency,
                    exchange_rate=1.0 if customer.default_currency == "USD" else 0.85,
                    subtotal=1000.00 + (j * 250),
                    tax_amount=100.00 + (j * 25),
                    total_amount=1100.00 + (j * 275),
                    paid_amount=paid_amount,
                    remaining_amount=(1100.00 + (j * 275)) - paid_amount,
                    is_intercompany=False,
                    status=status,
                    version=1,
                    customer_po_number=f"PO-{customer.customer_code}-{j + 1:03d}",
                    created_by="seed_script",
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                db.add(invoice)
                invoices.append(invoice)

                # Add line items
                line = InvoiceLine(
                    id=uuid.uuid4(),
                    invoice_id=invoice.id,
                    line_number=1,
                    product_code=f"PROD-{i + 1:02d}{j + 1:02d}",
                    description=f"{customer.name} - Service Package {j + 1}",
                    quantity=1.0,
                    unit_price=1000.00 + (j * 250),
                    discount_percentage=0.0,
                    line_total=1000.00 + (j * 250),
                    tax_percentage=10.0,
                    tax_amount=100.00 + (j * 25),
                    revenue_recognition_method="POINT_IN_TIME" if j < 2 else "TIME_BASED",
                    deferred_amount=0.0 if j < 2 else (1000.00 + (j * 250)),
                    recognized_amount=0.0,
                    revenue_account_id=get_revenue_account(customer.entity_id),
                    deferred_revenue_account_id=db.query(GLAccount).filter(
                        GLAccount.entity_id == customer.entity_id,
                        GLAccount.account_code == "2300"
                    ).first().id if j >= 2 else None,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                db.add(line)

        db.flush()

        # 7. Create Intercompany Invoice
        print("🔄 Creating intercompany invoice...")

        # Get customers from different subsidiaries
        cust_a = customers[0]  # TechCorp (Parent)
        cust_b = customers[2]  # EuroServices (Subsidiary A)

        if cust_a and cust_b:
            intercompany_invoice = Invoice(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                entity_id=cust_a.entity_id,
                customer_id=cust_b.id,
                invoice_number=f"IC-INV-{datetime.now().strftime('%Y%m')}-001",
                invoice_date=datetime.now() - timedelta(days=5),
                due_date=datetime.now() + timedelta(days=25),
                posting_date=None,
                currency="USD",
                exchange_rate=1.0,
                subtotal=5000.00,
                tax_amount=500.00,
                total_amount=5500.00,
                paid_amount=0.0,
                remaining_amount=5500.00,
                is_intercompany=True,
                intercompany_partner_id=cust_b.entity_id,
                status="DRAFT",
                version=1,
                customer_po_number="IC-PO-001",
                created_by="seed_script",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            db.add(intercompany_invoice)

            # Add line items
            line = InvoiceLine(
                id=uuid.uuid4(),
                invoice_id=intercompany_invoice.id,
                line_number=1,
                product_code="IC-SVC-001",
                description="Intercompany Services - Consulting",
                quantity=50.0,
                unit_price=100.00,
                discount_percentage=0.0,
                line_total=5000.00,
                tax_percentage=10.0,
                tax_amount=500.00,
                revenue_recognition_method="POINT_IN_TIME",
                deferred_amount=0.0,
                recognized_amount=0.0,
                revenue_account_id=get_revenue_account(cust_a.entity_id),
                is_intercompany=True,
                intercompany_markup_percentage=15.0,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            db.add(line)

        # 8. Create sample payments
        print("💳 Creating sample payments...")

        from src.models import Payment, PaymentAllocation

        # Create a payment for the first invoice
        first_invoice = invoices[0] if invoices else None
        if first_invoice:
            payment = Payment(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                entity_id=first_invoice.entity_id,
                customer_id=first_invoice.customer_id,
                payment_number=f"PAY-{datetime.now().strftime('%Y%m')}-001",
                payment_date=first_invoice.invoice_date + timedelta(days=20),
                payment_method="WIRE",
                payment_reference="BANK-REF-001",
                currency=first_invoice.currency,
                exchange_rate=1.0,
                total_amount=1100.00,
                unallocated_amount=0.0,
                status="APPLIED",
                is_reconciled=True,
                created_by="seed_script",
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            db.add(payment)
            db.flush()

            # Create allocation
            allocation = PaymentAllocation(
                id=uuid.uuid4(),
                tenant_id=tenant.id,
                payment_id=payment.id,
                invoice_id=first_invoice.id,
                amount_applied=1100.00,
                discount_taken=0.0,
                write_off_amount=0.0,
                allocation_date=payment.payment_date,
                is_reversed=False,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            db.add(allocation)

        # Commit all changes
        db.commit()

        print("\n✅ Database seeding completed successfully!")
        print(f"\n📊 Summary:")
        print(f"   - Tenant: {tenant.name}")
        print(f"   - Legal Entities: 3 (1 Parent, 2 Subsidiaries)")
        print(f"   - GL Accounts: {len(gl_accounts)}")
        print(f"   - Customers: {len(customers)}")
        print(f"   - Invoices: {len(invoices)} (including 1 intercompany)")
        print(f"   - Exchange Rates: {len(rates)}")
        print(f"   - Payments: 1")
        print("\n🚀 You can now run the API server with: uvicorn src.main:app --reload")

    except Exception as e:
        print(f"\n❌ Error seeding database: {str(e)}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()