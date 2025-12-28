"""Reliability and health monitoring service for Databricks.

Provides methods to track and analyze job reliability including:
- Job success/failure rates
- Notebook execution patterns
- Pipeline dependency health
- Cell execution failures
"""

from typing import Dict, Optional
import pandas as pd
import streamlit as st

from clients.sql_client import execute_query


@st.cache_data(ttl=300)
def get_reliability_summary(start_date: str, end_date: str) -> Dict:
    """Get high-level reliability summary.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        Dictionary with reliability metrics
    """
    sql = f"""
        SELECT
            COUNT(DISTINCT run_id) as total_runs,
            COUNT(DISTINCT CASE WHEN state = 'SUCCESS' THEN run_id END) as successful_runs,
            COUNT(DISTINCT CASE WHEN state = 'FAILED' THEN run_id END) as failed_runs,
            COUNT(DISTINCT CASE WHEN state = 'TIMEOUT' THEN run_id END) as timeout_runs,
            COUNT(DISTINCT CASE WHEN state = 'CANCELED' THEN run_id END) as canceled_runs
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
    """

    df = execute_query(sql)

    if df.empty:
        return {
            "total_runs": 0,
            "successful_runs": 0,
            "failed_runs": 0,
            "timeout_runs": 0,
            "canceled_runs": 0,
            "success_rate": 0,
            "failure_rate": 0
        }

    row = df.iloc[0]
    total_runs = int(row["total_runs"]) if pd.notna(row["total_runs"]) else 0
    successful_runs = int(row["successful_runs"]) if pd.notna(row["successful_runs"]) else 0
    failed_runs = int(row["failed_runs"]) if pd.notna(row["failed_runs"]) else 0

    return {
        "total_runs": total_runs,
        "successful_runs": successful_runs,
        "failed_runs": failed_runs,
        "timeout_runs": int(row["timeout_runs"]) if pd.notna(row["timeout_runs"]) else 0,
        "canceled_runs": int(row["canceled_runs"]) if pd.notna(row["canceled_runs"]) else 0,
        "success_rate": (successful_runs / total_runs * 100) if total_runs > 0 else 0,
        "failure_rate": (failed_runs / total_runs * 100) if total_runs > 0 else 0
    }


