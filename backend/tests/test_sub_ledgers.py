from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import *  # noqa: F401,F403
from app.models.accounting import AccAccount, AccJournal, AccJournalLine
from app.models.branch import Branch
from app.models.expense import Expense, ExpenseCategory
from app.models.hr import Brand
from app.models.sale import Sale
from app.routes.accounting import income_statement_data, ledger_data, trial_balance_data
from app.utils.ledger import sync_ledger
from app.utils.ledger_access import get_settings


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine)()
    s.add(Brand(id=1, name_en="Mudawwarah"))
    s.add(Branch(id=3, name="Al Jahra", name_ar="الجهراء", brand_id=1, unit_type="sales"))
    s.add(Branch(id=6, name="Administration", brand_id=1, unit_type="administration"))
    s.add(ExpenseCategory(id=1, name="Rent", name_ar="إيجار"))
    s.commit()
    get_settings(s).start_date = date(2026, 11, 1)
    s.commit()
    return s


def balances(db):
    out = {}
    for line, acc in db.query(AccJournalLine, AccAccount).join(AccAccount, AccAccount.id == AccJournalLine.account_id)\
            .join(AccJournal, AccJournal.id == AccJournalLine.journal_id).filter(AccJournal.is_active.is_(True)).all():
        out[(acc.code, acc.name)] = round(out.get((acc.code, acc.name), 0) + line.debit - line.credit, 3)
    return out


def test_sales_by_branch_and_method_and_expense_heads_by_unit(db):
    db.add(Sale(branch_id=3, date=date(2026, 11, 5), physical_cash=10, physical_knet=4, physical_talabat=6))
    db.add(Expense(branch_id=6, cost_branch_id=3, category_id=1, amount=300, date=date(2026, 11, 5), payment_method="cash",
                   description="Al Jahra rent"))
    db.add(Expense(branch_id=6, category_id=1, amount=50, date=date(2026, 11, 5), payment_method="cash", description="Office rent"))
    db.commit()
    sync_ledger(db)
    b = balances(db)
    assert b[("4100-03-01", "Sales - Al Jahra - Cash")] == -10
    assert b[("4100-03-02", "Sales - Al Jahra - KNET")] == -4
    assert b[("4100-03-05", "Sales - Al Jahra - Talabat")] == -6
    assert b[("1210-03", "KNET receivable - Al Jahra")] == 4
    assert b[("1230-03", "Talabat receivable - Al Jahra")] == 6
    assert b[("6210.1-03", "Rent - Al Jahra")] == 300
    assert b[("6210.1-06", "Rent - Administration")] == 50
    assert b[("1110-06", "Cash box - Administration")] == -350
    head = db.query(AccAccount).filter(AccAccount.code == "4100-03").one()
    assert head.is_header and head.name_ar == "المبيعات - الجهراء"

    led = ledger_data(db, head.id, None, None, None)
    assert led["closing"] == 20 and len(led["rows"]) == 3

    tb = trial_balance_data(db, 1, None, None, None, detail=False)
    assert tb["balanced"] and {r["code"] for r in tb["rows"]} >= {"4100", "6210.1", "1210", "1230"}
    jahra = income_statement_data(db, 1, None, None, 3)
    assert (jahra["total_revenue"], jahra["operating_expenses"]) == (20, 300)
    detail = income_statement_data(db, 1, None, None, None, detail=True)
    opex = [a["code"] for g in detail["expenses"] for a in g["accounts"]]
    assert opex == ["6210.1-03", "6210.1-06"]


def test_contract_instalment_accrued_on_payment_day_then_paid(db):
    from app.models.hr import Contract, ContractPayment
    db.add(Contract(id=1, brand_id=1, branch_id=6, cost_branch_id=3, name="Al Jahra shop", kind="Rent", period="monthly",
                    monthly_payment=300, payment_day=5, status="active"))
    db.add(ContractPayment(id=1, contract_id=1, due_date=date(2026, 11, 5), amount=300, status="pending"))
    db.add(ContractPayment(id=2, contract_id=1, due_date=date(2099, 1, 5), amount=300, status="pending"))
    db.commit()
    sync_ledger(db)
    b = balances(db)
    rent = [k for k in b if k[1] == "Rent - Al Jahra"]
    assert len(rent) == 1 and b[rent[0]] == 300
    assert b[("2120", "Accrued expenses")] == -300
    assert not any(k[0].startswith("1110") for k in b)

    p = db.get(ContractPayment, 1)
    p.status, p.paid_date, p.payment_method = "paid", date(2026, 11, 9), "cash"
    db.commit()
    sync_ledger(db)
    b = balances(db)
    assert b[rent[0]] == 300 and b[("2120", "Accrued expenses")] == 0
    assert b[("1110-06", "Cash box - Administration")] == -300


