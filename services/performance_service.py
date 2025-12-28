"""Performance monitoring service for Databricks jobs and tasks.

Provides methods to track and analyze job execution performance including:
- Job execution duration
- Stage and task-level metrics
- Shuffle operations
- Retry and failure patterns
"""

from typing import Dict, List, Optional
import pandas as pd
import streamlit as st
from datetime import datetime

from clients.sql_client import execute_query
from clients.databricks_client import get_job_runs


@st.cache_data(ttl=300)
def get_job_performance_summary(start_date: str, end_date: str) -> Dict:
    """Get high-level job performance summary.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        Dictionary with job performance metrics
    """
    sql = f"""
        SELECT
            COUNT(DISTINCT run_id) as total_runs,
            COUNT(DISTINCT CASE WHEN state = 'SUCCESS' THEN run_id END) as successful_runs,
            COUNT(DISTINCT CASE WHEN state = 'FAILED' THEN run_id END) as failed_runs,
            AVG(duration_ms) as avg_duration_ms,
            PERCENTILE(duration_ms, 0.5) as p50_duration_ms,
            PERCENTILE(duration_ms, 0.95) as p95_duration_ms,
            MAX(duration_ms) as max_duration_ms
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        AND duration_ms IS NOT NULL
    """

    df = execute_query(sql)

    if df.empty:
        return {
            "total_runs": 0,
            "successful_runs": 0,
            "failed_runs": 0,
            "success_rate": 0,
            "avg_duration_ms": 0,
            "p50_duration_ms": 0,
            "p95_duration_ms": 0,
            "max_duration_ms": 0
        }

    row = df.iloc[0]
    total_runs = int(row["total_runs"]) if pd.notna(row["total_runs"]) else 0
    successful_runs = int(row["successful_runs"]) if pd.notna(row["successful_runs"]) else 0

    return {
        "total_runs": total_runs,
        "successful_runs": successful_runs,
        "failed_runs": int(row["failed_runs"]) if pd.notna(row["failed_runs"]) else 0,
        "success_rate": (successful_runs / total_runs * 100) if total_runs > 0 else 0,
        "avg_duration_ms": float(row["avg_duration_ms"]) if pd.notna(row["avg_duration_ms"]) else 0,
        "p50_duration_ms": float(row["p50_duration_ms"]) if pd.notna(row["p50_duration_ms"]) else 0,
        "p95_duration_ms": float(row["p95_duration_ms"]) if pd.notna(row["p95_duration_ms"]) else 0,
        "max_duration_ms": float(row["max_duration_ms"]) if pd.notna(row["max_duration_ms"]) else 0
    }


