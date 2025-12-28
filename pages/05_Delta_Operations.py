"""Delta Lake Operations Page - Delta table monitoring and optimization tracking."""

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta

from config.settings import settings
from services.delta_service import (
    get_delta_operations_summary,
    get_table_read_write_stats,
    get_read_write_throughput,
    get_most_active_tables,
    get_read_heavy_tables,
    get_write_heavy_tables
)
from services.cost_service import get_default_date_range
from utils.formatters import format_number, format_bytes
from utils.cache_manager import clear_all_caches

st.set_page_config(page_title="Delta Operations - Databricks Observability", page_icon="📊", layout="wide")

def main():
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("📊 Delta Lake Operations")
        st.markdown("Delta table monitoring and performance tracking")
    with col2:
        if st.button("🔄 Refresh Data", use_container_width=True):
            clear_all_caches()
            st.rerun()

    st.markdown("---")

    with st.sidebar:
        st.header("📅 Filters")
        date_range_option = st.selectbox("Time Range", ["Last 7 days", "Last 30 days", "Last 90 days", "Custom"])
        if date_range_option == "Custom":
            col1, col2 = st.columns(2)
            with col1:
                start_date = st.date_input("Start Date", value=datetime.now().date() - timedelta(days=30))
            with col2:
                end_date = st.date_input("End Date", value=datetime.now().date())
            start_date_str, end_date_str = start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")
        else:
            days = {"Last 7 days": 7, "Last 30 days": 30, "Last 90 days": 90}.get(date_range_option, 30)
            start_date_str, end_date_str = get_default_date_range(days)

    st.markdown(f"**Analysis Period:** {start_date_str} to {end_date_str}")

    # Overview
    st.header("📊 Delta Operations Overview")
    with st.spinner("Loading Delta operations summary..."):
        summary = get_delta_operations_summary(start_date_str, end_date_str)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Active Tables", format_number(summary["active_tables"], decimals=0))
    col2.metric("Read Operations", format_number(summary["read_operations"], decimals=0))
    col3.metric("Write Operations", format_number(summary["write_operations"], decimals=0))
    col4.metric("Total Data Read", format_bytes(summary["total_bytes_read"]))

    # Throughput Trends
    st.header("📈 Read/Write Throughput")
    with st.spinner("Loading throughput data..."):
        throughput = get_read_write_throughput(start_date_str, end_date_str)

    if not throughput.empty:
        throughput["operation_date"] = pd.to_datetime(throughput["operation_date"])
        throughput["read_gb"] = throughput["total_bytes_read"] / (1024**3)
        throughput["write_gb"] = throughput["total_bytes_written"] / (1024**3)

        fig = px.line(throughput, x="operation_date", y=["read_gb", "write_gb"], title="Daily Read/Write Throughput (GB)", labels={"value": "Throughput (GB)", "variable": "Operation"})
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)

    # Most Active Tables
    st.header("🔥 Most Active Tables")
    with st.spinner("Loading table activity..."):
        active_tables = get_most_active_tables(start_date_str, end_date_str, limit=20)

    if not active_tables.empty:
        st.dataframe(active_tables[["table_name", "total_operations", "active_days", "total_bytes"]], use_container_width=True, hide_index=True)

    # Read vs Write Heavy
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("📖 Read-Heavy Tables")
        read_heavy = get_read_heavy_tables(start_date_str, end_date_str, limit=10)
        if not read_heavy.empty:
            st.dataframe(read_heavy[["table_name", "read_count", "total_bytes_read"]], use_container_width=True, hide_index=True)

    with col2:
        st.subheader("✍️ Write-Heavy Tables")
        write_heavy = get_write_heavy_tables(start_date_str, end_date_str, limit=10)
        if not write_heavy.empty:
            st.dataframe(write_heavy[["table_name", "write_count", "total_bytes_written"]], use_container_width=True, hide_index=True)

    st.markdown("---")
    st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()
