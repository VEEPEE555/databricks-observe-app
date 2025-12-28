"""Security & Compliance Page - Security monitoring and audit trail tracking."""

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta

from config.settings import settings
from services.security_service import (
    get_security_summary,
    get_authentication_failures,
    get_permission_changes,
    get_audit_event_trends,
    get_users_with_most_failures,
    get_action_type_breakdown
)
from services.cost_service import get_default_date_range
from utils.formatters import format_number
from utils.cache_manager import clear_all_caches

st.set_page_config(page_title="Security & Compliance - Databricks Observability", page_icon="🔒", layout="wide")

def main():
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("🔒 Security & Compliance")
        st.markdown("Security monitoring and audit trail tracking")
    with col2:
        if st.button("🔄 Refresh Data", use_container_width=True):
            clear_all_caches()
            st.rerun()

    st.markdown("---")

    with st.sidebar:
        st.header("📅 Filters")
        date_range_option = st.selectbox("Time Range", ["Last 7 days", "Last 30 days", "Last 90 days"])
        days = {"Last 7 days": 7, "Last 30 days": 30, "Last 90 days": 90}.get(date_range_option, 30)
        start_date_str, end_date_str = get_default_date_range(days)

    st.markdown(f"**Analysis Period:** {start_date_str} to {end_date_str}")

    # Security Overview
    st.header("📊 Security Overview")
    with st.spinner("Loading security summary..."):
        summary = get_security_summary(start_date_str, end_date_str)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Audit Events", format_number(summary["total_audit_events"], decimals=0))
    col2.metric("Unique Users", format_number(summary["unique_users"], decimals=0))
    col3.metric("Auth Failures", format_number(summary["auth_failures"], decimals=0), delta=None if summary["auth_failures"] == 0 else f"-{summary['auth_failures']}")
    col4.metric("Permission Changes", format_number(summary["permission_changes"], decimals=0))

    # Audit Event Trends
    st.header("📈 Audit Event Trends")
    with st.spinner("Loading audit trends..."):
        trends = get_audit_event_trends(start_date_str, end_date_str)

    if not trends.empty:
        trends["event_date"] = pd.to_datetime(trends["event_date"])
        fig = px.line(trends, x="event_date", y=["total_events", "unique_users", "auth_failures"], title="Daily Audit Activity", labels={"value": "Count", "variable": "Metric"})
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)

    # Authentication Failures
    st.header("❌ Authentication Failures")
    col1, col2 = st.columns([2, 1])

    with col1:
        with st.spinner("Loading authentication failures..."):
            auth_failures = get_authentication_failures(start_date_str, end_date_str, limit=50)

        if not auth_failures.empty:
            st.dataframe(auth_failures[["event_time", "user_identity", "action_name"]], use_container_width=True, hide_index=True, height=300)
        else:
            st.success("✅ No authentication failures detected")

    with col2:
        st.subheader("Users with Most Failures")
        users_failures = get_users_with_most_failures(start_date_str, end_date_str, limit=10)
        if not users_failures.empty:
            st.dataframe(users_failures[["user_identity", "failure_count"]], use_container_width=True, hide_index=True)

    # Permission Changes
    st.header("🔑 Permission Changes")
    with st.spinner("Loading permission changes..."):
        permissions = get_permission_changes(start_date_str, end_date_str, limit=50)

    if not permissions.empty:
        st.dataframe(permissions[["event_time", "user_identity", "action_name"]], use_container_width=True, hide_index=True, height=300)
    else:
        st.info("No permission changes detected")

    # Action Breakdown
    st.header("📋 Action Type Breakdown")
    with st.spinner("Loading action breakdown..."):
        actions = get_action_type_breakdown(start_date_str, end_date_str)

    if not actions.empty:
        fig = px.pie(actions.head(15), values="event_count", names="action_name", title="Top 15 Action Types")
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(actions, use_container_width=True, hide_index=True, height=300)

    st.markdown("---")
    st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()