@st.cache_data(ttl=300)
def get_job_execution_stats(start_date: str, end_date: str, limit: int = 50) -> pd.DataFrame:
    """Get execution statistics per job.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of jobs to return

    Returns:
        DataFrame with per-job execution statistics
    """
    sql = f"""
        WITH job_stats AS (
            SELECT
                j.job_id,
                j.job_name,
                j.creator_user_name,
                COUNT(DISTINCT jrt.run_id) as total_runs,
                COUNT(DISTINCT CASE WHEN jrt.state = 'SUCCESS' THEN jrt.run_id END) as successful_runs,
                COUNT(DISTINCT CASE WHEN jrt.state = 'FAILED' THEN jrt.run_id END) as failed_runs,
                AVG(jrt.duration_ms) as avg_duration_ms,
                PERCENTILE(jrt.duration_ms, 0.95) as p95_duration_ms,
                MIN(jrt.period_start_time) as first_run,
                MAX(jrt.period_start_time) as last_run
            FROM system.lakeflow.job_run_timeline jrt
            JOIN system.lakeflow.jobs j ON jrt.run_id LIKE CONCAT(CAST(j.job_id AS STRING), '-%')
            WHERE jrt.period_start_time BETWEEN '{start_date}' AND '{end_date}'
            AND jrt.duration_ms IS NOT NULL
            GROUP BY j.job_id, j.job_name, j.creator_user_name
        )
        SELECT
            job_id,
            job_name,
            creator_user_name,
            total_runs,
            successful_runs,
            failed_runs,
            CASE
                WHEN total_runs > 0 THEN (successful_runs * 100.0 / total_runs)
                ELSE 0
            END as success_rate,
            avg_duration_ms,
            p95_duration_ms,
            first_run,
            last_run
        FROM job_stats
        ORDER BY total_runs DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_job_duration_trends(start_date: str, end_date: str, job_id: Optional[str] = None) -> pd.DataFrame:
    """Get job duration trends over time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        job_id: Optional job ID to filter

    Returns:
        DataFrame with duration trends
    """
    job_filter = f"AND run_id LIKE '{job_id}-%'" if job_id else ""

    sql = f"""
        SELECT
            DATE_TRUNC('DAY', period_start_time) as run_date,
            COUNT(DISTINCT run_id) as run_count,
            AVG(duration_ms) as avg_duration_ms,
            PERCENTILE(duration_ms, 0.5) as p50_duration_ms,
            PERCENTILE(duration_ms, 0.95) as p95_duration_ms,
            MAX(duration_ms) as max_duration_ms
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        AND duration_ms IS NOT NULL
        {job_filter}
        GROUP BY DATE_TRUNC('DAY', period_start_time)
        ORDER BY run_date
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_task_level_performance(start_date: str, end_date: str, run_id: Optional[str] = None) -> pd.DataFrame:
    """Get task-level performance metrics.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        run_id: Optional run ID to filter

    Returns:
        DataFrame with task-level metrics
    """
    run_filter = f"AND run_id = '{run_id}'" if run_id else ""

    sql = f"""
        SELECT
            run_id,
            task_key,
            state,
            duration_ms,
            cluster_id,
            period_start_time,
            period_end_time
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        AND task_key IS NOT NULL
        {run_filter}
        ORDER BY period_start_time DESC
        LIMIT 1000
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_failure_patterns(start_date: str, end_date: str) -> pd.DataFrame:
    """Analyze job failure patterns.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with failure analysis
    """
    sql = f"""
        SELECT
            DATE_TRUNC('DAY', period_start_time) as failure_date,
            state,
            COUNT(DISTINCT run_id) as failure_count,
            COUNT(DISTINCT cluster_id) as affected_clusters
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        AND state IN ('FAILED', 'TIMEOUT', 'CANCELED')
        GROUP BY DATE_TRUNC('DAY', period_start_time), state
        ORDER BY failure_date DESC
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_retry_analysis(start_date: str, end_date: str) -> pd.DataFrame:
    """Analyze job retry patterns.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with retry statistics
    """
    # This is a simplified analysis - actual retry tracking requires comparing run attempts
    sql = f"""
        WITH run_attempts AS (
            SELECT
                REGEXP_EXTRACT(run_id, '^([0-9]+)', 1) as job_id,
                run_id,
                COUNT(*) as task_count,
                SUM(CASE WHEN state = 'FAILED' THEN 1 ELSE 0 END) as failed_tasks
            FROM system.lakeflow.job_run_timeline
            WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
            GROUP BY run_id
        )
        SELECT
            job_id,
            COUNT(DISTINCT run_id) as total_attempts,
            SUM(CASE WHEN failed_tasks > 0 THEN 1 ELSE 0 END) as runs_with_failures,
            AVG(task_count) as avg_tasks_per_run
        FROM run_attempts
        GROUP BY job_id
        HAVING COUNT(DISTINCT run_id) > 1
        ORDER BY total_attempts DESC
        LIMIT 50
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_slowest_jobs(start_date: str, end_date: str, limit: int = 20) -> pd.DataFrame:
    """Identify slowest jobs by average duration.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Number of jobs to return

    Returns:
        DataFrame with slowest jobs
    """
    sql = f"""
        SELECT
            j.job_name,
            COUNT(DISTINCT jrt.run_id) as run_count,
            AVG(jrt.duration_ms) as avg_duration_ms,
            MAX(jrt.duration_ms) as max_duration_ms,
            PERCENTILE(jrt.duration_ms, 0.95) as p95_duration_ms
        FROM system.lakeflow.job_run_timeline jrt
        JOIN system.lakeflow.jobs j ON jrt.run_id LIKE CONCAT(CAST(j.job_id AS STRING), '-%')
        WHERE jrt.period_start_time BETWEEN '{start_date}' AND '{end_date}'
        AND jrt.duration_ms IS NOT NULL
        GROUP BY j.job_name
        HAVING COUNT(DISTINCT jrt.run_id) >= 3
        ORDER BY avg_duration_ms DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_job_success_rate_trends(start_date: str, end_date: str) -> pd.DataFrame:
    """Get job success rate trends over time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with success rate trends
    """
    sql = f"""
        SELECT
            DATE_TRUNC('DAY', period_start_time) as run_date,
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
        GROUP BY DATE_TRUNC('DAY', period_start_time)
        ORDER BY run_date
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_task_duration_distribution(start_date: str, end_date: str) -> pd.DataFrame:
    """Get distribution of task durations for identifying outliers.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with task duration distribution
    """
    sql = f"""
        SELECT
            task_key,
            COUNT(*) as execution_count,
            AVG(duration_ms) as avg_duration_ms,
            STDDEV(duration_ms) as stddev_duration_ms,
            MIN(duration_ms) as min_duration_ms,
            MAX(duration_ms) as max_duration_ms,
            PERCENTILE(duration_ms, 0.5) as p50_duration_ms,
            PERCENTILE(duration_ms, 0.95) as p95_duration_ms
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        AND task_key IS NOT NULL
        AND duration_ms IS NOT NULL
        GROUP BY task_key
        HAVING COUNT(*) >= 3
        ORDER BY stddev_duration_ms DESC
        LIMIT 100
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_hourly_job_volume(start_date: str, end_date: str) -> pd.DataFrame:
    """Get hourly job execution volume for identifying peak times.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with hourly job volume
    """
    sql = f"""
        SELECT
            HOUR(period_start_time) as hour_of_day,
            COUNT(DISTINCT run_id) as job_count,
            AVG(duration_ms) as avg_duration_ms
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY HOUR(period_start_time)
        ORDER BY hour_of_day
    """

    return execute_query(sql)


