"""Cost Analysis Page - Detailed DBU consumption and cost tracking.

This page provides comprehensive cost analysis including:
- DBU consumption trends
- Cost breakdown by cluster, SKU, and workload type
- Idle time analysis
- Cost optimization recommendations
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from config.settings import settings
from services.cost_service import (
    get_dbu_summary,
    get_dbu_by_cluster,
    get_dbu_by_sku,
    get_dbu_trends,
    get_dbu_by_workload_type,
    get_cost_estimate,
    get_top_cost_drivers,
    calculate_idle_time_cost,
    get_default_date_range,
    get_dbu_by_date,
    get_cluster_utilization_for_cost
)
from utils.formatters import (
    format_currency,
    format_number,
    format_percentage,
    format_dbu
)
from utils.cache_manager import clear_all_caches

# Page configuration
st.set_page_config(
    page_title="Cost Analysis - Databricks Observability",
    page_icon="💰",
    layout="wide"
)

# Custom CSS
st.markdown("""
<style>
    .big-metric {
        font-size: 2rem;
        font-weight: bold;
        color: #1f77b4;
    }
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
    """Main function for cost analysis page."""

    # Header
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("💰 Cost Analysis")
        st.markdown("Comprehensive DBU consumption and cost tracking")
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

        # Pricing configuration
        st.header("💵 Pricing")
        price_per_dbu = st.number_input(
            "Price per DBU (USD)",
            min_value=0.0,
            max_value=10.0,
            value=0.70,
            step=0.05,
            help="Average price per DBU. Actual pricing varies by SKU and region."
        )

        st.info(
            "💡 **Note:** Pricing is simplified. "
            "Actual costs vary by SKU, region, and contract terms."
        )

    # Main content
    st.markdown(f"**Analysis Period:** {start_date_str} to {end_date_str}")

    # Section 1: Cost Overview
    st.markdown('<div class="section-header">📊 Cost Overview</div>', unsafe_allow_html=True)

    with st.spinner("Loading cost summary..."):
        summary = get_dbu_summary(start_date_str, end_date_str)
        cost_estimate = get_cost_estimate(start_date_str, end_date_str, price_per_dbu)

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            label="Total DBUs",
            value=format_number(summary["total_dbus"], decimals=0),
            help="Total DBU consumption in the selected period"
        )

    with col2:
        st.metric(
            label="Estimated Cost",
            value=format_currency(cost_estimate["estimated_total_cost"]),
            help=f"Based on ${price_per_dbu} per DBU"
        )

    with col3:
        st.metric(
            label="Avg Daily Cost",
            value=format_currency(cost_estimate["avg_daily_cost"]),
            help="Average cost per day"
        )

    with col4:
        st.metric(
            label="Active Resources",
            value=format_number(summary["resource_count"], decimals=0),
            help="Number of distinct clusters/warehouses"
        )

    # Section 2: DBU Consumption Trends
    st.markdown('<div class="section-header">📈 DBU Consumption Trends</div>', unsafe_allow_html=True)

    with st.spinner("Loading trend data..."):
        trends_df = get_dbu_by_date(start_date_str, end_date_str)

    if not trends_df.empty:
        # Convert period to datetime for plotting
        trends_df["usage_date"] = pd.to_datetime(trends_df["usage_date"])

        # Line chart for DBU trend
        fig_trend = px.line(
            trends_df,
            x="usage_date",
            y="total_dbus",
            title="Daily DBU Consumption",
            labels={"usage_date": "Date", "total_dbus": "DBUs"},
            markers=True
        )
        fig_trend.update_layout(height=400)
        st.plotly_chart(fig_trend, use_container_width=True)

        # Area chart showing cumulative cost
        trends_df["estimated_cost"] = trends_df["total_dbus"] * price_per_dbu
        trends_df["cumulative_cost"] = trends_df["estimated_cost"].cumsum()

        fig_cumulative = px.area(
            trends_df,
            x="usage_date",
            y="cumulative_cost",
            title="Cumulative Cost Over Time",
            labels={"usage_date": "Date", "cumulative_cost": "Cumulative Cost (USD)"}
        )
        fig_cumulative.update_layout(height=400)
        st.plotly_chart(fig_cumulative, use_container_width=True)
    else:
        st.info("No trend data available for the selected period")

    # Section 3: Cost Breakdown
    st.markdown('<div class="section-header">🔍 Cost Breakdown</div>', unsafe_allow_html=True)

    tab1, tab2, tab3 = st.tabs(["By Cluster", "By SKU Type", "By Workload Type"])

    with tab1:
        st.subheader("Top Clusters by DBU Consumption")

        with st.spinner("Loading cluster data..."):
            clusters_df = get_dbu_by_cluster(start_date_str, end_date_str, limit=50)

        if not clusters_df.empty:
            # Add cost estimate
            clusters_df["estimated_cost"] = clusters_df["total_dbus"] * price_per_dbu

            # Display table
            display_df = clusters_df[["cluster_name", "creator_user_name", "total_dbus", "estimated_cost", "days_active"]].copy()
            display_df.columns = ["Cluster Name", "Creator", "DBUs", "Est. Cost (USD)", "Days Active"]

            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True
            )

            # Horizontal bar chart
            top_15 = clusters_df.head(15)
            fig_clusters = px.bar(
                top_15,
                y="cluster_name",
                x="total_dbus",
                orientation="h",
                title="Top 15 Clusters by DBU Consumption",
                labels={"cluster_name": "Cluster", "total_dbus": "DBUs"},
                color="total_dbus",
                color_continuous_scale="Blues"
            )
            fig_clusters.update_layout(height=500)
            st.plotly_chart(fig_clusters, use_container_width=True)
        else:
            st.info("No cluster data available")

    with tab2:
        st.subheader("DBU Consumption by SKU Type")

        with st.spinner("Loading SKU data..."):
            sku_df = get_dbu_by_sku(start_date_str, end_date_str)

        if not sku_df.empty:
            # Add cost estimate
            sku_df["estimated_cost"] = sku_df["total_dbus"] * price_per_dbu

            # Pie chart
            fig_sku_pie = px.pie(
                sku_df,
                values="total_dbus",
                names="sku_name",
                title="DBU Distribution by SKU",
                hole=0.4
            )
            st.plotly_chart(fig_sku_pie, use_container_width=True)

            # Table
            display_df = sku_df[["sku_name", "total_dbus", "estimated_cost", "avg_daily_dbus"]].copy()
            display_df.columns = ["SKU Name", "Total DBUs", "Est. Cost (USD)", "Avg Daily DBUs"]

            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No SKU data available")

    with tab3:
        st.subheader("DBU Consumption by Workload Type")

        with st.spinner("Loading workload data..."):
            workload_df = get_dbu_by_workload_type(start_date_str, end_date_str)

        if not workload_df.empty:
            # Add cost estimate
            workload_df["estimated_cost"] = workload_df["total_dbus"] * price_per_dbu

            # Pie chart
            fig_workload = px.pie(
                workload_df,
                values="total_dbus",
                names="workload_type",
                title="DBU Distribution by Workload Type",
                color_discrete_sequence=px.colors.qualitative.Set3
            )
            st.plotly_chart(fig_workload, use_container_width=True)

            # Table
            display_df = workload_df[["workload_type", "total_dbus", "estimated_cost", "cluster_count"]].copy()
            display_df.columns = ["Workload Type", "Total DBUs", "Est. Cost (USD)", "Cluster Count"]

            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No workload data available")

    # Section 4: Cost Efficiency Analysis
    st.markdown('<div class="section-header">⚡ Cost Efficiency Analysis</div>', unsafe_allow_html=True)

    with st.spinner("Analyzing idle time and cost waste..."):
        idle_df = calculate_idle_time_cost(start_date_str, end_date_str, price_per_dbu)

    if not idle_df.empty:
        st.warning(
            f"⚠️ Found {len(idle_df)} clusters with >50% idle time, "
            f"representing potential cost savings of {format_currency(idle_df['estimated_idle_cost'].sum())}"
        )

        # Display idle clusters
        display_df = idle_df[["cluster_name", "idle_percent", "estimated_idle_dbus", "estimated_idle_cost"]].copy()
        display_df.columns = ["Cluster Name", "Idle Time %", "Idle DBUs", "Estimated Waste (USD)"]

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )

        # Scatter plot: Runtime vs Cost with idle time as bubble size
        utilization_df = get_cluster_utilization_for_cost(start_date_str, end_date_str)

        if not utilization_df.empty:
            utilization_df["estimated_cost"] = utilization_df["total_dbus"] * price_per_dbu

            fig_scatter = px.scatter(
                utilization_df,
                x="avg_cpu_percent",
                y="estimated_cost",
                size="total_dbus",
                color="utilization_category",
                hover_data=["cluster_name", "avg_memory_percent"],
                title="Cluster Cost vs CPU Utilization",
                labels={
                    "avg_cpu_percent": "Avg CPU Utilization (%)",
                    "estimated_cost": "Estimated Cost (USD)",
                    "utilization_category": "Category"
                },
                color_discrete_map={
                    "Under-utilized": "#ff7f0e",
                    "Well-utilized": "#2ca02c",
                    "Over-utilized": "#d62728"
                }
            )
            fig_scatter.update_layout(height=500)
            st.plotly_chart(fig_scatter, use_container_width=True)
    else:
        st.success("✅ No significant idle time detected in the analysis period")

    # Section 5: Top Cost Drivers
    st.markdown('<div class="section-header">🎯 Top Cost Drivers</div>', unsafe_allow_html=True)

    with st.spinner("Identifying top cost drivers..."):
        cost_drivers = get_top_cost_drivers(start_date_str, end_date_str, top_n=10)

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Top Users by DBU Consumption")
        users_df = cost_drivers["top_users"]

        if not users_df.empty:
            users_df["estimated_cost"] = users_df["total_dbus"] * price_per_dbu
            display_df = users_df[["user", "cluster_count", "total_dbus", "estimated_cost"]].copy()
            display_df.columns = ["User", "Clusters", "Total DBUs", "Est. Cost (USD)"]

            st.dataframe(
                display_df,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No user data available")

    with col2:
        st.subheader("Summary Statistics")

        if summary["total_dbus"] > 0:
            st.metric("Days Analyzed", summary["days_count"])
            st.metric("Unique Clusters", summary["cluster_count"])
            st.metric("Avg Daily DBUs", format_number(summary["avg_daily_dbus"], decimals=2))

            # Projected monthly cost
            if summary["days_count"] > 0:
                daily_avg_cost = cost_estimate["avg_daily_cost"]
                projected_monthly = daily_avg_cost * 30
                st.metric(
                    "Projected Monthly Cost",
                    format_currency(projected_monthly),
                    help="Based on current daily average"
                )

    # Footer
    st.markdown("---")
    st.caption(
        f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
        f"Data cached for {settings.CACHE_TTL_SECONDS} seconds"
    )


if __name__ == "__main__":
    main()
