# util/portfolio/performance.py
import pandas as pd
from sqlalchemy import select
from database.portfolio.models import Account, DailySnapshot, Transaction, TransactionType
from datetime import date

def load_performance_data(session, account_ids: list[int] = None, start_date: date = None, end_date: date = None):
    """
    Fetches snapshot data alongside transaction cash flows to calculate true real returns.
    """
    # 1. Fetch Daily Snapshots
    query = select(
        DailySnapshot, 
        Account.owner, 
        Account.institute, 
        Account.account_type
    ).join(Account, DailySnapshot.account_id == Account.id)

    if account_ids:
        query = query.filter(DailySnapshot.account_id.in_(account_ids))
    if start_date:
        query = query.filter(DailySnapshot.snapshot_date >= start_date)
    if end_date:
        query = query.filter(DailySnapshot.snapshot_date <= end_date)
        
    query = query.order_by(DailySnapshot.snapshot_date.asc())
    results = session.execute(query).all()
    
    if not results:
        return pd.DataFrame(), pd.DataFrame()
        
    records = []
    for snapshot, owner, institute, acct_type in results:
        acct_type_str = acct_type.value if hasattr(acct_type, 'value') else str(acct_type)
        records.append({
            "Date": snapshot.snapshot_date,
            "Account ID": snapshot.account_id,
            "Account Label": f"{owner} | {institute} ({acct_type_str})",
            "Total Value": float(snapshot.total_value),
            "Cash Balance": float(snapshot.cash_balance),
        })
        
    df_snapshots = pd.DataFrame(records)
    df_snapshots["Date"] = pd.to_datetime(df_snapshots["Date"])

    # 2. Fetch Deposits & Withdrawals for Cash Flow Adjustment
    tx_query = select(Transaction).filter(
        Transaction.transaction_type.in_([TransactionType.DEPOSIT, TransactionType.WITHDRAW])
    )
    if account_ids:
        tx_query = tx_query.filter(Transaction.account_id.in_(account_ids))
    if start_date:
        tx_query = tx_query.filter(Transaction.transaction_date >= start_date)
    if end_date:
        tx_query = tx_query.filter(Transaction.transaction_date <= end_date)

    tx_results = session.scalars(tx_query).all()
    
    tx_records = []
    for tx in tx_results:
        # Deposits = positive cash flow into portfolio, Withdrawals = negative
        amount = float(tx.quantity * tx.price_per_share)
        net_flow = amount if tx.transaction_type == TransactionType.DEPOSIT else -amount
        tx_records.append({
            "Date": pd.to_datetime(tx.transaction_date),
            "Account ID": tx.account_id,
            "Net Cash Flow": net_flow
        })

    df_tx = pd.DataFrame(tx_records) if tx_records else pd.DataFrame(columns=["Date", "Account ID", "Net Cash Flow"])
    
    return df_snapshots, df_tx