from sqlalchemy.orm import Session
from datetime import datetime
import uuid
from typing import List, Dict, Tuple
from .models import (
    Invoice, InvoiceLine, JournalEntry, JournalEntryLine,
    GLAccount, PaymentAllocation, InvoiceStatus
)


class AccountingEngine:
    """Generates GL journal entries for financial transactions"""

    @staticmethod
    def generate_invoice_entries(db: Session, invoice: Invoice) -> JournalEntry:
        """Generate GL entries for invoice approval"""

        # 1. Create Journal Entry Header
        journal_entry = JournalEntry(
            id=uuid.uuid4(),
            tenant_id=invoice.tenant_id,
            entity_id=invoice.entity_id,
            journal_entry_number=f"JE-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
            entry_date=invoice.invoice_date,
            posting_date=datetime.utcnow(),
            description=f"Invoice {invoice.invoice_number} - {invoice.customer_id}",
            source_type="INVOICE",
            source_id=invoice.id,
            invoice_id=invoice.id,
            created_by="system",
        )

        db.add(journal_entry)
        db.flush()

        # 2. Get GL Accounts
        ar_account = AccountingEngine._get_ar_account(db, invoice.tenant_id, invoice.entity_id)

        # 3. Debit AR (total amount)
        line = JournalEntryLine(
            journal_entry_id=journal_entry.id,
            account_id=ar_account.id,
            line_number=1,
            debit_amount=invoice.total_amount,
            credit_amount=0,
            currency=invoice.currency,
            foreign_currency_amount=invoice.total_amount,
            exchange_rate=invoice.exchange_rate,
            description=f"AR - Customer {invoice.customer_id}",
            reference_id=invoice.id,
            reference_type="INVOICE"
        )
        db.add(line)

        # 4. Credit Revenue (per line)
        line_number = 2
        for inv_line in invoice.lines:
            revenue_account = db.query(GLAccount).filter(
                GLAccount.id == inv_line.revenue_account_id
            ).first()

            if not revenue_account:
                raise ValueError(f"Revenue account not found for line {inv_line.id}")

            # Check if deferred revenue
            if inv_line.revenue_recognition_method in ["TIME_BASED", "MILESTONE"]:
                # Use deferred revenue account
                deferred_account = db.query(GLAccount).filter(
                    GLAccount.id == inv_line.deferred_revenue_account_id
                ).first()

                if deferred_account:
                    account_id = deferred_account.id
                    inv_line.deferred_amount = inv_line.line_total
                else:
                    account_id = revenue_account.id
            else:
                account_id = revenue_account.id

            line = JournalEntryLine(
                journal_entry_id=journal_entry.id,
                account_id=account_id,
                line_number=line_number,
                debit_amount=0,
                credit_amount=inv_line.line_total,
                currency=invoice.currency,
                foreign_currency_amount=inv_line.line_total,
                exchange_rate=invoice.exchange_rate,
                description=f"Revenue - {inv_line.description[:50]}",
                reference_id=inv_line.id,
                reference_type="INVOICE_LINE"
            )
            db.add(line)
            line_number += 1

        # 5. Credit Tax (if any)
        if invoice.tax_amount > 0:
            tax_account = AccountingEngine._get_tax_account(db, invoice.tenant_id, invoice.entity_id)
            line = JournalEntryLine(
                journal_entry_id=journal_entry.id,
                account_id=tax_account.id,
                line_number=line_number,
                debit_amount=0,
                credit_amount=invoice.tax_amount,
                currency=invoice.currency,
                foreign_currency_amount=invoice.tax_amount,
                exchange_rate=invoice.exchange_rate,
                description=f"Tax on {invoice.invoice_number}",
                reference_id=invoice.id,
                reference_type="INVOICE"
            )
            db.add(line)

        # 6. Post journal entry
        journal_entry.is_posted = True
        journal_entry.posted_by = "system"
        journal_entry.posted_at = datetime.utcnow()

        # 7. Calculate totals
        journal_entry.total_debit = sum(l.debit_amount for l in journal_entry.lines)
        journal_entry.total_credit = sum(l.credit_amount for l in journal_entry.lines)

        db.commit()

        return journal_entry

    @staticmethod
    def generate_payment_entries(db: Session, payment, allocations: List[PaymentAllocation]) -> JournalEntry:
        """Generate GL entries for payment application"""

        # 1. Create Journal Entry Header
        journal_entry = JournalEntry(
            id=uuid.uuid4(),
            tenant_id=payment.tenant_id,
            entity_id=payment.entity_id,
            journal_entry_number=f"JE-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
            entry_date=payment.payment_date,
            posting_date=datetime.utcnow(),
            description=f"Payment {payment.payment_number} - {payment.customer_id}",
            source_type="PAYMENT",
            source_id=payment.id,
            created_by="system",
        )

        db.add(journal_entry)
        db.flush()

        # 2. Debit Cash/Bank
        cash_account = AccountingEngine._get_cash_account(db, payment.tenant_id, payment.entity_id)
        line = JournalEntryLine(
            journal_entry_id=journal_entry.id,
            account_id=cash_account.id,
            line_number=1,
            debit_amount=payment.total_amount,
            credit_amount=0,
            currency=payment.currency,
            foreign_currency_amount=payment.total_amount,
            exchange_rate=payment.exchange_rate,
            description=f"Cash receipt - {payment.payment_reference or 'N/A'}",
            reference_id=payment.id,
            reference_type="PAYMENT"
        )
        db.add(line)

        # 3. Credit AR Control (per allocation)
        line_number = 2
        for allocation in allocations:
            ar_account = AccountingEngine._get_ar_account(db, payment.tenant_id, payment.entity_id)
            line = JournalEntryLine(
                journal_entry_id=journal_entry.id,
                account_id=ar_account.id,
                line_number=line_number,
                debit_amount=0,
                credit_amount=allocation.amount_applied,
                currency=payment.currency,
                foreign_currency_amount=allocation.amount_applied,
                exchange_rate=payment.exchange_rate,
                description=f"AR - Invoice {allocation.invoice.invoice_number}",
                reference_id=allocation.invoice_id,
                reference_type="INVOICE"
            )
            db.add(line)
            line_number += 1

            # 4. Handle discount if any
            if allocation.discount_taken > 0:
                discount_account = AccountingEngine._get_discount_account(db, payment.tenant_id, payment.entity_id)
                line = JournalEntryLine(
                    journal_entry_id=journal_entry.id,
                    account_id=discount_account.id,
                    line_number=line_number,
                    debit_amount=0,
                    credit_amount=allocation.discount_taken,
                    currency=payment.currency,
                    foreign_currency_amount=allocation.discount_taken,
                    exchange_rate=payment.exchange_rate,
                    description=f"Discount on invoice {allocation.invoice.invoice_number}",
                    reference_id=allocation.invoice_id,
                    reference_type="INVOICE"
                )
                db.add(line)
                line_number += 1

        # 5. Post journal entry
        journal_entry.is_posted = True
        journal_entry.posted_by = "system"
        journal_entry.posted_at = datetime.utcnow()

        journal_entry.total_debit = sum(l.debit_amount for l in journal_entry.lines)
        journal_entry.total_credit = sum(l.credit_amount for l in journal_entry.lines)

        db.commit()

        return journal_entry

    @staticmethod
    def _get_ar_account(db: Session, tenant_id: UUID, entity_id: UUID) -> GLAccount:
        """Get AR control account"""
        return db.query(GLAccount).filter(
            GLAccount.tenant_id == tenant_id,
            GLAccount.entity_id == entity_id,
            GLAccount.account_type == "ASSET",
            GLAccount.is_control_account == True,
            GLAccount.account_code.like("1%")  # Assuming asset accounts start with 1
        ).first() or AccountingEngine._create_default_account(db, tenant_id, entity_id, "1200", "Accounts Receivable",
                                                              "ASSET", "D", True)

    @staticmethod
    def _get_cash_account(db: Session, tenant_id: UUID, entity_id: UUID) -> GLAccount:
        """Get cash/bank account"""
        return db.query(GLAccount).filter(
            GLAccount.tenant_id == tenant_id,
            GLAccount.entity_id == entity_id,
            GLAccount.account_type == "ASSET",
            GLAccount.account_code.like("1%")
        ).first() or AccountingEngine._create_default_account(db, tenant_id, entity_id, "1010", "Cash", "ASSET", "D",
                                                              False)

    @staticmethod
    def _get_tax_account(db: Session, tenant_id: UUID, entity_id: UUID) -> GLAccount:
        """Get tax liability account"""
        return db.query(GLAccount).filter(
            GLAccount.tenant_id == tenant_id,
            GLAccount.entity_id == entity_id,
            GLAccount.account_type == "LIABILITY",
            GLAccount.account_code.like("2%")
        ).first() or AccountingEngine._create_default_account(db, tenant_id, entity_id, "2200", "Sales Tax Payable",
                                                              "LIABILITY", "C", False)

    @staticmethod
    def _get_discount_account(db: Session, tenant_id: UUID, entity_id: UUID) -> GLAccount:
        """Get discount account"""
        return db.query(GLAccount).filter(
            GLAccount.tenant_id == tenant_id,
            GLAccount.entity_id == entity_id,
            GLAccount.account_type == "EXPENSE",
            GLAccount.account_code.like("5%")
        ).first() or AccountingEngine._create_default_account(db, tenant_id, entity_id, "5400", "Discount Given",
                                                              "EXPENSE", "D", False)

    @staticmethod
    def _create_default_account(db: Session, tenant_id: UUID, entity_id: UUID,
                                code: str, name: str, account_type: str,
                                normal_balance: str, is_control: bool) -> GLAccount:
        """Create default GL account if not exists"""
        account = GLAccount(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            entity_id=entity_id,
            account_code=code,
            account_name=name,
            account_type=account_type,
            normal_balance=normal_balance,
            is_control_account=is_control,
            is_active=True
        )
        db.add(account)
        db.commit()
        return account