def identify_performance_anomalies(start_date: str, end_date: str, threshold_multiplier: float = 2.0) -> pd.DataFrame:
    """Identify jobs with performance anomalies (duration significantly higher than average).

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        threshold_multiplier: Multiplier for standard deviation threshold

    Returns:
        DataFrame with anomalous job runs
    """
    sql = f"""
        WITH job_stats AS (
            SELECT
                run_id,
                AVG(duration_ms) as avg_duration_ms,
                STDDEV(duration_ms) as stddev_duration_ms
            FROM system.lakeflow.job_run_timeline
            WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
            AND duration_ms IS NOT NULL
            GROUP BY run_id
        ),
        run_durations AS (
            SELECT
                jrt.run_id,
                jrt.duration_ms,
                js.avg_duration_ms,
                js.stddev_duration_ms
            FROM system.lakeflow.job_run_timeline jrt
            JOIN job_stats js ON jrt.run_id = js.run_id
            WHERE jrt.period_start_time BETWEEN '{start_date}' AND '{end_date}'
            AND jrt.duration_ms IS NOT NULL
        )
        SELECT
            run_id,
            duration_ms,
            avg_duration_ms,
            stddev_duration_ms,
            (duration_ms - avg_duration_ms) / NULLIF(stddev_duration_ms, 0) as z_score
        FROM run_durations
        WHERE ABS((duration_ms - avg_duration_ms) / NULLIF(stddev_duration_ms, 0)) > {threshold_multiplier}
        ORDER BY z_score DESC
        LIMIT 50
    """

    return execute_query(sql)
