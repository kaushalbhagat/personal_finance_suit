from sqlmodel import Session, select, func
from sqlalchemy.orm import selectinload
from datetime import date
from decimal import Decimal
import sys

from database.paycheck.models import Paycheck, PaycheckLineItem
from database.setup import get_paycheck_db

def to_decimal(val) -> Decimal:
    if val is None:
        return Decimal("0.00")
    return Decimal(str(val))

def get_all_paychecks(session: Session) -> list[Paycheck]:
    statement = (
        select(Paycheck)
        .order_by(Paycheck.pay_date.desc())
    )
    return session.scalars(statement).all()


def get_paycheck_details(session: Session, paycheck_id: int) -> Paycheck | None:
    statement = (
        select(Paycheck)
        .where(Paycheck.id == paycheck_id)
        .options(selectinload(Paycheck.items))  # Eager load line items
    )
    return session.exec(statement).first()

if __name__ == "__main__":
    with get_paycheck_db() as session:
        all_paychecks = get_all_paychecks(session)
        paycheck_map = []
        for p in all_paychecks:
            p = {
                "ID": p.id,
                "Date": p.pay_date.strftime("%Y-%m-%d"),
                "Net Pay": f"${float(p.net_pay):,.2f}"
            }
            paycheck_map.append(p)

        print(paycheck_map)


        # p_id = int(sys.argv[1])
        # print(f"Requesting details for paycheck id : {p_id}")
        # selected_paycheck = next(p for p in all_paychecks if p.id == p_id)
        # print(f"Details for Paystub ({selected_paycheck.pay_date.strftime('%B %d, %Y')})")

        # category_map = {}
        # for item in selected_paycheck.items:
        #     category_map.setdefault(item.category, []).append(item)

        # gross_pay = sum(to_decimal(i.amount) for i in category_map.get("Income", []))
        # total_taxes = sum(to_decimal(i.amount) for i in category_map.get("Taxes", []))
        # total_rsu = sum(to_decimal(i.amount) for i in category_map.get("RSU", []))
        # total_deductions = sum(
        #     to_decimal(i.amount) 
        #     for i in selected_paycheck.items 
        #     if i.category in ("Pre-Tax Benefits", "Post-Tax Benefits")
        # )

        # print("Gross Income", f"${gross_pay:,.2f}")
        # print("Total Taxes", f"${total_taxes:,.2f}")
        # print("Total Deductions", f"${total_deductions:,.2f}")
        # print("RSU", f"${total_rsu:,.2f}")
        # print("Net Pay", f"${selected_paycheck.net_pay:,.2f}")