@st.cache_data(ttl=300)
def get_job_reliability_stats(start_date: str, end_date: str, limit: int = 50) -> pd.DataFrame:
    """Get reliability statistics per job.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of jobs to return

    Returns:
        DataFrame with per-job reliability metrics
    """
    sql = f"""
        WITH job_runs AS (
            SELECT
                REGEXP_EXTRACT(run_id, '^([0-9]+)', 1) as job_id,
                run_id,
                state,
                period_start_time
            FROM system.lakeflow.job_run_timeline
            WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        )
        SELECT
            jr.job_id,
            j.job_name,
            COUNT(DISTINCT jr.run_id) as total_runs,
            COUNT(DISTINCT CASE WHEN jr.state = 'SUCCESS' THEN jr.run_id END) as successful_runs,
            COUNT(DISTINCT CASE WHEN jr.state = 'FAILED' THEN jr.run_id END) as failed_runs,
            CASE
                WHEN COUNT(DISTINCT jr.run_id) > 0
                THEN COUNT(DISTINCT CASE WHEN jr.state = 'SUCCESS' THEN jr.run_id END) * 100.0 / COUNT(DISTINCT jr.run_id)
                ELSE 0
            END as success_rate,
            MIN(jr.period_start_time) as first_run,
            MAX(jr.period_start_time) as last_run
        FROM job_runs jr
        LEFT JOIN system.lakeflow.jobs j ON CAST(jr.job_id AS BIGINT) = j.job_id
        GROUP BY jr.job_id, j.job_name
        ORDER BY total_runs DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_failure_breakdown(start_date: str, end_date: str) -> pd.DataFrame:
    """Get breakdown of failures by state type.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with failure type breakdown
    """
    sql = f"""
        SELECT
            state,
            COUNT(DISTINCT run_id) as run_count,
            COUNT(DISTINCT cluster_id) as affected_clusters,
            COUNT(DISTINCT DATE(period_start_time)) as affected_days
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        AND state IN ('FAILED', 'TIMEOUT', 'CANCELED', 'INTERNAL_ERROR')
        GROUP BY state
        ORDER BY run_count DESC
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_most_unreliable_jobs(start_date: str, end_date: str, limit: int = 20) -> pd.DataFrame:
    """Identify jobs with highest failure rates.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Number of jobs to return

    Returns:
        DataFrame with most unreliable jobs
    """
    sql = f"""
        WITH job_stats AS (
            SELECT
                REGEXP_EXTRACT(run_id, '^([0-9]+)', 1) as job_id,
                COUNT(DISTINCT run_id) as total_runs,
                COUNT(DISTINCT CASE WHEN state = 'FAILED' THEN run_id END) as failed_runs
            FROM system.lakeflow.job_run_timeline
            WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
            GROUP BY REGEXP_EXTRACT(run_id, '^([0-9]+)', 1)
            HAVING COUNT(DISTINCT run_id) >= 3
        )
        SELECT
            js.job_id,
            j.job_name,
            js.total_runs,
            js.failed_runs,
            (js.failed_runs * 100.0 / js.total_runs) as failure_rate
        FROM job_stats js
        LEFT JOIN system.lakeflow.jobs j ON CAST(js.job_id AS BIGINT) = j.job_id
        WHERE js.failed_runs > 0
        ORDER BY failure_rate DESC, js.failed_runs DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_reliability_trends(start_date: str, end_date: str) -> pd.DataFrame:
    """Get reliability trends over time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with daily reliability metrics
    """
    sql = f"""
        SELECT
            DATE(period_start_time) as run_date,
            COUNT(DISTINCT run_id) as total_runs,
            COUNT(DISTINCT CASE WHEN state = 'SUCCESS' THEN run_id END) as successful_runs,
            COUNT(DISTINCT CASE WHEN state = 'FAILED' THEN run_id END) as failed_runs,
            CASE
                WHEN COUNT(DISTINCT run_id) > 0
                THEN COUNT(DISTINCT CASE WHEN state = 'SUCCESS' THEN run_id END) * 100.0 / COUNT(DISTINCT run_id)
                ELSE 0
            END as success_rate
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY DATE(period_start_time)
        ORDER BY run_date
    """

    return execute_query(sql)


@st.cache_data(ttl=600)
def get_pipeline_health(start_date: str, end_date: str) -> pd.DataFrame:
    """Analyze pipeline health and dependencies.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with pipeline health metrics
    """
    sql = f"""
        SELECT
            j.job_name as pipeline_name,
            COUNT(DISTINCT jrt.run_id) as total_runs,
            COUNT(DISTINCT CASE WHEN jrt.state = 'SUCCESS' THEN jrt.run_id END) as successful_runs,
            AVG(jrt.duration_ms) as avg_duration_ms,
            MAX(jrt.period_start_time) as last_run_time
        FROM system.lakeflow.job_run_timeline jrt
        JOIN system.lakeflow.jobs j ON jrt.run_id LIKE CONCAT(CAST(j.job_id AS STRING), '-%')
        WHERE jrt.period_start_time BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY j.job_name
        ORDER BY total_runs DESC
        LIMIT 100
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_task_failure_analysis(start_date: str, end_date: str) -> pd.DataFrame:
    """Analyze task-level failures.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with task failure analysis
    """
    sql = f"""
        SELECT
            task_key,
            COUNT(*) as total_executions,
            COUNT(CASE WHEN state = 'FAILED' THEN 1 END) as failed_executions,
            CASE
                WHEN COUNT(*) > 0
                THEN COUNT(CASE WHEN state = 'FAILED' THEN 1 END) * 100.0 / COUNT(*)
                ELSE 0
            END as failure_rate
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        AND task_key IS NOT NULL
        GROUP BY task_key
        HAVING COUNT(*) >= 3
        AND COUNT(CASE WHEN state = 'FAILED' THEN 1 END) > 0
        ORDER BY failure_rate DESC, failed_executions DESC
        LIMIT 50
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_cluster_failure_correlation(start_date: str, end_date: str) -> pd.DataFrame:
    """Correlate failures with specific clusters.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with cluster failure correlation
    """
    sql = f"""
        SELECT
            jrt.cluster_id,
            c.cluster_name,
            COUNT(DISTINCT jrt.run_id) as total_runs,
            COUNT(DISTINCT CASE WHEN jrt.state = 'FAILED' THEN jrt.run_id END) as failed_runs,
            CASE
                WHEN COUNT(DISTINCT jrt.run_id) > 0
                THEN COUNT(DISTINCT CASE WHEN jrt.state = 'FAILED' THEN jrt.run_id END) * 100.0 / COUNT(DISTINCT jrt.run_id)
                ELSE 0
            END as failure_rate
        FROM system.lakeflow.job_run_timeline jrt
        LEFT JOIN system.compute.clusters c ON jrt.cluster_id = c.cluster_id
        WHERE jrt.period_start_time BETWEEN '{start_date}' AND '{end_date}'
        AND jrt.cluster_id IS NOT NULL
        GROUP BY jrt.cluster_id, c.cluster_name
        HAVING COUNT(DISTINCT jrt.run_id) >= 5
        ORDER BY failure_rate DESC, failed_runs DESC
        LIMIT 30
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_mean_time_to_failure(start_date: str, end_date: str) -> pd.DataFrame:
    """Calculate mean time to failure for jobs.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with MTTF metrics
    """
    sql = f"""
        WITH failures AS (
            SELECT
                REGEXP_EXTRACT(run_id, '^([0-9]+)', 1) as job_id,
                period_start_time,
                state,
                LAG(period_start_time) OVER (
                    PARTITION BY REGEXP_EXTRACT(run_id, '^([0-9]+)', 1)
                    ORDER BY period_start_time
                ) as prev_run_time
            FROM system.lakeflow.job_run_timeline
            WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
            AND state = 'FAILED'
        )
        SELECT
            f.job_id,
            j.job_name,
            COUNT(*) as failure_count,
            AVG(UNIX_TIMESTAMP(f.period_start_time) - UNIX_TIMESTAMP(f.prev_run_time)) / 3600 as avg_hours_between_failures
        FROM failures f
        LEFT JOIN system.lakeflow.jobs j ON CAST(f.job_id AS BIGINT) = j.job_id
        WHERE f.prev_run_time IS NOT NULL
        GROUP BY f.job_id, j.job_name
        HAVING COUNT(*) >= 2
        ORDER BY avg_hours_between_failures ASC
        LIMIT 30
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_hourly_failure_pattern(start_date: str, end_date: str) -> pd.DataFrame:
    """Identify failure patterns by hour of day.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with hourly failure patterns
    """
    sql = f"""
        SELECT
            HOUR(period_start_time) as hour_of_day,
            COUNT(DISTINCT run_id) as total_runs,
            COUNT(DISTINCT CASE WHEN state = 'FAILED' THEN run_id END) as failed_runs,
            CASE
                WHEN COUNT(DISTINCT run_id) > 0
                THEN COUNT(DISTINCT CASE WHEN state = 'FAILED' THEN run_id END) * 100.0 / COUNT(DISTINCT run_id)
                ELSE 0
            END as failure_rate
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY HOUR(period_start_time)
        ORDER BY hour_of_day
    """

    return execute_query(sql)
