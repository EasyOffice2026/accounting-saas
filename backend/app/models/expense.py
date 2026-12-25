from sqlalchemy import Column, Integer, String, Float, Date, ForeignKey, DateTime, Text, Boolean
from datetime import datetime, timezone
from sqlalchemy import func
from sqlalchemy.ext.hybrid import hybrid_property
from app.database import Base


class ExpenseCategory(Base):
    __tablename__ = "expense_categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    name_ar = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=False)
    category_id = Column(Integer, ForeignKey("expense_categories.id"), nullable=True)
    date = Column(Date, nullable=False)
    description = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    payment_method = Column(String, default="cash")
    attachment_path = Column(String, nullable=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    notes = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    contract_payment_id = Column(Integer, ForeignKey("contract_payments.id"), nullable=True)
    renewal_request_id = Column(Integer, ForeignKey("renewal_requests.id"), nullable=True)
    salary_payment_id = Column(Integer, ForeignKey("salary_payments.id"), nullable=True)
    # Administrative units only: the sales branch the cost is charged to (its cost centre in the ledger).
    cost_branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    channel_id = Column(Integer, ForeignKey("payment_channels.id"), nullable=True)
    # Payroll mirrors only: the day the money left the cash box or bank; `date` stays the salary month's last day.
    paid_on = Column(Date, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    @hybrid_property
    def cash_date(self):
        """The day the money left the cash box or bank."""
        return self.paid_on or self.date

    @cash_date.expression
    def cash_date(cls):
        return func.coalesce(cls.paid_on, cls.date)
