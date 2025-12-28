"""Resource Utilization Page - Cluster resource monitoring and optimization.

This page provides comprehensive resource utilization tracking including:
- CPU and memory utilization
- Autoscaling events
- Cluster lifecycle tracking
- Under/over-utilization analysis
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from config.settings import settings
from services.resource_service import (
    get_resource_utilization_summary,
    get_cluster_utilization,
    get_cpu_utilization_trends,
    get_memory_utilization_trends,
    get_autoscaling_events,
    get_cluster_uptime_analysis,
    get_resource_utilization_heatmap,
    identify_underutilized_clusters,
    identify_overutilized_clusters,
    get_driver_vs_executor_utilization
)
from services.cost_service import get_default_date_range
from utils.formatters import format_number, format_percentage, format_bytes
from utils.cache_manager import clear_all_caches

# Page configuration
st.set_page_config(
    page_title="Resource Utilization - Databricks Observability",
    page_icon="🖥️",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    .section-header {
        font-size: 1.5rem;
        font-weight: bold;
        margin-top: 2rem;
        margin-bottom: 1rem;
        border-bottom: 2px solid #1f77b4;
        padding-bottom: 0.5rem;
    }
</style>
""", unsafe_allow_html=True)


def main():
    """Main function for resource utilization page."""

    # Header
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("🖥️ Resource Utilization")
        st.markdown("Cluster CPU, memory, and resource tracking")
    with col2:
        if st.button("🔄 Refresh Data", use_container_width=True):
            clear_all_caches()
            st.rerun()

    st.markdown("---")

    # Sidebar - Filters
    with st.sidebar:
        st.header("📅 Filters")

        # Date range selector
        date_range_option = st.selectbox(
            "Time Range",
            ["Last 7 days", "Last 30 days", "Last 90 days", "Custom"]
        )

        if date_range_option == "Custom":
            col1, col2 = st.columns(2)
            with col1:
                start_date = st.date_input(
                    "Start Date",
                    value=datetime.now().date() - timedelta(days=30)
                )
            with col2:
                end_date = st.date_input(
                    "End Date",
                    value=datetime.now().date()
                )
            start_date_str = start_date.strftime("%Y-%m-%d")
            end_date_str = end_date.strftime("%Y-%m-%d")
        else:
            days_map = {
                "Last 7 days": 7,
                "Last 30 days": 30,
                "Last 90 days": 90
            }
            days = days_map.get(date_range_option, 30)
            start_date_str, end_date_str = get_default_date_range(days)

        st.markdown("---")

        # Utilization thresholds
        st.header("⚙️ Thresholds")
        underutil_threshold = st.slider(
            "Under-utilization (%)",
            min_value=0,
            max_value=50,
            value=30,
            help="Clusters below this CPU % are considered under-utilized"
        )

        overutil_threshold = st.slider(
            "Over-utilization (%)",
            min_value=50,
            max_value=100,
            value=80,
            help="Clusters above this CPU % are considered over-utilized"
        )

    # Main content
    st.markdown(f"**Analysis Period:** {start_date_str} to {end_date_str}")

    # Section 1: Resource Overview
    st.markdown('<div class="section-header">📊 Resource Overview</div>', unsafe_allow_html=True)

    with st.spinner("Loading resource summary..."):
        summary = get_resource_utilization_summary(start_date_str, end_date_str)

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            label="Active Clusters",
            value=format_number(summary["active_clusters"], decimals=0),
            help="Number of clusters with activity in the period"
        )

    with col2:
        st.metric(
            label="Avg CPU Utilization",
            value=format_percentage(summary["avg_cpu_percent"]),
            help="Average CPU utilization across all clusters"
        )

    with col3:
        st.metric(
            label="Avg Memory Utilization",
            value=format_percentage(summary["avg_memory_percent"]),
            help="Average memory utilization across all clusters"
        )

    with col4:
        st.metric(
            label="Total Measurements",
            value=format_number(summary["total_measurements"], decimals=0),
            help="Number of resource measurements collected"
        )

    # Section 2: CPU Utilization Trends
    st.markdown('<div class="section-header">📈 CPU Utilization Trends</div>', unsafe_allow_html=True)

    with st.spinner("Loading CPU trends..."):
        cpu_trends = get_cpu_utilization_trends(start_date_str, end_date_str)

    if not cpu_trends.empty:
        cpu_trends["time_bucket"] = pd.to_datetime(cpu_trends["time_bucket"])

        # Group by time bucket and aggregate across clusters
        cpu_agg = cpu_trends.groupby("time_bucket").agg({
            "avg_cpu_percent": "mean",
            "max_cpu_percent": "max"
        }).reset_index()

        fig = go.Figure()

        fig.add_trace(go.Scatter(
            x=cpu_agg["time_bucket"],
            y=cpu_agg["avg_cpu_percent"],
            name="Average CPU",
            mode="lines",
            line=dict(color="#1f77b4", width=2),
            fill='tozeroy'
        ))

        fig.add_trace(go.Scatter(
            x=cpu_agg["time_bucket"],
            y=cpu_agg["max_cpu_percent"],
            name="Max CPU",
            mode="lines",
            line=dict(color="#ff7f0e", width=1, dash="dot")
        ))

        fig.update_layout(
            title="CPU Utilization Over Time",
            xaxis_title="Time",
            yaxis_title="CPU Utilization (%)",
            hovermode="x unified",
            height=400
        )

        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No CPU utilization data available")

    # Section 3: Memory Utilization Trends
    st.markdown('<div class="section-header">💾 Memory Utilization Trends</div>', unsafe_allow_html=True)

    with st.spinner("Loading memory trends..."):
        memory_trends = get_memory_utilization_trends(start_date_str, end_date_str)

    if not memory_trends.empty:
        memory_trends["time_bucket"] = pd.to_datetime(memory_trends["time_bucket"])

        # Group by time bucket
        memory_agg = memory_trends.groupby("time_bucket").agg({
            "avg_memory_percent": "mean",
            "max_memory_percent": "max"
        }).reset_index()

        fig = px.area(
            memory_agg,
            x="time_bucket",
            y="avg_memory_percent",
            title="Memory Utilization Over Time",
            labels={"time_bucket": "Time", "avg_memory_percent": "Memory Utilization (%)"},
            color_discrete_sequence=["#2ca02c"]
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No memory utilization data available")

    # Section 4: Cluster Utilization Table
    st.markdown('<div class="section-header">📋 Cluster Utilization Details</div>', unsafe_allow_html=True)

    with st.spinner("Loading cluster utilization..."):
        cluster_util = get_cluster_utilization(start_date_str, end_date_str, limit=100)

    if not cluster_util.empty:
        # Add utilization category
        def categorize_utilization(row):
            cpu = row["avg_cpu_percent"]
            if cpu < underutil_threshold:
                return "Under-utilized"
            elif cpu > overutil_threshold:
                return "Over-utilized"
            else:
                return "Well-utilized"

        cluster_util["category"] = cluster_util.apply(categorize_utilization, axis=1)

        # Display table
        display_df = cluster_util[[
            "cluster_name", "avg_cpu_percent", "avg_memory_percent",
            "node_count", "category"
        ]].copy()
        display_df.columns = [
            "Cluster Name", "Avg CPU %", "Avg Memory %",
            "Nodes", "Category"
        ]

        # Add search filter
        search = st.text_input("🔍 Search clusters by name:", "")
        if search:
            display_df = display_df[display_df["Cluster Name"].str.contains(search, case=False, na=False)]

        # Color code categories
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            height=400
        )

        # Category distribution
        col1, col2 = st.columns(2)

        with col1:
            category_counts = cluster_util["category"].value_counts()
            fig = px.pie(
                values=category_counts.values,
                names=category_counts.index,
                title="Cluster Utilization Categories",
                color_discrete_map={
                    "Under-utilized": "#ff7f0e",
                    "Well-utilized": "#2ca02c",
                    "Over-utilized": "#d62728"
                }
            )
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.subheader("Utilization Summary")
            st.metric("Under-utilized", category_counts.get("Under-utilized", 0))
            st.metric("Well-utilized", category_counts.get("Well-utilized", 0))
            st.metric("Over-utilized", category_counts.get("Over-utilized", 0))

    else:
        st.info("No cluster utilization data available")

    # Section 5: Under-utilized Clusters
    st.markdown('<div class="section-header">⚠️ Under-utilized Clusters</div>', unsafe_allow_html=True)

    with st.spinner("Identifying under-utilized clusters..."):
        underutil = identify_underutilized_clusters(start_date_str, end_date_str, underutil_threshold)

    if not underutil.empty:
        st.warning(
            f"Found {len(underutil)} clusters with CPU utilization below {underutil_threshold}%. "
            "Consider downsizing or terminating these clusters to reduce costs."
        )

        display_df = underutil[[
            "cluster_name", "avg_cpu_percent", "avg_memory_percent", "active_days"
        ]].copy()
        display_df.columns = ["Cluster Name", "Avg CPU %", "Avg Memory %", "Active Days"]

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.success(f"✅ No clusters found with CPU utilization below {underutil_threshold}%")

    # Section 6: Over-utilized Clusters
    st.markdown('<div class="section-header">🔥 Over-utilized Clusters</div>', unsafe_allow_html=True)

    with st.spinner("Identifying over-utilized clusters..."):
        overutil = identify_overutilized_clusters(start_date_str, end_date_str, overutil_threshold)

    if not overutil.empty:
        st.warning(
            f"Found {len(overutil)} clusters with CPU utilization above {overutil_threshold}%. "
            "Consider scaling up these clusters to improve performance."
        )

        display_df = overutil[[
            "cluster_name", "avg_cpu_percent", "max_cpu_percent", "avg_memory_percent", "max_memory_percent"
        ]].copy()
        display_df.columns = [
            "Cluster Name", "Avg CPU %", "Max CPU %", "Avg Memory %", "Max Memory %"
        ]

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.success(f"✅ No clusters found with CPU utilization above {overutil_threshold}%")

    # Section 7: Autoscaling Events
    st.markdown('<div class="section-header">📊 Autoscaling Events</div>', unsafe_allow_html=True)

    with st.spinner("Loading autoscaling events..."):
        autoscale = get_autoscaling_events(start_date_str, end_date_str)

    if not autoscale.empty:
        autoscale["time_bucket"] = pd.to_datetime(autoscale["time_bucket"])

        # Create scatter plot for scaling events
        fig = px.scatter(
            autoscale,
            x="time_bucket",
            y="cluster_name",
            size=abs(autoscale["node_change"]),
            color="scaling_action",
            title="Autoscaling Events Over Time",
            labels={"time_bucket": "Time", "cluster_name": "Cluster"},
            color_discrete_map={
                "Scale Up": "#2ca02c",
                "Scale Down": "#d62728"
            },
            hover_data=["prev_node_count", "node_count", "node_change"]
        )
        fig.update_layout(height=500)
        st.plotly_chart(fig, use_container_width=True)

        # Autoscaling summary
        st.subheader("Autoscaling Summary")
        scale_summary = autoscale.groupby("scaling_action")["node_change"].agg([
            ("count", "count"),
            ("avg_change", lambda x: abs(x).mean())
        ]).reset_index()

        st.dataframe(
            scale_summary,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No autoscaling events detected in the selected period")

    # Section 8: Resource Utilization Heatmap
    st.markdown('<div class="section-header">🗺️ Hourly Utilization Heatmap</div>', unsafe_allow_html=True)

    with st.spinner("Loading utilization heatmap..."):
        heatmap_data = get_resource_utilization_heatmap(start_date_str, end_date_str)

    if not heatmap_data.empty:
        # Pivot for heatmap
        heatmap_pivot = heatmap_data.pivot(
            index="hour_of_day",
            columns="day_of_week",
            values="avg_cpu_percent"
        )

        # Day of week labels
        day_labels = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]

        fig = go.Figure(data=go.Heatmap(
            z=heatmap_pivot.values,
            x=[day_labels[int(i)-1] for i in heatmap_pivot.columns],
            y=heatmap_pivot.index,
            colorscale="YlOrRd",
            colorbar=dict(title="CPU %")
        ))

        fig.update_layout(
            title="CPU Utilization Heatmap (by Hour and Day of Week)",
            xaxis_title="Day of Week",
            yaxis_title="Hour of Day",
            height=500
        )

        st.plotly_chart(fig, use_container_width=True)

        st.info("💡 Use this heatmap to identify peak usage patterns and optimize cluster scheduling")
    else:
        st.info("No heatmap data available")

    # Section 9: Driver vs Executor Utilization
    st.markdown('<div class="section-header">🔄 Driver vs Executor Resource Usage</div>', unsafe_allow_html=True)

    with st.spinner("Analyzing driver vs executor usage..."):
        node_dist = get_driver_vs_executor_utilization(start_date_str, end_date_str)

    if not node_dist.empty:
        # Aggregate by node type
        node_summary = node_dist.groupby("node_type").agg({
            "avg_cpu_percent": "mean",
            "avg_memory_percent": "mean",
            "node_count": "sum"
        }).reset_index()

        col1, col2 = st.columns(2)

        with col1:
            fig = px.bar(
                node_summary,
                x="node_type",
                y="avg_cpu_percent",
                title="Average CPU Utilization by Node Type",
                labels={"node_type": "Node Type", "avg_cpu_percent": "Avg CPU %"},
                color="avg_cpu_percent",
                color_continuous_scale="Blues"
            )
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig = px.bar(
                node_summary,
                x="node_type",
                y="avg_memory_percent",
                title="Average Memory Utilization by Node Type",
                labels={"node_type": "Node Type", "avg_memory_percent": "Avg Memory %"},
                color="avg_memory_percent",
                color_continuous_scale="Greens"
            )
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No driver vs executor data available")

    # Footer
    st.markdown("---")
    st.caption(
        f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
        f"Data cached for {settings.CACHE_TTL_SECONDS} seconds"
    )


if __name__ == "__main__":
    main()
