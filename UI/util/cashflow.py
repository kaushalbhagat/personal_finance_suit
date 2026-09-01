from collections import defaultdict

import httpx
from datetime import date
from sqlmodel import Session
from database.setup import get_paycheck_db
from util.paycheck.aggregate import create_consolidated_paycheck
from util.budget.services import fetch_totals_breakdown

def gather_consolidated_data(
    db_session: Session, 
    # fastapi_client: httpx.Client, 
    # fastapi_base_url: str, 
    start_date: date, 
    end_date: date
) -> dict:

    cashflow = {
        "Income": {
            "Salary/Bonus/RSU": 0.0,
            "Business": 0.0
        },
        "401K": 0.0,
        "Taxes": 0.0,
        "Deductions": 0.0,
        "Savings": {
            "RSU": 0.0,
            "Kids": 0.0,
            "Other": 0.0
        },
        "Expenses": {
            "Personal": 0.0,
            "Business": 0.0
        },
        "Condo": {
            "Rent": 0.0,
            "Expense": 0.0
        }
    }

    paycheck = create_consolidated_paycheck(db_session, start_date, end_date)
    grouped_items = defaultdict(list)
    gross_pay = 0
    savings_rsu = 0
    deductions_401k = 0
    total_deductions = 0
    total_tax = 0

    for item in paycheck.items:
        grouped_items[item.category].append(item)
        if item.category.lower() == 'income':
            gross_pay += item.amount
        elif item.category.lower() == 'rsu':
            savings_rsu += item.amount   
        elif item.category.lower() == 'taxes':
            total_tax += item.amount    
        elif "401K".lower() in item.name.lower():
             deductions_401k += item.amount      
        else:
            total_deductions += item.amount

    cashflow["Income"]["Salary/Bonus/RSU"] = gross_pay
    cashflow["401K"] = deductions_401k
    cashflow["Savings"]["RSU"] = savings_rsu
    cashflow["Deductions"] = total_deductions
    cashflow["Taxes"] = total_tax

    # Calculate Condo Income/expense, category_id=16 (Income), subcategory_id=86 (Condo rent)
    df_category, condo_income = fetch_totals_breakdown(
        level="subcategory", start_date=start_date, end_date=end_date, category_id=16, subcategory_id=86, exclude_from_reporting=True
    )
    cashflow["Condo"]["Rent"] = condo_income*-1
    df_category, condo_expense = fetch_totals_breakdown(
        level="category", start_date=start_date, end_date=end_date, category_id=5
    )
    cashflow["Condo"]["Expense"] = condo_expense

    # Calculate business Income, category_id=16 (Income)
    df_category, total_business_income = fetch_totals_breakdown(
        level="subcategory", start_date=start_date, end_date=end_date, category_id=16, report_type="business", exclude_from_reporting=True
    )
    cashflow["Income"]["Business"] = total_business_income*-1

    # Calculate personal and business savings category_id=15 (Savings)
    df_category, personal_savings = fetch_totals_breakdown(
        level="subcategory", start_date=start_date, end_date=end_date, category_id=15, report_type="personal"
    )
    df_category, business_savings = fetch_totals_breakdown(
        level="subcategory", start_date=start_date, end_date=end_date, category_id=15, report_type="business"
    )    
    cashflow["Savings"]["Other"] = personal_savings + business_savings
    df_category, kids_savings = fetch_totals_breakdown(
        level="subcategory", start_date=start_date, end_date=end_date, category_id=31, subcategory_id=134, report_type="business"
    )    
    cashflow["Savings"]["Kids"] = kids_savings

    # Calculate business and personal expense
    df_category, total_business_expense = fetch_totals_breakdown(
        level="category", start_date=start_date, end_date=end_date, report_type="business"
    )
    cashflow["Expenses"]["Business"] = total_business_expense - business_savings
    df_category, total_personal_expense = fetch_totals_breakdown(
        level="category", start_date=start_date, end_date=end_date, report_type="personal"
    )
    cashflow["Expenses"]["Personal"] = total_personal_expense - personal_savings - condo_expense   

    return cashflow

if __name__ == "__main__":
    with get_paycheck_db() as session:
        today = date.today()
        start_date = date(today.year, 1, 1)
        end_date = today

        cashflow = gather_consolidated_data(session, start_date, end_date)
    
        print(f'Total Personal Expense: {cashflow["Expenses"]["Personal"]}')
        print(f'Total Business Expense: {cashflow["Expenses"]["Business"]}')

        print(cashflow)


    # df_category, total_personal_expense = fetch_totals_breakdown(
    #     level="category", start_date=start_date, end_date=end_date, report_type="personal"
    # )   
    # print(f'Total Personal Expense: {total_personal_expense}')

    # df_category, total_business_expense = fetch_totals_breakdown(
    #     level="category", start_date=start_date, end_date=end_date, report_type="business"
    # )   
    # print(f'Total Business Expense: {total_business_expense}')
    # df_category, personal_savings = fetch_totals_breakdown(
    #     level="subcategory", start_date=start_date, end_date=end_date, category_id=15, report_type="personal"
    # )
    # print(f'Total Personal Savings: {personal_savings}')
    # df_category, business_savings = fetch_totals_breakdown(
    #     level="subcategory", start_date=start_date, end_date=end_date, category_id=15, report_type="business"
    # )  
    # print(f'Total Business Savings: {business_savings}')
    # df_category, condo_expense = fetch_totals_breakdown(
    #     level="category", start_date=start_date, end_date=end_date, category_id=5
    # )
    # print(f'Condo Expense : {condo_expense}')

    # print(f'Personal Expense : {total_personal_expense - personal_savings - condo_expense}')
    # print(f'Business Expense : {total_business_expense - business_savings}')

    # df_category, total_expense = fetch_totals_breakdown(
    #     level="category", start_date=start_date, end_date=end_date
    # ) 
    # print(f'Total Expense : {total_expense}')
       
