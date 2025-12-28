"""User Activity Page - User behavior and workspace usage tracking."""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from config.settings import settings
from services.user_activity_service import (
    get_user_activity_summary,
    get_most_active_users,
    get_user_activity_trends,
    get_action_breakdown,
    get_hourly_activity_pattern,
    get_workspace_usage_heatmap
)
from services.cost_service import get_default_date_range
from utils.formatters import format_number
from utils.cache_manager import clear_all_caches

st.set_page_config(page_title="User Activity - Databricks Observability", page_icon="👥", layout="wide")

def main():
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("👥 User Activity")
        st.markdown("User behavior and workspace usage tracking")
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

    # Overview
    st.header("📊 Activity Overview")
    with st.spinner("Loading activity summary..."):
        summary = get_user_activity_summary(start_date_str, end_date_str)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Users", format_number(summary["total_users"], decimals=0))
    col2.metric("Total Events", format_number(summary["total_events"], decimals=0))
    col3.metric("Unique Actions", format_number(summary["unique_actions"], decimals=0))
    col4.metric("Avg Events/Day", format_number(summary["avg_events_per_day"], decimals=0))

    # Activity Trends
    st.header("📈 User Activity Trends")
    with st.spinner("Loading trends..."):
        trends = get_user_activity_trends(start_date_str, end_date_str)

    if not trends.empty:
        trends["activity_date"] = pd.to_datetime(trends["activity_date"])
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=trends["activity_date"], y=trends["unique_users"], name="Unique Users", mode="lines+markers"))
        fig.add_trace(go.Bar(x=trends["activity_date"], y=trends["total_events"], name="Total Events", opacity=0.5, yaxis="y2"))
        fig.update_layout(title="Daily User Activity", yaxis=dict(title="Unique Users"), yaxis2=dict(title="Total Events", overlaying="y", side="right"), height=400)
        st.plotly_chart(fig, use_container_width=True)

    # Most Active Users
    st.header("🏆 Most Active Users")
    with st.spinner("Loading user stats..."):
        active_users = get_most_active_users(start_date_str, end_date_str, limit=20)

    if not active_users.empty:
        st.dataframe(active_users[["user_identity", "total_events", "unique_actions", "active_days"]], use_container_width=True, hide_index=True)

    # Hourly Patterns & Heatmap
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🕐 Hourly Activity Pattern")
        hourly = get_hourly_activity_pattern(start_date_str, end_date_str)
        if not hourly.empty:
            fig = px.bar(hourly, x="hour_of_day", y="unique_users", title="Users by Hour of Day")
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("📋 Top Actions")
        actions = get_action_breakdown(start_date_str, end_date_str)
        if not actions.empty:
            st.dataframe(actions.head(10), use_container_width=True, hide_index=True)

    # Heatmap
    st.header("🗺️ Workspace Usage Heatmap")
    with st.spinner("Loading heatmap..."):
        heatmap_data = get_workspace_usage_heatmap(start_date_str, end_date_str)

    if not heatmap_data.empty:
        heatmap_pivot = heatmap_data.pivot(index="hour_of_day", columns="day_of_week", values="unique_users")
        fig = go.Figure(data=go.Heatmap(z=heatmap_pivot.values, x=["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], y=heatmap_pivot.index, colorscale="Blues"))
        fig.update_layout(title="User Activity Heatmap (Hour vs Day of Week)", height=500)
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")
    st.caption(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    main()
