from sqlalchemy.orm import Session
from datetime import datetime
import uuid
import json
from typing import Dict, Any, Optional
from ..models import AuditLog


class AuditLogger:
    """Handles audit logging for all operations"""

    @staticmethod
    def log_operation(
            db: Session,
            table_name: str,
            record_id: uuid.UUID,
            operation: str,  # CREATE, UPDATE, DELETE
            tenant_id: uuid.UUID,
            before_state: Optional[Dict] = None,
            after_state: Optional[Dict] = None,
            changed_fields: Optional[Dict] = None,
            user_id: Optional[str] = None,
            user_ip: Optional[str] = None,
            reason: Optional[str] = None,
            transaction_id: Optional[uuid.UUID] = None,
            version_number: Optional[int] = None
    ) -> AuditLog:
        """Create an audit log entry"""

        audit_log = AuditLog(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            table_name=table_name,
            record_id=record_id,
            operation=operation,
            before_state=before_state,
            after_state=after_state,
            changed_fields=changed_fields,
            user_id=user_id or "system",
            user_ip=user_ip,
            reason=reason,
            transaction_id=transaction_id or uuid.uuid4(),
            version_number=version_number or 1,
            created_at=datetime.utcnow()
        )

        db.add(audit_log)
        db.commit()

        return audit_log

    @staticmethod
    def get_audit_history(
            db: Session,
            table_name: str,
            record_id: uuid.UUID,
            tenant_id: uuid.UUID,
            limit: int = 100
    ) -> List[AuditLog]:
        """Retrieve audit history for a specific record"""
        return db.query(AuditLog).filter(
            AuditLog.tenant_id == tenant_id,
            AuditLog.table_name == table_name,
            AuditLog.record_id == record_id
        ).order_by(AuditLog.created_at.desc()).limit(limit).all()

    @staticmethod
    def serialize_record(record: Any, fields: List[str] = None) -> Dict:
        """Serialize a SQLAlchemy record to dict for audit storage"""
        if not record:
            return None

        result = {}
        for column in record.__table__.columns:
            if fields and column.name not in fields:
                continue
            value = getattr(record, column.name)
            if isinstance(value, datetime):
                result[column.name] = value.isoformat()
            elif isinstance(value, uuid.UUID):
                result[column.name] = str(value)
            else:
                result[column.name] = value

        return result

    @staticmethod
    def get_changed_fields(before: Dict, after: Dict) -> Dict:
        """Compare before and after states and return changed fields"""
        if not before or not after:
            return {}

        changed = {}
        for key in after:
            if key in before and before[key] != after[key]:
                changed[key] = {
                    "before": before[key],
                    "after": after[key]
                }

        return changed