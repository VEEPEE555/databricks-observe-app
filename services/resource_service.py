"""Resource utilization service for Databricks clusters.

Provides methods to track and analyze cluster resource utilization including:
- CPU and memory utilization
- Autoscaling events
- Cluster lifecycle tracking
- Driver vs executor resource usage
"""

from typing import Dict, Optional
import pandas as pd
import streamlit as st

from clients.sql_client import execute_query
from clients.databricks_client import get_clusters, get_cluster_events


@st.cache_data(ttl=300)
def get_resource_utilization_summary(start_date: str, end_date: str) -> Dict:
    """Get high-level resource utilization summary.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        Dictionary with resource utilization metrics
    """
    sql = f"""
        SELECT
            COUNT(DISTINCT cluster_id) as active_clusters,
            AVG(cpu_percent) as avg_cpu_percent,
            AVG(memory_used_bytes / memory_total_bytes * 100) as avg_memory_percent,
            MAX(cpu_percent) as max_cpu_percent,
            MAX(memory_used_bytes / memory_total_bytes * 100) as max_memory_percent,
            COUNT(*) as total_measurements
        FROM system.compute.node_timeline
        WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
    """

    df = execute_query(sql)

    if df.empty:
        return {
            "active_clusters": 0,
            "avg_cpu_percent": 0,
            "avg_memory_percent": 0,
            "max_cpu_percent": 0,
            "max_memory_percent": 0,
            "total_measurements": 0
        }

    row = df.iloc[0]

    return {
        "active_clusters": int(row["active_clusters"]) if pd.notna(row["active_clusters"]) else 0,
        "avg_cpu_percent": float(row["avg_cpu_percent"]) if pd.notna(row["avg_cpu_percent"]) else 0,
        "avg_memory_percent": float(row["avg_memory_percent"]) if pd.notna(row["avg_memory_percent"]) else 0,
        "max_cpu_percent": float(row["max_cpu_percent"]) if pd.notna(row["max_cpu_percent"]) else 0,
        "max_memory_percent": float(row["max_memory_percent"]) if pd.notna(row["max_memory_percent"]) else 0,
        "total_measurements": int(row["total_measurements"]) if pd.notna(row["total_measurements"]) else 0
    }


