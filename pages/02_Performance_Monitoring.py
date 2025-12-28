"""Performance Monitoring Page - Job execution and performance tracking.

This page provides comprehensive performance monitoring including:
- Job execution duration tracking
- Success/failure rates
- Duration trends and anomalies
- Task-level performance metrics
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from config.settings import settings
from services.performance_service import (
    get_job_performance_summary,
    get_job_execution_stats,
    get_job_duration_trends,
    get_failure_patterns,
    get_slowest_jobs,
    get_job_success_rate_trends,
    get_hourly_job_volume,
    get_task_duration_distribution
)
from services.cost_service import get_default_date_range
from utils.formatters import format_number, format_percentage, format_duration
from utils.cache_manager import clear_all_caches

# Page configuration
st.set_page_config(
    page_title="Performance Monitoring - Databricks Observability",
    page_icon="⚡",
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
    """Main function for performance monitoring page."""

    # Header
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title("⚡ Performance Monitoring")
        st.markdown("Job execution performance tracking and analysis")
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

    # Main content
    st.markdown(f"**Analysis Period:** {start_date_str} to {end_date_str}")

    # Section 1: Performance Overview
    st.markdown('<div class="section-header">📊 Performance Overview</div>', unsafe_allow_html=True)

    with st.spinner("Loading performance summary..."):
        summary = get_job_performance_summary(start_date_str, end_date_str)

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            label="Total Job Runs",
            value=format_number(summary["total_runs"], decimals=0),
            help="Total number of job runs in the selected period"
        )

    with col2:
        st.metric(
            label="Success Rate",
            value=format_percentage(summary["success_rate"]),
            help="Percentage of successful job runs"
        )

    with col3:
        st.metric(
            label="Avg Duration",
            value=format_duration(summary["avg_duration_ms"]),
            help="Average job execution duration"
        )

    with col4:
        st.metric(
            label="P95 Duration",
            value=format_duration(summary["p95_duration_ms"]),
            help="95th percentile job execution duration"
        )

    # Section 2: Success Rate Trends
    st.markdown('<div class="section-header">📈 Success Rate Trends</div>', unsafe_allow_html=True)

    with st.spinner("Loading success rate trends..."):
        success_trends = get_job_success_rate_trends(start_date_str, end_date_str)

    if not success_trends.empty:
        success_trends["run_date"] = pd.to_datetime(success_trends["run_date"])

        # Create figure with dual y-axis
        fig = go.Figure()

        fig.add_trace(go.Scatter(
            x=success_trends["run_date"],
            y=success_trends["success_rate"],
            name="Success Rate (%)",
            mode="lines+markers",
            line=dict(color="#2ca02c", width=2),
            yaxis="y"
        ))

        fig.add_trace(go.Bar(
            x=success_trends["run_date"],
            y=success_trends["total_runs"],
            name="Total Runs",
            marker=dict(color="#1f77b4", opacity=0.5),
            yaxis="y2"
        ))

        fig.update_layout(
            title="Job Success Rate and Run Volume Over Time",
            xaxis=dict(title="Date"),
            yaxis=dict(title="Success Rate (%)", side="left"),
            yaxis2=dict(title="Total Runs", side="right", overlaying="y"),
            hovermode="x unified",
            height=400
        )

        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No success rate trend data available")

    # Section 3: Job Duration Trends
    st.markdown('<div class="section-header">⏱️ Duration Trends</div>', unsafe_allow_html=True)

    with st.spinner("Loading duration trends..."):
        duration_trends = get_job_duration_trends(start_date_str, end_date_str)

    if not duration_trends.empty:
        duration_trends["run_date"] = pd.to_datetime(duration_trends["run_date"])

        # Convert to seconds for better readability
        duration_trends["avg_duration_sec"] = duration_trends["avg_duration_ms"] / 1000
        duration_trends["p50_duration_sec"] = duration_trends["p50_duration_ms"] / 1000
        duration_trends["p95_duration_sec"] = duration_trends["p95_duration_ms"] / 1000
        duration_trends["max_duration_sec"] = duration_trends["max_duration_ms"] / 1000

        fig = go.Figure()

        fig.add_trace(go.Scatter(
            x=duration_trends["run_date"],
            y=duration_trends["p50_duration_sec"],
            name="P50 (Median)",
            mode="lines",
            line=dict(color="#1f77b4")
        ))

        fig.add_trace(go.Scatter(
            x=duration_trends["run_date"],
            y=duration_trends["p95_duration_sec"],
            name="P95",
            mode="lines",
            line=dict(color="#ff7f0e")
        ))

        fig.add_trace(go.Scatter(
            x=duration_trends["run_date"],
            y=duration_trends["max_duration_sec"],
            name="Max",
            mode="lines",
            line=dict(color="#d62728", dash="dot")
        ))

        fig.update_layout(
            title="Job Duration Trends (P50, P95, Max)",
            xaxis_title="Date",
            yaxis_title="Duration (seconds)",
            hovermode="x unified",
            height=400
        )

        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No duration trend data available")

    # Section 4: Job Performance Table
    st.markdown('<div class="section-header">📋 Job Performance Details</div>', unsafe_allow_html=True)

    with st.spinner("Loading job statistics..."):
        job_stats = get_job_execution_stats(start_date_str, end_date_str, limit=100)

    if not job_stats.empty:
        # Format durations
        job_stats["avg_duration_formatted"] = job_stats["avg_duration_ms"].apply(
            lambda x: format_duration(x) if pd.notna(x) else "N/A"
        )
        job_stats["p95_duration_formatted"] = job_stats["p95_duration_ms"].apply(
            lambda x: format_duration(x) if pd.notna(x) else "N/A"
        )

        # Display table
        display_df = job_stats[[
            "job_name", "total_runs", "success_rate",
            "avg_duration_formatted", "p95_duration_formatted"
        ]].copy()
        display_df.columns = ["Job Name", "Runs", "Success %", "Avg Duration", "P95 Duration"]

        # Add search filter
        search = st.text_input("🔍 Search jobs by name:", "")
        if search:
            display_df = display_df[display_df["Job Name"].str.contains(search, case=False, na=False)]

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            height=400
        )

        # Download button
        csv = job_stats.to_csv(index=False)
        st.download_button(
            label="📥 Download Full Data (CSV)",
            data=csv,
            file_name=f"job_performance_{start_date_str}_{end_date_str}.csv",
            mime="text/csv"
        )
    else:
        st.info("No job performance data available")

    # Section 5: Slowest Jobs
    st.markdown('<div class="section-header">🐌 Slowest Jobs</div>', unsafe_allow_html=True)

    col1, col2 = st.columns([2, 1])

    with col1:
        with st.spinner("Identifying slowest jobs..."):
            slowest_jobs = get_slowest_jobs(start_date_str, end_date_str, limit=15)

        if not slowest_jobs.empty:
            # Convert to seconds
            slowest_jobs["avg_duration_sec"] = slowest_jobs["avg_duration_ms"] / 1000

            fig = px.bar(
                slowest_jobs,
                y="job_name",
                x="avg_duration_sec",
                orientation="h",
                title="Top 15 Slowest Jobs by Average Duration",
                labels={"job_name": "Job Name", "avg_duration_sec": "Avg Duration (seconds)"},
                color="avg_duration_sec",
                color_continuous_scale="Reds"
            )
            fig.update_layout(height=500)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No slowest job data available")

    with col2:
        st.subheader("Performance Tips")
        st.info(
            "**Optimize slow jobs by:**\n\n"
            "✓ Analyzing task-level metrics\n"
            "✓ Checking for data skew\n"
            "✓ Optimizing shuffle operations\n"
            "✓ Right-sizing clusters\n"
            "✓ Using caching effectively\n"
            "✓ Reviewing Spark UI logs"
        )

    # Section 6: Failure Analysis
    st.markdown('<div class="section-header">❌ Failure Analysis</div>', unsafe_allow_html=True)

    with st.spinner("Analyzing failures..."):
        failures = get_failure_patterns(start_date_str, end_date_str)

    if not failures.empty:
        failures["failure_date"] = pd.to_datetime(failures["failure_date"])

        fig = px.bar(
            failures,
            x="failure_date",
            y="failure_count",
            color="state",
            title="Job Failures Over Time",
            labels={"failure_date": "Date", "failure_count": "Failure Count", "state": "Failure Type"},
            barmode="stack"
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)

        # Failure summary table
        st.subheader("Failure Summary")
        failure_summary = failures.groupby("state").agg({
            "failure_count": "sum",
            "affected_clusters": "sum"
        }).reset_index()
        failure_summary.columns = ["Failure Type", "Total Failures", "Affected Clusters"]

        st.dataframe(
            failure_summary,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.success("✅ No failures detected in the selected period")

    # Section 7: Hourly Job Volume
    st.markdown('<div class="section-header">🕐 Hourly Job Volume</div>', unsafe_allow_html=True)

    with st.spinner("Loading hourly volume data..."):
        hourly_volume = get_hourly_job_volume(start_date_str, end_date_str)

    if not hourly_volume.empty:
        fig = px.bar(
            hourly_volume,
            x="hour_of_day",
            y="job_count",
            title="Job Execution Volume by Hour of Day",
            labels={"hour_of_day": "Hour of Day (0-23)", "job_count": "Number of Jobs"},
            color="job_count",
            color_continuous_scale="Blues"
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)

        st.info("💡 Use this to identify peak hours for job execution and optimize scheduling")
    else:
        st.info("No hourly volume data available")

    # Section 8: Task Duration Distribution
    st.markdown('<div class="section-header">📊 Task Duration Variability</div>', unsafe_allow_html=True)

    with st.spinner("Analyzing task duration distribution..."):
        task_dist = get_task_duration_distribution(start_date_str, end_date_str)

    if not task_dist.empty:
        # Show top 20 most variable tasks
        top_variable = task_dist.head(20)

        st.subheader("Top 20 Tasks with Highest Duration Variability")
        st.caption("High variability may indicate data skew or inconsistent resource allocation")

        display_df = top_variable[[
            "task_key", "execution_count",
            "avg_duration_ms", "stddev_duration_ms"
        ]].copy()

        # Format durations
        display_df["avg_duration_ms"] = display_df["avg_duration_ms"].apply(
            lambda x: format_duration(x) if pd.notna(x) else "N/A"
        )
        display_df["stddev_duration_ms"] = display_df["stddev_duration_ms"].apply(
            lambda x: format_duration(x) if pd.notna(x) else "N/A"
        )

        display_df.columns = ["Task Key", "Executions", "Avg Duration", "Std Dev"]

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No task duration distribution data available")

    # Footer
    st.markdown("---")
    st.caption(
        f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | "
        f"Data cached for {settings.CACHE_TTL_SECONDS} seconds"
    )


if __name__ == "__main__":
    main()
