from fastapi import APIRouter, Depends, HTTPException, Header, Path, Query
from sqlalchemy.orm import Session
from typing import List, Optional
import uuid

from ..database import SessionLocal, JournalEntry, JournalEntryLine, GLAccount
from ..schemas import JournalEntryResponse

router = APIRouter(prefix="/journal-entries", tags=["Journal Entries"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/", response_model=List[JournalEntryResponse])
def get_journal_entries(
        invoice_id: Optional[uuid.UUID] = Query(None),
        source_type: Optional[str] = Query(None),
        db: Session = Depends(get_db),
        x_tenant_id: str = Header(...)
):
    """Retrieve GL entries with optional filters"""

    query = db.query(JournalEntry).filter(JournalEntry.tenant_id == x_tenant_id)

    if invoice_id:
        query = query.filter(JournalEntry.invoice_id == invoice_id)

    if source_type:
        query = query.filter(JournalEntry.source_type == source_type)

    journal_entries = query.order_by(JournalEntry.entry_date.desc()).limit(100).all()

    results = []
    for je in journal_entries:
        lines = []
        for line in je.lines:
            account = db.query(GLAccount).filter(GLAccount.id == line.account_id).first()
            lines.append({
                "line_number": line.line_number,
                "account_code": account.account_code if account else "Unknown",
                "account_name": account.account_name if account else "Unknown",
                "debit_amount": line.debit_amount,
                "credit_amount": line.credit_amount,
                "description": line.description
            })

        results.append(JournalEntryResponse(
            id=je.id,
            journal_entry_number=je.journal_entry_number,
            entry_date=je.entry_date,
            description=je.description,
            source_type=je.source_type,
            source_id=je.source_id,
            is_posted=je