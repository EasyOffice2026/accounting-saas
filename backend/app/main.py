from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from app.database import Base, engine, UPLOAD_DIR, SessionLocal
from app.models import *  # noqa: F401,F403 — register all models
from app.utils.auth import hash_password
from app.utils.ledger_autosync import start_ledger_autosync
from app.utils.pos_sync import start_pos_autosync
from app.routes import auth, branches, sales, purchases, expenses, hr, dashboard
from app.routes import cash, items, export, email, payment, transfers, whatsapp, users
from app.routes import foodics, pos, renewals, procurement, channels, proceeds, accounting, assistant, inventory
from app.utils.auth import PurchaseScopeMiddleware
import app.utils.month_scope  # noqa: F401 — registers the current-month query filter

app = FastAPI(title="Mudawwarah Restaurant Management System")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(PurchaseScopeMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Mount uploads
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# Include routes
app.include_router(auth.router)
app.include_router(branches.router)
app.include_router(sales.router)
app.include_router(purchases.router)
app.include_router(purchases.master_router)
app.include_router(expenses.router)
app.include_router(hr.router)
app.include_router(dashboard.router)
app.include_router(cash.router)
app.include_router(items.router)
app.include_router(export.router)
app.include_router(email.router)
app.include_router(payment.router)
app.include_router(transfers.router)
app.include_router(whatsapp.router)
app.include_router(users.router)
app.include_router(foodics.router)
app.include_router(pos.router)
app.include_router(renewals.router)
app.include_router(procurement.router)
app.include_router(channels.router)
app.include_router(proceeds.router)
app.include_router(accounting.router)
app.include_router(assistant.router)
app.include_router(inventory.router)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


# Serve frontend static files
FRONTEND_DIST = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static_frontend")
if not os.path.isdir(FRONTEND_DIST):
    FRONTEND_DIST = os.path.join(os.path.dirname(os.path.dirname(__file__)), "..", "frontend", "dist")
FRONTEND_DIST = os.path.abspath(FRONTEND_DIST)

if os.path.isdir(FRONTEND_DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")), name="frontend-assets")

    NO_CACHE = {"Cache-Control": "no-cache, no-store, must-revalidate"}

    @app.get("/{full_path:path}")
    async def serve_spa(request: Request, full_path: str):
        file_path = os.path.join(FRONTEND_DIST, full_path)
        # Hashed asset files are safe to cache; index.html must never be cached
        # so clients always fetch the current asset hashes after a deploy.
        if os.path.isfile(file_path) and not file_path.endswith("index.html"):
            return FileResponse(file_path)
        return FileResponse(os.path.join(FRONTEND_DIST, "index.html"), headers=NO_CACHE)


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    _migrate_columns()
    start_ledger_autosync()
    start_pos_autosync()
    _seed_data()
    _sync_contract_expenses()
    _seed_renewals()
    _seed_procurement()


def _seed_procurement():
    from app.routes.procurement import seed_procurement
    db = SessionLocal()
    try:
        seed_procurement(db)
    finally:
        db.close()


def _seed_renewals():
    from app.routes.renewals import seed_renewals
    db = SessionLocal()
    try:
        seed_renewals(db)
    finally:
        db.close()


def _sync_contract_expenses():
    """Backfill: every paid contract payment is mirrored as an Expense."""
    from app.models.hr import Contract, ContractPayment
    from app.routes.hr import _sync_payment_expense
    db = SessionLocal()
    try:
        contracts = {c.id: c for c in db.query(Contract).all()}
        for p in db.query(ContractPayment).filter(ContractPayment.status == "paid").all():
            c = contracts.get(p.contract_id)
            if c:
                _sync_payment_expense(db, p, c)
        db.commit()
    finally:
        db.close()


def _migrate_columns():
    """Add missing columns to existing tables (lightweight migration)."""
    from sqlalchemy import text, inspect
    with engine.connect() as conn:
        insp = inspect(engine)
        # Add api_url to whatsapp_settings if missing
        if "whatsapp_settings" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("whatsapp_settings")]
            if "api_url" not in cols:
                conn.execute(text("ALTER TABLE whatsapp_settings ADD COLUMN api_url TEXT"))
                conn.commit()
            for gcol in ["sales_group", "purchases_group", "expenses_group", "hr_group", "transfers_group"]:
                if gcol not in cols:
                    conn.execute(text(f"ALTER TABLE whatsapp_settings ADD COLUMN {gcol} TEXT"))
                    conn.commit()

        if "acc_journal_lines" in insp.get_table_names():
            if "party" not in [c["name"] for c in insp.get_columns("acc_journal_lines")]:
                conn.execute(text("ALTER TABLE acc_journal_lines ADD COLUMN party TEXT"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_acc_journal_lines_party ON acc_journal_lines (party)"))
                conn.commit()

        if "brands" in insp.get_table_names():
            if "logo_path" not in [c["name"] for c in insp.get_columns("brands")]:
                conn.execute(text("ALTER TABLE brands ADD COLUMN logo_path TEXT"))
                conn.commit()

        # Purchase orders: add missing columns
        if "purchase_orders" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("purchase_orders")]
            if "delivery_location" not in cols:
                conn.execute(text("ALTER TABLE purchase_orders ADD COLUMN delivery_location TEXT"))
            if "category_id" not in cols:
                conn.execute(text("ALTER TABLE purchase_orders ADD COLUMN category_id INTEGER"))
            conn.commit()

        # Supplier items: add missing columns
        if "supplier_items" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("supplier_items")]
            if "category_id" not in cols:
                conn.execute(text("ALTER TABLE supplier_items ADD COLUMN category_id INTEGER"))
            if "item_name_ar" not in cols:
                conn.execute(text("ALTER TABLE supplier_items ADD COLUMN item_name_ar TEXT"))
            if "packaging" not in cols:
                conn.execute(text("ALTER TABLE supplier_items ADD COLUMN packaging TEXT"))
            conn.commit()

        # Expenses: add missing columns
        if "expenses" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("expenses")]
            if "supplier_id" not in cols:
                conn.execute(text("ALTER TABLE expenses ADD COLUMN supplier_id INTEGER"))
            if "category_id" not in cols:
                conn.execute(text("ALTER TABLE expenses ADD COLUMN category_id INTEGER"))
            if "paid_on" not in cols:
                conn.execute(text("ALTER TABLE expenses ADD COLUMN paid_on DATE"))
                conn.execute(text("UPDATE expenses SET paid_on = (SELECT paid_date FROM salary_payments sp "
                                  "WHERE sp.id = expenses.salary_payment_id) WHERE salary_payment_id IS NOT NULL"))
            conn.commit()

        # Employees: add new fields
        if "employees" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("employees")]
            for col in ["staff_no", "iban", "bank_name", "salary_transfer_method", "employer"]:
                if col not in cols:
                    default = " DEFAULT 'cash'" if col == "salary_transfer_method" else " DEFAULT 'mudawwarah'" if col == "employer" else ""
                    conn.execute(text(f"ALTER TABLE employees ADD COLUMN {col} TEXT{default}"))
            if "termination_date" not in cols:
                conn.execute(text("ALTER TABLE employees ADD COLUMN termination_date DATE"))
            for sal_col in ["work_permit_salary", "actual_salary"]:
                if sal_col not in cols:
                    conn.execute(text(f"ALTER TABLE employees ADD COLUMN {sal_col} FLOAT DEFAULT 0"))
            for date_col in ["last_working_date", "residency_expiry", "health_card_expiry"]:
                if date_col not in cols:
                    conn.execute(text(f"ALTER TABLE employees ADD COLUMN {date_col} DATE"))
            conn.commit()

        # Salary payments: add new fields
        if "salary_payments" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("salary_payments")]
            if "needs_approval" not in cols:
                conn.execute(text("ALTER TABLE salary_payments ADD COLUMN needs_approval BOOLEAN NOT NULL DEFAULT 0"))
                conn.commit()
            float_cols = [
                "housing_allowance", "transport_allowance", "food_allowance",
                "other_allowance", "allowances", "absence_deduction",
                "late_deduction", "other_deduction", "deductions", "advance",
                "overtime", "bonus", "incentive", "leave_salary",
                "ticket_payment", "loan_deduction", "penalty",
            ]
            for col in float_cols:
                if col not in cols:
                    conn.execute(text(f"ALTER TABLE salary_payments ADD COLUMN {col} REAL DEFAULT 0"))
            for col in ["period_start", "period_end"]:
                if col not in cols:
                    conn.execute(text(f"ALTER TABLE salary_payments ADD COLUMN {col} DATE"))
            if "last_workplace" not in cols:
                conn.execute(text("ALTER TABLE salary_payments ADD COLUMN last_workplace TEXT"))
            for int_col in ["total_days", "days_worked"]:
                if int_col not in cols:
                    conn.execute(text(f"ALTER TABLE salary_payments ADD COLUMN {int_col} INTEGER DEFAULT 30"))
            conn.commit()

        # Advance loans: add deduction_month
        if "advance_loans" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("advance_loans")]
            if "deduction_month" not in cols:
                conn.execute(text("ALTER TABLE advance_loans ADD COLUMN deduction_month TEXT"))
                conn.commit()

        # Staff benefits/deductions: add frequency + end_month for recurring incentives
        if "staff_benefits_deductions" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("staff_benefits_deductions")]
            if "frequency" not in cols:
                conn.execute(text("ALTER TABLE staff_benefits_deductions ADD COLUMN frequency TEXT DEFAULT 'one_time'"))
                conn.commit()
            if "end_month" not in cols:
                conn.execute(text("ALTER TABLE staff_benefits_deductions ADD COLUMN end_month TEXT"))
                conn.commit()

        # Transfer orders - add source_branch_id for branch-to-branch transfers
        if "transfer_orders" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("transfer_orders")]
            if "source_branch_id" not in cols:
                conn.execute(text("ALTER TABLE transfer_orders ADD COLUMN source_branch_id INTEGER"))
                conn.commit()

        # Resignation table - add dues_cleared_consent columns
        if "resignations" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("resignations")]
            if "dues_cleared_consent" not in cols:
                conn.execute(text("ALTER TABLE resignations ADD COLUMN dues_cleared_consent BOOLEAN DEFAULT FALSE"))
            if "consent_date" not in cols:
                conn.execute(text("ALTER TABLE resignations ADD COLUMN consent_date DATE"))
            if "other_earnings" not in cols:
                conn.execute(text("ALTER TABLE resignations ADD COLUMN other_earnings FLOAT DEFAULT 0"))
            if "other_deductions" not in cols:
                conn.execute(text("ALTER TABLE resignations ADD COLUMN other_deductions FLOAT DEFAULT 0"))
            conn.commit()

        # Brands table
        if "brands" not in insp.get_table_names():
            conn.execute(text("""
                CREATE TABLE brands (
                    id SERIAL PRIMARY KEY,
                    name_en TEXT NOT NULL,
                    name_ar TEXT,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT NOW()
                )
            """))
            conn.commit()

        # Seed default brand and assign to existing branches/contracts
        from app.models.hr import Brand
        brand_count = conn.execute(text("SELECT COUNT(*) FROM brands")).scalar()
        if brand_count == 0:
            conn.execute(text("INSERT INTO brands (name_en, name_ar, status) VALUES ('Mudawwarah', 'مدوّرة', 'active')"))
            conn.commit()

        # Add brand_id to branches
        if "branches" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("branches")]
            if "brand_id" not in cols:
                conn.execute(text("ALTER TABLE branches ADD COLUMN brand_id INTEGER REFERENCES brands(id)"))
                # Assign all existing branches to brand 1 (Mudawwarah)
                conn.execute(text("UPDATE branches SET brand_id = 1 WHERE brand_id IS NULL"))
                conn.commit()
            if "whatsapp_number" not in cols:
                conn.execute(text("ALTER TABLE branches ADD COLUMN whatsapp_number TEXT"))
                conn.commit()
            if "whatsapp_group" not in cols:
                conn.execute(text("ALTER TABLE branches ADD COLUMN whatsapp_group TEXT"))
                conn.commit()
            if "sales_unlock_until" not in cols:
                conn.execute(text("ALTER TABLE branches ADD COLUMN sales_unlock_until DATETIME"))
                conn.commit()

        # Contracts table
        if "contracts" not in insp.get_table_names():
            conn.execute(text("""
                CREATE TABLE contracts (
                    id SERIAL PRIMARY KEY,
                    brand_id INTEGER REFERENCES brands(id),
                    branch_id INTEGER REFERENCES branches(id),
                    name TEXT NOT NULL,
                    kind TEXT,
                    place TEXT,
                    value FLOAT DEFAULT 0,
                    start_date DATE,
                    end_date DATE,
                    monthly_payment FLOAT DEFAULT 0,
                    payment_day INTEGER DEFAULT 1,
                    notes TEXT,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT NOW()
                )
            """))
            conn.commit()
        else:
            cols = [c["name"] for c in insp.get_columns("contracts")]
            if "brand_id" not in cols:
                conn.execute(text("ALTER TABLE contracts ADD COLUMN brand_id INTEGER REFERENCES brands(id)"))
                conn.execute(text("UPDATE contracts SET brand_id = 1 WHERE brand_id IS NULL"))
                conn.commit()
            if "period" not in cols:
                conn.execute(text("ALTER TABLE contracts ADD COLUMN period TEXT"))
                conn.commit()
            if "branch_id" not in cols:
                conn.execute(text("ALTER TABLE contracts ADD COLUMN branch_id INTEGER REFERENCES branches(id)"))
                # Default each contract to its brand's administrative/first branch
                conn.execute(text("""
                    UPDATE contracts SET branch_id = (
                        SELECT b.id FROM branches b WHERE b.brand_id = contracts.brand_id
                        ORDER BY CASE WHEN b.name = 'Administration' THEN 0 ELSE 1 END, b.id LIMIT 1
                    ) WHERE branch_id IS NULL AND brand_id IS NOT NULL
                """))
                conn.commit()
            if "cost_branch_id" not in cols:
                conn.execute(text("ALTER TABLE contracts ADD COLUMN cost_branch_id INTEGER REFERENCES branches(id)"))
                conn.commit()

        if "expenses" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("expenses")]
            if "contract_payment_id" not in cols:
                conn.execute(text("ALTER TABLE expenses ADD COLUMN contract_payment_id INTEGER REFERENCES contract_payments(id)"))
                conn.commit()
            if "renewal_request_id" not in cols:
                conn.execute(text("ALTER TABLE expenses ADD COLUMN renewal_request_id INTEGER REFERENCES renewal_requests(id)"))
                conn.commit()
            if "salary_payment_id" not in cols:
                conn.execute(text("ALTER TABLE expenses ADD COLUMN salary_payment_id INTEGER REFERENCES salary_payments(id)"))
                conn.commit()
            if "cost_branch_id" not in cols:
                conn.execute(text("ALTER TABLE expenses ADD COLUMN cost_branch_id INTEGER REFERENCES branches(id)"))
                conn.commit()

        # Payment channels (banks/cards): channel_id on every payment record
        for tbl in ["expenses", "salary_payments", "contract_payments", "renewal_requests", "proc_payments", "cash_transactions"]:
            if tbl in insp.get_table_names():
                cols = [c["name"] for c in insp.get_columns(tbl)]
                if "channel_id" not in cols:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN channel_id INTEGER REFERENCES payment_channels(id)"))
                    conn.commit()

        # Purchase Office invoices: allow order-less opening-balance rows (order_id nullable + kind)
        if "proc_invoices" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("proc_invoices")]
            if "kind" not in cols:
                conn.execute(text("ALTER TABLE proc_invoices ADD COLUMN kind TEXT DEFAULT 'invoice'"))
                conn.commit()
            info = conn.execute(text("PRAGMA table_info(proc_invoices)")).fetchall()
            if any(r[1] == "order_id" and r[3] == 1 for r in info):
                conn.execute(text("""CREATE TABLE proc_invoices_new (
                    id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES proc_orders(id), kind TEXT DEFAULT 'invoice',
                    brand_id INTEGER NOT NULL REFERENCES brands(id), supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
                    invoice_number TEXT, date DATE NOT NULL, due_date DATE, total_amount FLOAT NOT NULL DEFAULT 0,
                    paid_amount FLOAT, status TEXT, notes TEXT, attachment_path TEXT, created_at DATETIME)"""))
                conn.execute(text("""INSERT INTO proc_invoices_new (id, order_id, kind, brand_id, supplier_id, invoice_number,
                    date, due_date, total_amount, paid_amount, status, notes, attachment_path, created_at)
                    SELECT id, order_id, COALESCE(kind, 'invoice'), brand_id, supplier_id, invoice_number, date, due_date,
                    total_amount, paid_amount, status, notes, attachment_path, created_at FROM proc_invoices"""))
                conn.execute(text("DROP TABLE proc_invoices"))
                conn.execute(text("ALTER TABLE proc_invoices_new RENAME TO proc_invoices"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_proc_invoices_order_id ON proc_invoices(order_id)"))
                conn.commit()

        # Transfer order lines: add item_name_ar
        if "transfer_order_lines" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("transfer_order_lines")]
            if "item_name_ar" not in cols:
                conn.execute(text("ALTER TABLE transfer_order_lines ADD COLUMN item_name_ar TEXT"))
                conn.commit()

        # Transfer items: add category and unit_price
        if "transfer_items" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("transfer_items")]
            if "category" not in cols:
                conn.execute(text("ALTER TABLE transfer_items ADD COLUMN category TEXT DEFAULT 'food'"))
                conn.commit()
            if "unit_price" not in cols:
                conn.execute(text("ALTER TABLE transfer_items ADD COLUMN unit_price FLOAT DEFAULT 0"))
                conn.commit()
            if "opening_stock" not in cols:
                conn.execute(text("ALTER TABLE transfer_items ADD COLUMN opening_stock FLOAT DEFAULT 0"))
                conn.commit()
            if "sort_order" not in cols:
                conn.execute(text("ALTER TABLE transfer_items ADD COLUMN sort_order INTEGER"))
                conn.commit()

        # Transfer order lines: add unit_price
        if "transfer_order_lines" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("transfer_order_lines")]
            if "unit_price" not in cols:
                conn.execute(text("ALTER TABLE transfer_order_lines ADD COLUMN unit_price FLOAT DEFAULT 0"))
                conn.commit()

        # Users: add allowed_tabs
        if "users" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("users")]
            if "allowed_tabs" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN allowed_tabs TEXT"))
                conn.commit()
            if "allowed_brands" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN allowed_brands TEXT"))
                conn.commit()
            if "read_only" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN read_only BOOLEAN NOT NULL DEFAULT 0"))
                conn.commit()
            if "editable_tabs" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN editable_tabs TEXT"))
                conn.commit()
            if "current_month_only" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN current_month_only BOOLEAN NOT NULL DEFAULT 0"))
                conn.commit()
            if "hr_approver" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN hr_approver BOOLEAN NOT NULL DEFAULT 0"))
                conn.commit()
            if "expense_category_view" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN expense_category_view BOOLEAN NOT NULL DEFAULT 0"))
                conn.commit()
            if "email" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN email TEXT"))
                conn.commit()
            if "whatsapp_phone" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN whatsapp_phone TEXT"))
                conn.commit()

        if "branches" in insp.get_table_names():
            if "unit_type" not in [c["name"] for c in insp.get_columns("branches")]:
                from app.utils.units import infer_unit_type
                conn.execute(text("ALTER TABLE branches ADD COLUMN unit_type VARCHAR NOT NULL DEFAULT 'sales'"))
                for bid, bname, ck in conn.execute(text("SELECT id, name, is_central_kitchen FROM branches")).fetchall():
                    conn.execute(text("UPDATE branches SET unit_type = :t WHERE id = :i"),
                                 {"t": infer_unit_type(bname, bool(ck)), "i": bid})
                conn.commit()
        for tbl in ("supplier_items", "transfer_items"):
            if tbl in insp.get_table_names():
                cols = [c["name"] for c in insp.get_columns(tbl)]
                if "stock_item_id" not in cols:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN stock_item_id INTEGER"))
                if "stock_factor" not in cols:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN stock_factor FLOAT"))
                conn.commit()
        if "pos_stock_pushes" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("pos_stock_pushes")]
            for col in ("path", "result"):
                if col not in cols:
                    conn.execute(text(f"ALTER TABLE pos_stock_pushes ADD COLUMN {col} TEXT"))
            conn.commit()
        if "pos_settings" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("pos_settings")]
            if "webhook_secret" not in cols:
                conn.execute(text("ALTER TABLE pos_settings ADD COLUMN webhook_secret VARCHAR"))
                conn.commit()
            if "inventory_accounting" not in cols:
                conn.execute(text("ALTER TABLE pos_settings ADD COLUMN inventory_accounting BOOLEAN NOT NULL DEFAULT 0"))
                conn.commit()

        # Suppliers: add category_id
        if "suppliers" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("suppliers")]
            if "category_id" not in cols:
                conn.execute(text("ALTER TABLE suppliers ADD COLUMN category_id INTEGER REFERENCES purchase_categories(id)"))
                conn.commit()
            if "whatsapp_group" not in cols:
                conn.execute(text("ALTER TABLE suppliers ADD COLUMN whatsapp_group TEXT"))
                conn.commit()

        # Sales: add snoonu and cancelled columns
        if "sales" in insp.get_table_names():
            if "delivery_charges" not in [c["name"] for c in insp.get_columns("sales")]:
                conn.execute(text("ALTER TABLE sales ADD COLUMN delivery_charges TEXT"))
                conn.commit()
            cols = [c["name"] for c in insp.get_columns("sales")]
            if "foodics_snoonu" not in cols:
                conn.execute(text("ALTER TABLE sales ADD COLUMN foodics_snoonu FLOAT DEFAULT 0"))
                conn.commit()
            if "physical_snoonu" not in cols:
                conn.execute(text("ALTER TABLE sales ADD COLUMN physical_snoonu FLOAT DEFAULT 0"))
                conn.commit()
            for col in ("foodics_website", "physical_website"):
                if col not in cols:
                    conn.execute(text(f"ALTER TABLE sales ADD COLUMN {col} FLOAT DEFAULT 0"))
            for ch in ["cash", "knet", "link", "talabat", "keeta", "jahez", "snoonu", "website"]:
                col = f"cancelled_{ch}"
                if col not in cols:
                    conn.execute(text(f"ALTER TABLE sales ADD COLUMN {col} FLOAT DEFAULT 0"))
            conn.commit()

        # Contract payments table
        if "contract_payments" not in insp.get_table_names():
            conn.execute(text("""CREATE TABLE IF NOT EXISTS contract_payments (
                id SERIAL PRIMARY KEY,
                contract_id INTEGER NOT NULL REFERENCES contracts(id),
                due_date DATE NOT NULL,
                amount FLOAT NOT NULL,
                status TEXT DEFAULT 'pending',
                paid_date DATE,
                payment_method TEXT,
                reference TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT NOW()
            )"""))
            conn.commit()

        # Seed employers table from existing distinct employee.employer values
        if "employers" in insp.get_table_names() and "employees" in insp.get_table_names():
            existing_count = conn.execute(text("SELECT COUNT(*) FROM employers")).scalar()
            if not existing_count:
                rows = conn.execute(text(
                    "SELECT DISTINCT employer FROM employees WHERE employer IS NOT NULL AND employer != ''"
                )).fetchall()
                for r in rows:
                    nm = (r[0] or "").strip()
                    if nm:
                        conn.execute(text("INSERT INTO employers (name) VALUES (:n) ON CONFLICT (name) DO NOTHING"), {"n": nm})
                conn.commit()

        if "company_licenses" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("company_licenses")]
            if "employer" not in cols:
                conn.execute(text("ALTER TABLE company_licenses ADD COLUMN employer TEXT"))
                conn.commit()

        if "renewal_requests" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("renewal_requests")]
            for col, ddl in (("completed_by", "INTEGER"), ("completed_at", "DATETIME"),
                             ("completed_date", "DATE"), ("common_expense", "BOOLEAN DEFAULT 0"), ("payment_method", "TEXT"),
                             ("new_emp_name", "TEXT"), ("new_emp_name_ar", "TEXT"), ("new_emp_civil_id", "TEXT"),
                             ("new_emp_phone", "TEXT"), ("new_emp_join_date", "DATE")):
                if col not in cols:
                    conn.execute(text(f"ALTER TABLE renewal_requests ADD COLUMN {col} {ddl}"))
            conn.commit()
        if "renewal_request_lines" in insp.get_table_names():
            cols = [c["name"] for c in insp.get_columns("renewal_request_lines")]
            if "qty" not in cols:
                conn.execute(text("ALTER TABLE renewal_request_lines ADD COLUMN qty FLOAT DEFAULT 1"))
                conn.commit()

        # HR Approval workflow columns
        _approval_tables = ["salary_payments", "advance_loans", "staff_benefits_deductions", "leave_records"]
        for tbl in _approval_tables:
            if tbl in insp.get_table_names():
                cols = [c["name"] for c in insp.get_columns(tbl)]
                if "approval_status" not in cols:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN approval_status TEXT DEFAULT 'approved'"))
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN approved_by INTEGER"))
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN approval_date TIMESTAMP"))
                    conn.commit()


