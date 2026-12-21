import json
from sqlalchemy import Column, Integer, String, Float, Date, ForeignKey, DateTime, Text
from datetime import datetime, timezone
from app.database import Base


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    date = Column(Date, nullable=False)
    # Foodics (POS) data
    foodics_cash = Column(Float, default=0)
    foodics_knet = Column(Float, default=0)
    foodics_link = Column(Float, default=0)
    foodics_wamd = Column(Float, default=0)
    foodics_talabat = Column(Float, default=0)
    foodics_keeta = Column(Float, default=0)
    foodics_jahez = Column(Float, default=0)
    foodics_other = Column(Float, default=0)
    foodics_snoonu = Column(Float, default=0)
    foodics_website = Column(Float, default=0)
    # Physical data
    physical_cash = Column(Float, default=0)
    physical_knet = Column(Float, default=0)
    physical_link = Column(Float, default=0)
    physical_wamd = Column(Float, default=0)
    physical_talabat = Column(Float, default=0)
    physical_keeta = Column(Float, default=0)
    physical_jahez = Column(Float, default=0)
    physical_other = Column(Float, default=0)
    physical_snoonu = Column(Float, default=0)
    physical_website = Column(Float, default=0)  # website orders, paid through TAP
    # Cancelled/Returns data
    cancelled_cash = Column(Float, default=0)
    cancelled_knet = Column(Float, default=0)
    cancelled_link = Column(Float, default=0)
    cancelled_talabat = Column(Float, default=0)
    cancelled_keeta = Column(Float, default=0)
    cancelled_jahez = Column(Float, default=0)
    cancelled_snoonu = Column(Float, default=0)
    cancelled_website = Column(Float, default=0)
    # Delivery charges inside the POS sales, per payment method, as JSON {"website": 0.5}; booked as delivery income.
    delivery_charges = Column(Text, nullable=True)
    # Attachment
    attachment_path = Column(String, nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class SaleReturn(Base):
    __tablename__ = "sale_returns"

    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    date = Column(Date, nullable=False)
    return_type = Column(String, nullable=False)  # return, cancellation
    quantity = Column(Integer, default=0)
    amount = Column(Float, default=0)
    reason = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# Daily sale figures: POS ("foodics_*") is the system record of sales; "physical_*" is the closing count of takings.
SALE_METHODS = ("cash", "knet", "link", "wamd", "talabat", "keeta", "jahez", "other", "snoonu", "website")


def _f(s, name: str) -> float:
    return float(getattr(s, name, 0) or 0)


def has_pos_figures(s) -> bool:
    return any(abs(_f(s, f"foodics_{m}")) > 1e-9 or abs(_f(s, f"cancelled_{m}")) > 1e-9 for m in SALE_METHODS)


def has_count(s) -> bool:
    return any(abs(_f(s, f"physical_{m}")) > 1e-9 for m in SALE_METHODS)


def pos_net(s, m: str) -> float:
    return _f(s, f"foodics_{m}") - _f(s, f"cancelled_{m}")


def delivery(s, m: str) -> float:
    """Delivery charges collected through a payment method on the day (part of its POS sales)."""
    try:
        return float(json.loads(s.delivery_charges or "{}").get(m, 0) or 0)
    except (ValueError, AttributeError):
        return 0.0


def revenue(s, m: str) -> float:
    """Sales booked for a payment method: POS sales less refunds, or the count when the day has no POS figures."""
    return pos_net(s, m) if has_pos_figures(s) else _f(s, f"physical_{m}")


def revenue_total(s) -> float:
    return sum(revenue(s, m) for m in SALE_METHODS)


def _sql_sum(prefix: str):
    from sqlalchemy import func
    cols = [getattr(Sale, f"{prefix}_{m}") for m in SALE_METHODS if hasattr(Sale, f"{prefix}_{m}")]
    return sum((func.coalesce(c, 0) for c in cols[1:]), func.coalesce(cols[0], 0))


def revenue_sql():
    """SQL expression of revenue_total() for aggregate queries."""
    from sqlalchemy import case
    pos, refunds = _sql_sum("foodics"), _sql_sum("cancelled")
    return case(((pos != 0) | (refunds != 0), pos - refunds), else_=_sql_sum("physical"))
