"""Reliability & Health Page - Job reliability and system health monitoring.

This page provides comprehensive reliability tracking including:
- Job success/failure rates
- Reliability trends
- Most unreliable jobs
- Failure pattern analysis
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from config.settings import settings
from services.reliability_service import (
    get_reliability_summary,
    get_job_reliability_stats,
    get_reliability_trends,
    get_most_unreliable_jobs,
    get_failure_breakdown,
    get_cluster_failure_correlation,
    get_hourly_failure_pattern
)
from services.cost_service import get_default_date_range
from utils.formatters import format_number, format_percentage
from utils.cache_manager import clear_all_caches

st.set_page_config(
    page_title="Reliability & Health - Databricks Observability",
    page_icon="❤️",
    layout="wide"
)

def main():
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("❤️ Reliability & Health")
        st.markdown("Job reliability and system health monitoring")
    with col2:
        if st.button("🔄 Refresh Data", use_container_width=True):
            clear_all_caches()
            st.rerun()

    st.markdown("---")

    # Sidebar
    with st.sidebar:
        st.header("📅 Filters")
        date_range_option = st.selectbox(
            "Time Range",
            ["Last 7 days", "Last 30 days", "Last 90 days", "Custom"]
        )

        if date_range_option == "Custom":
            col1, col2 = st.columns(2)
            with col1:
                start_date = st.date_input("Start Date", value=datetime.now().date() - timedelta(days=30))
            with col2:
                end_date = st.date_input("End Date", value=datetime.now().date())
            start_date_str = start_date.strftime("%Y-%m-%d")
            end_date_str = end_date.strftime("%Y-%m-%d")
        else:
            days_map = {"Last 7 days": 7, "Last 30 days": 30, "Last 90 days": 90}
            days = days_map.get(date_range_option, 30)
            start_date_str, end_date_str = get_default_date_range(days)

    st.markdown(f"**Analysis Period:** {start_date_str} to {end_date_str}")

    # Overview
    st.header("📊 Reliability Overview")
    with st.spinner("Loading reliability summary..."):
        summary = get_reliability_summary(start_date_str, end_date_str)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Runs", format_number(summary["total_runs"], decimals=0))
    with col2:
        st.metric("Success Rate", format_percentage(summary["success_rate"]))
    with col3:
        st.metric("Failed Runs", format_number(summary["failed_runs"], decimals=0))
    with col4:
        st.metric("Timeout/Canceled", format_number(summary["timeout_runs"] + summary["canceled_runs"], decimals=0))

    # Reliability Trends
    st.header("📈 Reliability Trends")
    with st.spinner("Loading trends..."):
        trends = get_reliability_trends(start_date_str, end_date_str)

    if not trends.empty:
        trends["run_date"] = pd.to_datetime(trends["run_date"])

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=trends["run_date"], y=trends["success_rate"], name="Success Rate (%)", mode="lines+markers", line=dict(color="#2ca02c", width=2)))
        fig.add_trace(go.Bar(x=trends["run_date"], y=trends["failed_runs"], name="Failed Runs", marker=dict(color="#d62728", opacity=0.5), yaxis="y2"))
        fig.update_layout(title="Job Success Rate and Failures Over Time", xaxis_title="Date", yaxis=dict(title="Success Rate (%)"), yaxis2=dict(title="Failed Runs", overlaying="y", side="right"), hovermode="x unified", height=400)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No reliability trend data available")

    # Most Unreliable Jobs
    st.header("⚠️ Most Unreliable Jobs")
    with st.spinner("Identifying unreliable jobs..."):
        unreliable = get_most_unreliable_jobs(start_date_str, end_date_str, limit=15)

    if not unreliable.empty:
        fig = px.bar(unreliable, y="job_name", x="failure_rate", orientation="h", title="Top 15 Jobs by Failure Rate", labels={"job_name": "Job", "failure_rate": "Failure Rate (%)"}, color="failure_rate", color_continuous_scale="Reds")
        fig.update_layout(height=500)
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(unreliable[["job_name", "total_runs", "failed_runs", "failure_rate"]], use_container_width=True, hide_index=True)
    else:
        st.success("✅ No jobs with significant failure rates detected")

    # Failure Breakdown
    st.header("❌ Failure Analysis")
    col1, col2 = st.columns(2)

    with col1:
        with st.spinner("Analyzing failures..."):
            failures = get_failure_breakdown(start_date_str, end_date_str)

        if not failures.empty:
            fig = px.pie(failures, values="run_count", names="state", title="Failure Types Distribution")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.success("✅ No failures detected")

    with col2:
        with st.spinner("Analyzing hourly patterns..."):
            hourly = get_hourly_failure_pattern(start_date_str, end_date_str)

        if not hourly.empty:
            fig = px.bar(hourly, x="hour_of_day", y="failure_rate", title="Failure Rate by Hour of Day", labels={"hour_of_day": "Hour", "failure_rate": "Failure Rate (%)"})
            st.plotly_chart(fig, use_container_width=True)

    # Cluster Correlation
    st.header("🖥️ Cluster Failure Correlation")
    with st.spinner("Analyzing cluster failures..."):
        cluster_failures = get_cluster_failure_correlation(start_date_str, end_date_str)

    if not cluster_failures.empty:
        st.dataframe(cluster_failures[["cluster_name", "total_runs", "failed_runs", "failure_rate"]].head(20), use_container_width=True, hide_index=True)
    else:
        st.info("No cluster failure correlation data available")

    st.markdown("---")
    st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Data cached for {settings.CACHE_TTL_SECONDS} seconds")

if __name__ == "__main__":
    main()
