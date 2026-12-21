from sqlalchemy import Column, Integer, String, ForeignKey, Boolean, DateTime, Text
from datetime import datetime, timezone
from app.database import Base
import json


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    email = Column(String, nullable=True)  # signs the user in to the POS
    whatsapp_phone = Column(String, nullable=True)  # may ask the AI assistant on WhatsApp
    role = Column(String, default="staff")  # owner, admin, staff
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    allowed_tabs = Column(Text, nullable=True)  # JSON array of allowed tab keys, null = all
    allowed_brands = Column(Text, nullable=True)  # JSON array of brand ids, null = all/derive from branch
    read_only = Column(Boolean, default=False, nullable=False, server_default="0")
    current_month_only = Column(Boolean, default=False, nullable=False, server_default="0")
    hr_approver = Column(Boolean, default=False, nullable=False, server_default="0")  # approves HR transactions
    expense_category_view = Column(Boolean, default=False, nullable=False, server_default="0")  # Expenses only listed per chosen category
    editable_tabs = Column(Text, nullable=True)  # JSON array of tab keys a read_only user may still edit

    def get_editable_tabs(self) -> list[str]:
        return json.loads(self.editable_tabs) if self.editable_tabs else []

    def set_editable_tabs(self, tabs: list[str] | None):
        self.editable_tabs = json.dumps(tabs) if tabs else None

    def get_allowed_tabs(self) -> list[str] | None:
        if self.allowed_tabs is None:
            return None
        return json.loads(self.allowed_tabs)

    def set_allowed_tabs(self, tabs: list[str] | None):
        self.allowed_tabs = json.dumps(tabs) if tabs is not None else None

    def get_allowed_brands(self) -> list[int] | None:
        if self.allowed_brands is None:
            return None
        return json.loads(self.allowed_brands)

    def set_allowed_brands(self, brands: list[int] | None):
        self.allowed_brands = json.dumps(brands) if brands is not None else None