@st.cache_data(ttl=300)
def get_cluster_utilization(start_date: str, end_date: str, limit: int = 50) -> pd.DataFrame:
    """Get resource utilization per cluster.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of clusters to return

    Returns:
        DataFrame with per-cluster utilization
    """
    sql = f"""
        SELECT
            nt.cluster_id,
            c.cluster_name,
            AVG(nt.cpu_percent) as avg_cpu_percent,
            AVG(nt.memory_used_bytes / nt.memory_total_bytes * 100) as avg_memory_percent,
            MAX(nt.cpu_percent) as max_cpu_percent,
            MAX(nt.memory_used_bytes / nt.memory_total_bytes * 100) as max_memory_percent,
            COUNT(DISTINCT nt.node_id) as node_count,
            COUNT(*) as measurement_count
        FROM system.compute.node_timeline nt
        LEFT JOIN system.compute.clusters c ON nt.cluster_id = c.cluster_id
        WHERE nt.timestamp BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY nt.cluster_id, c.cluster_name
        ORDER BY measurement_count DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_cpu_utilization_trends(start_date: str, end_date: str, cluster_id: Optional[str] = None) -> pd.DataFrame:
    """Get CPU utilization trends over time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        cluster_id: Optional cluster ID to filter

    Returns:
        DataFrame with CPU utilization trends
    """
    cluster_filter = f"AND cluster_id = '{cluster_id}'" if cluster_id else ""

    sql = f"""
        SELECT
            DATE_TRUNC('HOUR', timestamp) as time_bucket,
            cluster_id,
            AVG(cpu_percent) as avg_cpu_percent,
            MAX(cpu_percent) as max_cpu_percent,
            COUNT(*) as sample_count
        FROM system.compute.node_timeline
        WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
        {cluster_filter}
        GROUP BY DATE_TRUNC('HOUR', timestamp), cluster_id
        ORDER BY time_bucket
        LIMIT 1000
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_memory_utilization_trends(start_date: str, end_date: str, cluster_id: Optional[str] = None) -> pd.DataFrame:
    """Get memory utilization trends over time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        cluster_id: Optional cluster ID to filter

    Returns:
        DataFrame with memory utilization trends
    """
    cluster_filter = f"AND cluster_id = '{cluster_id}'" if cluster_id else ""

    sql = f"""
        SELECT
            DATE_TRUNC('HOUR', timestamp) as time_bucket,
            cluster_id,
            AVG(memory_used_bytes) as avg_memory_used,
            AVG(memory_total_bytes) as avg_memory_total,
            AVG(memory_used_bytes / memory_total_bytes * 100) as avg_memory_percent,
            MAX(memory_used_bytes / memory_total_bytes * 100) as max_memory_percent
        FROM system.compute.node_timeline
        WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
        {cluster_filter}
        GROUP BY DATE_TRUNC('HOUR', timestamp), cluster_id
        ORDER BY time_bucket
        LIMIT 1000
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_driver_vs_executor_utilization(start_date: str, end_date: str) -> pd.DataFrame:
    """Get driver vs executor resource utilization.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with driver vs executor breakdown
    """
    sql = f"""
        SELECT
            cluster_id,
            node_type,
            AVG(cpu_percent) as avg_cpu_percent,
            AVG(memory_used_bytes / memory_total_bytes * 100) as avg_memory_percent,
            COUNT(DISTINCT node_id) as node_count,
            COUNT(*) as measurement_count
        FROM system.compute.node_timeline
        WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
        AND node_type IS NOT NULL
        GROUP BY cluster_id, node_type
        ORDER BY cluster_id, node_type
        LIMIT 500
    """

    return execute_query(sql)


@st.cache_data(ttl=600)
def get_cluster_lifecycle_events(start_date: str, end_date: str) -> pd.DataFrame:
    """Get cluster lifecycle events (start, stop, resize).

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with cluster lifecycle events
    """
    # This uses the clusters table to track lifecycle
    sql = f"""
        SELECT
            cluster_id,
            cluster_name,
            state,
            create_time,
            terminated_time,
            creator_user_name,
            driver_node_type,
            node_type_id
        FROM system.compute.clusters
        WHERE create_time BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY create_time DESC
        LIMIT 200
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_cluster_uptime_analysis(start_date: str, end_date: str) -> pd.DataFrame:
    """Analyze cluster uptime and idle time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with uptime analysis
    """
    sql = f"""
        WITH cluster_activity AS (
            SELECT
                cluster_id,
                MIN(timestamp) as first_seen,
                MAX(timestamp) as last_seen,
                COUNT(DISTINCT DATE(timestamp)) as active_days,
                AVG(cpu_percent) as avg_cpu_percent
            FROM system.compute.node_timeline
            WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
            GROUP BY cluster_id
        )
        SELECT
            ca.cluster_id,
            c.cluster_name,
            ca.first_seen,
            ca.last_seen,
            ca.active_days,
            ca.avg_cpu_percent,
            CASE
                WHEN ca.avg_cpu_percent < 10 THEN 'Mostly Idle'
                WHEN ca.avg_cpu_percent < 30 THEN 'Low Utilization'
                WHEN ca.avg_cpu_percent < 70 THEN 'Moderate Utilization'
                ELSE 'High Utilization'
            END as utilization_category
        FROM cluster_activity ca
        LEFT JOIN system.compute.clusters c ON ca.cluster_id = c.cluster_id
        ORDER BY ca.active_days DESC
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_resource_utilization_heatmap(start_date: str, end_date: str) -> pd.DataFrame:
    """Get hourly resource utilization heatmap data.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with hourly utilization patterns
    """
    sql = f"""
        SELECT
            HOUR(timestamp) as hour_of_day,
            DAYOFWEEK(timestamp) as day_of_week,
            AVG(cpu_percent) as avg_cpu_percent,
            AVG(memory_used_bytes / memory_total_bytes * 100) as avg_memory_percent,
            COUNT(DISTINCT cluster_id) as cluster_count
        FROM system.compute.node_timeline
        WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY HOUR(timestamp), DAYOFWEEK(timestamp)
        ORDER BY day_of_week, hour_of_day
    """

    return execute_query(sql)


@st.cache_data(ttl=600)
def get_autoscaling_events(start_date: str, end_date: str) -> pd.DataFrame:
    """Identify autoscaling events by tracking node count changes.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with autoscaling activity
    """
    sql = f"""
        WITH node_counts AS (
            SELECT
                cluster_id,
                DATE_TRUNC('HOUR', timestamp) as time_bucket,
                COUNT(DISTINCT node_id) as node_count
            FROM system.compute.node_timeline
            WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
            GROUP BY cluster_id, DATE_TRUNC('HOUR', timestamp)
        ),
        scaling_changes AS (
            SELECT
                cluster_id,
                time_bucket,
                node_count,
                LAG(node_count) OVER (PARTITION BY cluster_id ORDER BY time_bucket) as prev_node_count
            FROM node_counts
        )
        SELECT
            sc.cluster_id,
            c.cluster_name,
            sc.time_bucket,
            sc.prev_node_count,
            sc.node_count,
            (sc.node_count - sc.prev_node_count) as node_change,
            CASE
                WHEN sc.node_count > sc.prev_node_count THEN 'Scale Up'
                WHEN sc.node_count < sc.prev_node_count THEN 'Scale Down'
                ELSE 'No Change'
            END as scaling_action
        FROM scaling_changes sc
        LEFT JOIN system.compute.clusters c ON sc.cluster_id = c.cluster_id
        WHERE sc.prev_node_count IS NOT NULL
        AND sc.node_count != sc.prev_node_count
        ORDER BY sc.time_bucket DESC
        LIMIT 200
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def identify_underutilized_clusters(start_date: str, end_date: str, cpu_threshold: float = 30.0) -> pd.DataFrame:
    """Identify underutilized clusters for optimization.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        cpu_threshold: CPU utilization threshold (default: 30%)

    Returns:
        DataFrame with underutilized clusters
    """
    sql = f"""
        SELECT
            nt.cluster_id,
            c.cluster_name,
            AVG(nt.cpu_percent) as avg_cpu_percent,
            AVG(nt.memory_used_bytes / nt.memory_total_bytes * 100) as avg_memory_percent,
            COUNT(DISTINCT DATE(nt.timestamp)) as active_days,
            COUNT(*) as measurement_count
        FROM system.compute.node_timeline nt
        LEFT JOIN system.compute.clusters c ON nt.cluster_id = c.cluster_id
        WHERE nt.timestamp BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY nt.cluster_id, c.cluster_name
        HAVING AVG(nt.cpu_percent) < {cpu_threshold}
        ORDER BY avg_cpu_percent ASC
        LIMIT 50
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def identify_overutilized_clusters(start_date: str, end_date: str, cpu_threshold: float = 80.0) -> pd.DataFrame:
    """Identify overutilized clusters that may need more resources.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        cpu_threshold: CPU utilization threshold (default: 80%)

    Returns:
        DataFrame with overutilized clusters
    """
    sql = f"""
        SELECT
            nt.cluster_id,
            c.cluster_name,
            AVG(nt.cpu_percent) as avg_cpu_percent,
            AVG(nt.memory_used_bytes / nt.memory_total_bytes * 100) as avg_memory_percent,
            MAX(nt.cpu_percent) as max_cpu_percent,
            MAX(nt.memory_used_bytes / nt.memory_total_bytes * 100) as max_memory_percent,
            COUNT(*) as measurement_count
        FROM system.compute.node_timeline nt
        LEFT JOIN system.compute.clusters c ON nt.cluster_id = c.cluster_id
        WHERE nt.timestamp BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY nt.cluster_id, c.cluster_name
        HAVING AVG(nt.cpu_percent) > {cpu_threshold}
        ORDER BY avg_cpu_percent DESC
        LIMIT 50
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_node_type_distribution(start_date: str, end_date: str) -> pd.DataFrame:
    """Get distribution of node types (driver vs executor).

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with node type distribution
    """
    sql = f"""
        SELECT
            node_type,
            COUNT(DISTINCT cluster_id) as cluster_count,
            COUNT(DISTINCT node_id) as node_count,
            AVG(cpu_percent) as avg_cpu_percent,
            AVG(memory_used_bytes / memory_total_bytes * 100) as avg_memory_percent
        FROM system.compute.node_timeline
        WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
        AND node_type IS NOT NULL
        GROUP BY node_type
        ORDER BY node_count DESC
    """

    return execute_query(sql)
