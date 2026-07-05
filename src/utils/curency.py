from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional
import uuid
from ..models import ExchangeRate


class CurrencyConverter:
    """Handles multi-currency conversions and exchange rate management"""

    @staticmethod
    def get_exchange_rate(
            db: Session,
            from_currency: str,
            to_currency: str,
            date: datetime,
            tenant_id: uuid.UUID,
            rate_type: str = "SPOT"
    ) -> float:
        """Get exchange rate between two currencies for a specific date"""

        if from_currency == to_currency:
            return 1.0

        # Try to get direct rate
        rate = db.query(ExchangeRate).filter(
            ExchangeRate.tenant_id == tenant_id,
            ExchangeRate.from_currency == from_currency,
            ExchangeRate.to_currency == to_currency,
            ExchangeRate.rate_date <= date,
            ExchangeRate.rate_type == rate_type
        ).order_by(ExchangeRate.rate_date.desc()).first()

        if rate:
            return rate.rate

        # Try cross rate via base currency (USD)
        if from_currency != "USD" and to_currency != "USD":
            rate1 = CurrencyConverter.get_exchange_rate(
                db, from_currency, "USD", date, tenant_id, rate_type
            )
            rate2 = CurrencyConverter.get_exchange_rate(
                db, "USD", to_currency, date, tenant_id, rate_type
            )
            return rate1 * rate2

        # Return default rate if not found
        return 1.0

    @staticmethod
    def convert(
            db: Session,
            amount: float,
            from_currency: str,
            to_currency: str,
            date: datetime,
            tenant_id: uuid.UUID
    ) -> float:
        """Convert amount from one currency to another"""

        if from_currency == to_currency:
            return amount

        rate = CurrencyConverter.get_exchange_rate(
            db, from_currency, to_currency, date, tenant_id
        )

        converted = amount * rate

        # Round to 2 decimal places for most currencies
        return round(converted, 2)

    @staticmethod
    def set_exchange_rate(
            db: Session,
            from_currency: str,
            to_currency: str,
            rate: float,
            rate_date: datetime,
            tenant_id: uuid.UUID,
            rate_type: str = "SPOT",
            source: str = "MANUAL"
    ) -> ExchangeRate:
        """Manually set exchange rate"""

        exchange_rate = ExchangeRate(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            from_currency=from_currency,
            to_currency=to_currency,
            rate=rate,
            rate_date=rate_date,
            rate_type=rate_type,
            source=source,
            created_at=datetime.utcnow()
        )

        db.add(exchange_rate)
        db.commit()
        db.refresh(exchange_rate)

        return exchange_rate