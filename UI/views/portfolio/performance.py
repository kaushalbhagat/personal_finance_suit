# UI/views/portfolio/performance.py
from itertools import cycle

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
from database.setup import get_db
from database.portfolio.models import Account
from util.portfolio.performance import load_performance_data
from util.ux_components import render_global_filters


def render_performance_view():
    with get_db() as session:
        # 1. Fetch available accounts from Database
        accounts = session.query(Account).all()
        if not accounts:
            st.info("No accounts found in database.")
            return

        account_map = {}
        for acc in accounts:
            acct_type_str = acc.account_type.value if hasattr(acc.account_type, 'value') else str(acc.account_type)
            account_map[acc.id] = f"{acc.owner} | {acc.institute} ({acct_type_str})"

        # --- 2. GLOBAL FILTERS BAR ---
        start_date, end_date, _, _ = render_global_filters(
            key_prefix="portfolio_perf",
            show_date_picker=True,
            show_scope_picker=False,
            show_account_picker=False
        )
        
        # Default initialization for checkbox session states
        for acc_id in account_map.keys():
            cb_key = f"perf_acct_cb_{acc_id}"
            if cb_key not in st.session_state:
                st.session_state[cb_key] = True

        # --- 3. INLINE CONTROLS HEADER ROW ---
        hdr_title, hdr_btn1, hdr_btn2, hdr_radio = st.columns([2, 1, 1, 3])

        with hdr_title:
            st.markdown("##### 🏦 Filter Accounts List")

        select_all = hdr_btn1.button("Select All", key="perf_select_all", use_container_width=True)
        deselect_all = hdr_btn2.button("Deselect All", key="perf_deselect_all", use_container_width=True)

        if select_all:
            for acc_id in account_map.keys():
                st.session_state[f"perf_acct_cb_{acc_id}"] = True
            st.rerun()

        if deselect_all:
            for acc_id in account_map.keys():
                st.session_state[f"perf_acct_cb_{acc_id}"] = False
            st.rerun()

        with hdr_radio:
            metric_view = st.radio(
                "Metric Mode",
                ["Total Portfolio ($)", "% Growth Normalized"],
                key="perf_metric_view_radio",
                horizontal=True,
                label_visibility="collapsed"
            )

        # --- 4. EXPANDER FOR CHECKBOXES ---
        selected_ids = []
        with st.expander("Show / Hide Account Options", expanded=True):
            cols = st.columns(4)
            for (acc_id, label), target_col in zip(account_map.items(), cycle(cols)):
                is_checked = target_col.checkbox(label, key=f"perf_acct_cb_{acc_id}")
                if is_checked:
                    selected_ids.append(acc_id)

        if not selected_ids:
            st.warning("Please check at least one account above to render performance data.")
            return

        # --- 5. FETCH DATA (Snapshots & Cash Flow Transactions) ---
        df_snapshots, df_tx = load_performance_data(
            session, 
            account_ids=selected_ids, 
            start_date=start_date, 
            end_date=end_date
        )

        if df_snapshots.empty:
            st.info("No snapshot history available for the selected parameters.")
            return

        # --- 6. DATA TRANSFORMATIONS ---
        pivot_df = df_snapshots.pivot(index="Date", columns="Account Label", values="Total Value")
        
        # Forward-fill missing dates or weekend market closures
        pivot_df = pivot_df.ffill().dropna(how="all")
        
        # Calculate combined total across all checked accounts
        pivot_df["Combined Total"] = pivot_df.sum(axis=1)

        # Mode Toggle: % Return vs Total $ Valuation
        if metric_view == "% Growth Normalized":
            first_valid_row = pivot_df.iloc[0]
            # Avoid divide-by-zero on initial state
            plot_df = ((pivot_df / first_valid_row.replace(0, 1)) - 1) * 100
            y_axis_label = "Return (%)"
        else:
            plot_df = pivot_df
            y_axis_label = "Valuation ($)"

        # --- 7. PLOTLY LINE CHART ---
        fig = px.line(
            plot_df,
            x=plot_df.index,
            y=plot_df.columns,
            title="Portfolio Performance Trajectory",
            labels={"value": y_axis_label, "Date": "Date", "variable": "Account"}
        )

        # Highlight Aggregate Total line
        fig.update_traces(
            selector=dict(name="Combined Total"),
            line=dict(width=4, color="#2ecc71")
        )

        fig.update_layout(
            hovermode="x unified",
            legend=dict(
                orientation="v",
                yanchor="top",
                y=1,
                xanchor="left",
                x=1.02
            ),
            margin=dict(l=20, r=20, t=50, b=20)
        )

        st.plotly_chart(fig, use_container_width=True)

        # --- 8. SUMMARY METRICS (REAL RETURN CALCULATIONS) ---
        st.markdown("---")
        st.markdown("##### 📊 Real Portfolio Return Summary")

        start_val = pivot_df["Combined Total"].iloc[0]
        end_val = pivot_df["Combined Total"].iloc[-1]
        total_change = end_val - start_val

        # Net contributions = sum of DEPOSIT (+amt) and WITHDRAW (-amt) transactions
        net_contributions = df_tx["Net Cash Flow"].sum() if not df_tx.empty else 0.0

        # Real market gain = Total portfolio change minus cash added/removed
        real_market_gain = total_change - net_contributions

        # Real return percentage based on starting capital
        real_return_pct = (real_market_gain / start_val * 100) if start_val > 0 else 0.0

        m_col1, m_col2, m_col3, m_col4 = st.columns(4)
        m_col1.metric("Starting Value", f"${start_val:,.2f}")
        m_col2.metric(
            "Net Contributions", 
            f"${net_contributions:,.2f}", 
            help="Total DEPOSIT minus WITHDRAW transactions during this timeframe."
        )
        m_col3.metric("Ending Value", f"${end_val:,.2f}")
        m_col4.metric(
            "Real Market Gain", 
            f"${real_market_gain:,.2f}", 
            delta=f"{real_return_pct:.2f}% Real Return"
        )

render_performance_view()