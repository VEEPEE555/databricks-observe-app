"""Databricks Observability Dashboard - Main Application.

This is the main entry point for the Streamlit application, displaying
a high-level dashboard with key metrics from Databricks workspace.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta
from config.settings import settings
from clients.databricks_client import test_connection, get_clusters, get_job_runs
from services.cost_service import get_dbu_summary, get_cost_estimate, get_dbu_by_date, get_default_date_range
from services.performance_service import get_job_performance_summary
from services.resource_service import get_resource_utilization_summary
from utils.formatters import format_number, format_percentage, format_duration, format_currency
from utils.cache_manager import clear_all_caches


# Page configuration
st.set_page_config(
    page_title=settings.APP_TITLE,
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        margin-bottom: 0.5rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin-bottom: 1rem;
    }
    .status-success {
        color: #28a745;
    }
    .status-error {
        color: #dc3545;
    }
</style>
""", unsafe_allow_html=True)


def main():
    """Main application function."""

    # Header
    col1, col2 = st.columns([3, 1])
    with col1:
        st.markdown(f'<div class="main-header">{settings.APP_TITLE}</div>', unsafe_allow_html=True)
    with col2:
        if st.button("🔄 Refresh", use_container_width=True):
            clear_all_caches()
            st.rerun()

    st.markdown("---")

    # Sidebar - Connection Status
    with st.sidebar:
        st.header("⚙️ Configuration")

        # Test connection
        with st.spinner("Testing connection..."):
            conn_status = test_connection()

        if conn_status["status"] == "success":
            st.success("✅ Connected to Databricks")
            st.write(f"**User:** {conn_status['user']}")
            st.write(f"**Workspace:** {conn_status['workspace']}")
        else:
            st.error("❌ Connection Failed")
            st.write(conn_status["message"])
            st.stop()

        st.markdown("---")

        # Navigation
        st.header("📑 Navigation")
        st.success(
            "**Available Pages:**\n\n"
            "✅ Cost Analysis\n"
            "✅ Performance Monitoring\n"
            "✅ Resource Utilization\n"
            "✅ Reliability & Health\n"
            "✅ Delta Lake Operations\n"
            "✅ User Activity\n"
            "✅ Security & Compliance"
        )

        st.markdown("---")

        # Settings
        st.header("⚙️ Settings")
        st.write(f"**Cache TTL:** {settings.CACHE_TTL_SECONDS}s")
        st.write(f"**Default Time Range:** {settings.DEFAULT_TIME_RANGE_DAYS} days")

    # Main content area
    if conn_status["status"] != "success":
        st.error("Please check your configuration in .env file")
        st.stop()

    # Overview Section
    st.header("📊 Workspace Overview")

    # Get default date range (30 days)
    start_date_str, end_date_str = get_default_date_range(30)

    # High-level KPIs
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        with st.spinner("Loading DBU data..."):
            summary = get_dbu_summary(start_date_str, end_date_str)

        st.metric(
            label="Total DBUs (30d)",
            value=format_number(summary["total_dbus"], decimals=0),
            delta=None,
            help="Total DBU consumption in the last 30 days"
        )

    with col2:
        with st.spinner("Calculating costs..."):
            cost_estimate = get_cost_estimate(start_date_str, end_date_str, price_per_dbu=0.70)

        st.metric(
            label="Estimated Cost (30d)",
            value=format_currency(cost_estimate["estimated_total_cost"]),
            delta=None,
            help="Estimated total cost in the last 30 days (at $0.70/DBU)"
        )

    with col3:
        with st.spinner("Loading clusters..."):
            clusters = get_clusters()
        active_clusters = sum(1 for c in clusters if c["state"] in ["RUNNING", "PENDING"])

        st.metric(
            label="Active Clusters",
            value=format_number(active_clusters, decimals=0),
            delta=None,
            help="Number of currently active clusters"
        )

    with col4:
        with st.spinner("Loading job runs..."):
            recent_runs = get_job_runs(limit=100)

        if recent_runs:
            success_count = sum(1 for run in recent_runs if run.get("result_state") == "SUCCESS")
            success_rate = (success_count / len(recent_runs)) * 100
            st.metric(
                label="Job Success Rate",
                value=format_percentage(success_rate),
                delta=None,
                help="Success rate of recent job runs (last 100)"
            )
        else:
            st.metric(
                label="Job Success Rate",
                value="N/A",
                delta=None,
                help="No recent job runs found"
            )

    st.markdown("---")

    # Cost Tracking Section (Priority)
    st.header("💰 Cost Tracking (30 Days)")

    col1, col2 = st.columns([2, 1])

    with col1:
        # DBU Consumption Trend Chart
        with st.spinner("Loading DBU trend data..."):
            trends_df = get_dbu_by_date(start_date_str, end_date_str)

        if not trends_df.empty:
            trends_df["usage_date"] = pd.to_datetime(trends_df["usage_date"])

            fig = px.line(
                trends_df,
                x="usage_date",
                y="total_dbus",
                title="Daily DBU Consumption (Last 30 Days)",
                labels={"usage_date": "Date", "total_dbus": "DBUs"},
                markers=True
            )
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No DBU trend data available for the last 30 days")

    with col2:
        st.subheader("Quick Stats")
        st.metric("Avg Daily DBUs", format_number(summary["avg_daily_dbus"], decimals=1))
        st.metric("Avg Daily Cost", format_currency(cost_estimate["avg_daily_cost"]))
        st.metric("Active Days", format_number(summary["days_count"], decimals=0))

        # Link to detailed page
        st.markdown("---")
        st.info("📊 **View detailed cost analysis** in the Cost Analysis page (sidebar)")

    st.markdown("---")

    # Performance & Resource Section
    st.header("⚡ Performance & Resources (30 Days)")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Job Performance")
        with st.spinner("Loading performance data..."):
            perf_summary = get_job_performance_summary(start_date_str, end_date_str)

        col_a, col_b = st.columns(2)
        with col_a:
            st.metric("Total Job Runs", format_number(perf_summary["total_runs"], decimals=0))
            st.metric("Success Rate", format_percentage(perf_summary["success_rate"]))
        with col_b:
            st.metric("Avg Duration", format_duration(perf_summary["avg_duration_ms"]))
            st.metric("P95 Duration", format_duration(perf_summary["p95_duration_ms"]))

        st.info("⚡ **View detailed performance metrics** in the Performance Monitoring page")

    with col2:
        st.subheader("Resource Utilization")
        with st.spinner("Loading resource data..."):
            resource_summary = get_resource_utilization_summary(start_date_str, end_date_str)

        col_a, col_b = st.columns(2)
        with col_a:
            st.metric("Active Clusters", format_number(resource_summary["active_clusters"], decimals=0))
            st.metric("Avg CPU", format_percentage(resource_summary["avg_cpu_percent"]))
        with col_b:
            st.metric("Avg Memory", format_percentage(resource_summary["avg_memory_percent"]))
            st.metric("Measurements", format_number(resource_summary["total_measurements"], decimals=0))

        st.info("🖥️ **View detailed resource metrics** in the Resource Utilization page")

    st.markdown("---")

    # Cluster Information
    st.header("🖥️ Recent Clusters")

    if clusters:
        # Create a DataFrame for display
        import pandas as pd
        clusters_df = pd.DataFrame(clusters)

        # Select and rename columns for display
        display_columns = {
            "cluster_name": "Cluster Name",
            "state": "State",
            "creator": "Creator",
            "cluster_id": "Cluster ID"
        }

        if all(col in clusters_df.columns for col in display_columns.keys()):
            clusters_display = clusters_df[list(display_columns.keys())].copy()
            clusters_display.columns = list(display_columns.values())

            st.dataframe(
                clusters_display,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.dataframe(clusters_df, use_container_width=True)
    else:
        st.info("No clusters found in workspace")

    st.markdown("---")

    # Recent Job Runs
    st.header("🔄 Recent Job Runs")

    if recent_runs:
        import pandas as pd

        # Limit to 20 for display
        display_runs = recent_runs[:20]
        runs_df = pd.DataFrame(display_runs)

        # Select columns for display
        display_columns = {
            "run_name": "Run Name",
            "state": "State",
            "result_state": "Result",
            "start_time": "Start Time",
            "duration_ms": "Duration"
        }

        if all(col in runs_df.columns for col in display_columns.keys()):
            runs_display = runs_df[list(display_columns.keys())].copy()

            # Format duration
            if "duration_ms" in runs_display.columns:
                runs_display["duration_ms"] = runs_display["duration_ms"].apply(
                    lambda x: format_duration(x) if pd.notna(x) else "N/A"
                )

            # Format start time
            if "start_time" in runs_display.columns:
                runs_display["start_time"] = pd.to_datetime(
                    runs_display["start_time"], unit="ms"
                ).dt.strftime("%Y-%m-%d %H:%M:%S")

            runs_display.columns = list(display_columns.values())

            st.dataframe(
                runs_display,
                use_container_width=True,
                hide_index=True
            )
        else:
            st.dataframe(runs_df.head(20), use_container_width=True)
    else:
        st.info("No recent job runs found")

    st.markdown("---")

    # Alerts & Recommendations
    st.header("⚠️ Alerts & Recommendations")
    st.info(
        "This section will display:\n"
        "- High-cost clusters with optimization opportunities\n"
        "- Jobs with high failure rates\n"
        "- Idle resources that can be terminated\n"
        "- Performance bottlenecks and recommendations"
    )

    # Footer
    st.markdown("---")
    st.caption(
        f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
        f"Data cached for {settings.CACHE_TTL_SECONDS} seconds"
    )


if __name__ == "__main__":
    main()