def test_salary_cost_at_month_end_cash_out_of_hr_office_on_paid_date(db):
    from app.models.hr import Employee, SalaryPayment
    from app.routes.cash import _box_summary
    from app.routes.hr import _sync_salary_expense
    db.add(Branch(id=14, name="HR Office - Mudawwarah", brand_id=1, unit_type="hr_office"))
    db.add(Employee(id=1, name="Javed", branch_id=3))
    sp = SalaryPayment(id=1, employee_id=1, branch_id=3, month="2026-12", net_salary=85, status="paid",
                       payment_method="cash", paid_date=date(2026, 12, 25))
    db.add(sp)
    db.commit()
    _sync_salary_expense(db, sp)
    db.commit()
    x = db.query(Expense).filter(Expense.salary_payment_id == 1).one()
    assert (x.branch_id, x.cost_branch_id, x.date, x.paid_on) == (14, 3, date(2026, 12, 31), date(2026, 12, 25))
    assert _box_summary(db, 14, date(2026, 12, 25))["cash_expenses"] == 85
    assert _box_summary(db, 14, date(2026, 12, 31))["cash_expenses"] == 0

    sync_ledger(db)
    rows = {(j.source_key, j.date): {(a.code, l.debit - l.credit) for l, a in db.query(AccJournalLine, AccAccount)
                              .join(AccAccount, AccAccount.id == AccJournalLine.account_id).filter(AccJournalLine.journal_id == j.id)}
            for j in db.query(AccJournal).filter(AccJournal.is_active.is_(True), AccJournal.source == "salary")}
    assert rows == {("salary:1", date(2026, 12, 31)): {("6110-03", 85), ("2130", -85)},
                    ("salary_pay:1", date(2026, 12, 25)): {("2130", 85), ("1110-14", -85)}}


def test_revenue_is_pos_sales_count_difference_is_short_over_and_uncounted_day_waits(db):
    from app.routes.accounting import reconciliation_data
    # Counted day: POS 12 cash + 5 Talabat less 1 cash refund; drawer counted 10.5 cash and 5 Talabat -> 0.5 short.
    db.add(Sale(branch_id=3, date=date(2026, 11, 5), foodics_cash=12, cancelled_cash=1, foodics_talabat=5,
                physical_cash=10.5, physical_talabat=5))
    # No daily closing yet: revenue still posted, takings wait in 1150.
    db.add(Sale(branch_id=3, date=date(2026, 11, 6), foodics_cash=8, foodics_keeta=2))
    db.commit()
    sync_ledger(db)
    b = balances(db)
    assert b[("4100-03-01", "Sales - Al Jahra - Cash")] == -19
    assert b[("4100-03-05", "Sales - Al Jahra - Talabat")] == -5
    assert b[("4100-03-06", "Sales - Al Jahra - Keeta")] == -2
    assert b[("1110-03", "Cash box - Al Jahra")] == 10.5
    assert b[("6295-03", "Cash short and over - Al Jahra")] == 0.5
    assert b[("1150-03", "POS sales awaiting daily closing - Al Jahra")] == 10
    rec = reconciliation_data(db, 1, date(2026, 11, 1), date(2026, 11, 30))
    rows = {r["area"]: r for r in rec["rows"]}
    assert (rows["sales"]["system"], rows["sales"]["ledger"]) == (26, 26)
    assert (rows["short_over"]["system"], rows["short_over"]["ledger"]) == (-0.5, -0.5)
    assert [(p["date"], p["amount"]) for p in rec["pending_closing"]] == [("2026-11-06", 10)]


def test_delivery_charges_are_delivery_income_of_the_branch(db):
    db.add(Sale(branch_id=3, date=date(2026, 11, 6), foodics_website=3.3, foodics_cash=2.0,
                delivery_charges='{"website": 0.5}'))
    db.commit()
    sync_ledger(db)
    b = balances(db)
    assert b[("4100-03-09", "Sales - Al Jahra - Website")] == -2.8
    assert b[("4100-03-01", "Sales - Al Jahra - Cash")] == -2.0
    assert b[("4300-03", "Delivery income - Al Jahra")] == -0.5
    assert b[("1150-03", "POS sales awaiting daily closing - Al Jahra")] == 5.3
    jahra = income_statement_data(db, 1, None, None, 3)
    assert jahra["total_revenue"] == 5.3


def test_salary_by_bank_transfer_leaves_bank_on_paid_date(db):
    from app.models.hr import Employee, SalaryPayment
    from app.routes.hr import _sync_salary_expense

    db.add(Branch(id=14, name="HR Office - Mudawwarah", brand_id=1, unit_type="hr_office"))
    db.add(Employee(id=1, name="Javed", branch_id=3))
    sp = SalaryPayment(id=1, employee_id=1, branch_id=3, month="2026-12", net_salary=85, status="paid",
                       payment_method="bank_transfer", paid_date=date(2027, 1, 5))
    db.add(sp)
    db.commit()
    _sync_salary_expense(db, sp)
    db.commit()
    sync_ledger(db)

    rows = {
        (j.source_key, j.date): {
            (a.code, l.debit - l.credit)
            for l, a in db.query(AccJournalLine, AccAccount)
            .join(AccAccount, AccAccount.id == AccJournalLine.account_id)
            .filter(AccJournalLine.journal_id == j.id)
        }
        for j in db.query(AccJournal).filter(AccJournal.is_active.is_(True), AccJournal.source == "salary")
    }
    assert rows[("salary:1", date(2026, 12, 31))] == {("6110-03", 85), ("2130", -85)}
    pay = rows[("salary_pay:1", date(2027, 1, 5))]
    assert ("2130", 85) in pay and len(pay) == 2
    assert not any(code.startswith("1110") for code, _ in pay)