def _seed_data():
    from app.database import SessionLocal
    from app.models.branch import Branch
    from app.utils.units import infer_unit_type
    from app.models.user import User
    from app.models.expense import ExpenseCategory

    db = SessionLocal()
    try:
        if db.query(Branch).count() > 0:
            # Add Administration branch if missing
            if not db.query(Branch).filter(Branch.name == "Administration").first():
                db.add(Branch(name="Administration", name_ar="الإدارة", is_central_kitchen=False, unit_type="administration"))
                db.commit()
            return

        branch_data = [
            ("Al Aqeelah", "العقيلة", False),
            ("Al Aradiya", "العارضية", False),
            ("Al Jahra", "الجهراء", False),
            ("Al Ayoun", "العيون", False),
            ("Central Kitchen", "المطبخ المركزي", True),
            ("Administration", "الإدارة", False),
        ]
        branches = []
        for name, name_ar, is_ck in branch_data:
            b = Branch(name=name, name_ar=name_ar, is_central_kitchen=is_ck, unit_type=infer_unit_type(name, is_ck))
            db.add(b)
            branches.append(b)
        db.commit()

        # Owner account (all branches)
        owner = User(
            username="owner", password_hash=hash_password("owner123"),
            full_name="Owner", role="owner", branch_id=None,
        )
        db.add(owner)

        # Manager account (all branches)
        manager = User(
            username="manager", password_hash=hash_password("manager123"),
            full_name="Manager", role="manager", branch_id=None,
        )
        db.add(manager)

        # Branch staff accounts
        branch_usernames = {
            "Al Aqeelah": "aqeelah",
            "Al Aradiya": "aradiya",
            "Al Jahra": "jahra",
            "Al Ayoun": "ayoun",
            "Central Kitchen": "kitchen",
        }
        for b in branches:
            uname = branch_usernames.get(b.name, b.name.lower().replace(" ", "_"))
            pwd = f"{uname}123"
            staff = User(
                username=uname,
                password_hash=hash_password(pwd),
                full_name=f"{b.name} Staff", role="staff", branch_id=b.id,
            )
            db.add(staff)

        # Expense categories
        for name, name_ar in [
            ("Rent", "إيجار"), ("Utilities", "مرافق"), ("Salaries", "رواتب"),
            ("Maintenance", "صيانة"), ("Marketing", "تسويق"),
            ("Supplies", "مستلزمات"), ("Other", "أخرى"),
        ]:
            db.add(ExpenseCategory(name=name, name_ar=name_ar))

        db.commit()

        # Seed purchase categories
        _seed_purchase_categories(db)
    finally:
        db.close()

    # Also seed categories on existing DBs
    db2 = SessionLocal()
    try:
        _seed_purchase_categories(db2)
    finally:
        db2.close()


def _seed_purchase_categories(db):
    from app.models.purchase import PurchaseCategory
    if db.query(PurchaseCategory).count() > 0:
        return
    for name, name_ar in [
        ("Food Items", "مواد غذائية"),
        ("Packaging", "تغليف"),
        ("Consumables Items", "مواد استهلاكية"),
        ("Vegetables", "خضروات"),
    ]:
        db.add(PurchaseCategory(name=name, name_ar=name_ar))
    db.commit()
