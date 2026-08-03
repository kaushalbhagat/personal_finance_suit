from datetime import date, datetime
from typing import Optional
from sqlmodel import Session, select
from util.portfolio.cash import deposit_rsu_cash, deposti_401k_cash
from database.paycheck.models import Paycheck, PaycheckLineItem

def get_paycheck_by_document_id(session: Session, document_id: str) -> Optional[Paycheck]:
    """Retrieves an existing paycheck by document_id if it exists."""
    # print(f'>>>>>> Checking paycheck with id : {document_id}')
    statement = select(Paycheck).where(Paycheck.document_id == document_id)
    return session.scalar(statement)

def save_paycheck_to_db(parsed_data: dict, session: Session):
    """
    Takes the populated paycheck_data dictionary, flattens the nested items,
    and commits them to the database within a single transaction.
    """
    # Convert date string '07/02/2026' to a proper python datetime object
    date_obj = datetime.strptime(parsed_data["Pay Date"], "%m/%d/%Y")
    document_id = parsed_data["Document"]

    existing_paycheck = get_paycheck_by_document_id(session, document_id)
    # print(f">>>> Existing Paycheck : {existing_paycheck}")
    if existing_paycheck:
        raise ValueError(
                f"A paystub with Document ID '{document_id}' has already been imported "
            ) 
    db_paycheck = Paycheck(
        pay_date=date_obj,
        net_pay=parsed_data["Net Pay"],
        document_id= document_id
    )
    session.add(db_paycheck)
    session.flush()  # Flushes to DB to generate db_paycheck.id without committing yet
    
    line_items = []
    rsu_amount = 0
    k401_amount = 0
    
    # Process top-level "Income" group
    for name, amt in parsed_data["Income"].items():
        line_items.append(
            PaycheckLineItem(paycheck_id=db_paycheck.id, category="Income", name=name, amount=amt)
        )

    for name, amt in parsed_data["Taxes"].items():
        line_items.append(
            PaycheckLineItem(paycheck_id=db_paycheck.id, category="Taxes", name=name, amount=amt)
        )

    for name, amt in parsed_data["RSU"].items():
        line_items.append(
            PaycheckLineItem(paycheck_id=db_paycheck.id, category="RSU", name=name, amount=amt)
        )
        rsu_amount += amt

    # Process nested "Deductions" groups (Taxes, Pre-Tax Benefits, Post-Tax Deductions)
    for sub_category, items_dict in parsed_data["Deductions"].items():
        for name, amt in items_dict.items():
            line_items.append(
                PaycheckLineItem(paycheck_id=db_paycheck.id, category=sub_category, name=name, amount=amt)
            )
            if "401K" in name:
                k401_amount += amt
            
    # Add all line items and commit the transaction
    session.add_all(line_items)
    session.commit()
    if rsu_amount != 0:
        deposit_rsu_cash(rsu_amount)
    if k401_amount != 0:
        deposti_401k_cash(k401_amount)
    print(f"Successfully saved paycheck record for {parsed_data['Pay Date']} with ID: {db_paycheck.id}")
