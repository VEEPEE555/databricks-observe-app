"""Cost tracking service for Databricks workspace.

Provides methods to calculate and analyze DBU consumption and costs
using system.billing.usage and related tables.
"""

from typing import Optional, Dict, Tuple
import pandas as pd
import streamlit as st
from datetime import datetime, timedelta

from clients.sql_client import execute_query


@st.cache_data(ttl=300)  # Cache for 5 minutes
def get_dbu_summary(start_date: str, end_date: str) -> Dict:
    """Get high-level DBU consumption summary.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        Dictionary with total DBUs, estimated cost, and breakdown
    """
    sql = f"""
        SELECT
            SUM(usage_quantity) as total_dbus,
            COUNT(DISTINCT usage_date) as days_count,
            COUNT(DISTINCT cluster_id) as cluster_count,
            COUNT(DISTINCT COALESCE(cluster_id, warehouse_id, 'other')) as resource_count
        FROM system.billing.usage
        WHERE usage_date BETWEEN '{start_date}' AND '{end_date}'
        AND usage_unit = 'DBUs'
    """

    df = execute_query(sql)

    if df.empty:
        return {
            "total_dbus": 0,
            "avg_daily_dbus": 0,
            "cluster_count": 0,
            "resource_count": 0,
            "days_count": 0
        }

    row = df.iloc[0]
    total_dbus = float(row["total_dbus"]) if pd.notna(row["total_dbus"]) else 0
    days_count = int(row["days_count"]) if pd.notna(row["days_count"]) else 1

    return {
        "total_dbus": total_dbus,
        "avg_daily_dbus": total_dbus / days_count if days_count > 0 else 0,
        "cluster_count": int(row["cluster_count"]) if pd.notna(row["cluster_count"]) else 0,
        "resource_count": int(row["resource_count"]) if pd.notna(row["resource_count"]) else 0,
        "days_count": days_count
    }


@st.cache_data(ttl=300)
def get_dbu_by_cluster(start_date: str, end_date: str, limit: int = 50) -> pd.DataFrame:
    """Get DBU consumption by cluster.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of clusters to return

    Returns:
        DataFrame with cluster-level DBU consumption
    """
    sql = f"""
        SELECT
            b.cluster_id,
            c.cluster_name,
            c.creator_user_name,
            SUM(b.usage_quantity) as total_dbus,
            COUNT(DISTINCT b.usage_date) as days_active,
            SUM(b.usage_quantity) / COUNT(DISTINCT b.usage_date) as avg_daily_dbus,
            MIN(b.usage_date) as first_seen,
            MAX(b.usage_date) as last_seen
        FROM system.billing.usage b
        LEFT JOIN system.compute.clusters c ON b.cluster_id = c.cluster_id
        WHERE b.usage_date BETWEEN '{start_date}' AND '{end_date}'
        AND b.usage_unit = 'DBUs'
        AND b.cluster_id IS NOT NULL
        GROUP BY b.cluster_id, c.cluster_name, c.creator_user_name
        ORDER BY total_dbus DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_dbu_by_sku(start_date: str, end_date: str) -> pd.DataFrame:
    """Get DBU consumption by SKU type.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with SKU-level breakdown
    """
    sql = f"""
        SELECT
            sku_name,
            SUM(usage_quantity) as total_dbus,
            COUNT(DISTINCT usage_date) as days_count,
            SUM(usage_quantity) / COUNT(DISTINCT usage_date) as avg_daily_dbus,
            COUNT(*) as record_count
        FROM system.billing.usage
        WHERE usage_date BETWEEN '{start_date}' AND '{end_date}'
        AND usage_unit = 'DBUs'
        GROUP BY sku_name
        ORDER BY total_dbus DESC
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_dbu_trends(start_date: str, end_date: str, granularity: str = "day") -> pd.DataFrame:
    """Get DBU consumption trends over time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        granularity: Time granularity ('day', 'week', 'month')

    Returns:
        DataFrame with time-series DBU data
    """
    # Map granularity to SQL date_trunc function
    granularity_map = {
        "day": "DAY",
        "week": "WEEK",
        "month": "MONTH"
    }
    trunc_level = granularity_map.get(granularity, "DAY")

    sql = f"""
        SELECT
            DATE_TRUNC('{trunc_level}', usage_date) as period,
            SUM(usage_quantity) as total_dbus,
            COUNT(DISTINCT cluster_id) as cluster_count,
            COUNT(DISTINCT COALESCE(cluster_id, warehouse_id, 'other')) as resource_count
        FROM system.billing.usage
        WHERE usage_date BETWEEN '{start_date}' AND '{end_date}'
        AND usage_unit = 'DBUs'
        GROUP BY DATE_TRUNC('{trunc_level}', usage_date)
        ORDER BY period
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_dbu_by_workload_type(start_date: str, end_date: str) -> pd.DataFrame:
    """Classify DBU consumption by workload type (Interactive vs Automated).

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with workload type breakdown
    """
    sql = f"""
        SELECT
            CASE
                WHEN sku_name LIKE '%JOBS%' OR sku_name LIKE '%AUTOMATED%' THEN 'Automated'
                WHEN sku_name LIKE '%ALL_PURPOSE%' OR sku_name LIKE '%INTERACTIVE%' THEN 'Interactive'
                WHEN sku_name LIKE '%SQL%' THEN 'SQL Analytics'
                WHEN sku_name LIKE '%SERVERLESS%' THEN 'Serverless'
                ELSE 'Other'
            END as workload_type,
            SUM(usage_quantity) as total_dbus,
            COUNT(DISTINCT cluster_id) as cluster_count,
            COUNT(DISTINCT usage_date) as days_active
        FROM system.billing.usage
        WHERE usage_date BETWEEN '{start_date}' AND '{end_date}'
        AND usage_unit = 'DBUs'
        GROUP BY workload_type
        ORDER BY total_dbus DESC
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_cost_estimate(start_date: str, end_date: str, price_per_dbu: float = 0.70) -> Dict:
    """Estimate costs based on DBU consumption.

    Note: This uses a simplified pricing model. Actual pricing varies by SKU,
    region, and contract terms.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        price_per_dbu: Average price per DBU in USD (default: $0.70)

    Returns:
        Dictionary with cost estimates
    """
    summary = get_dbu_summary(start_date, end_date)

    total_dbus = summary["total_dbus"]
    estimated_cost = total_dbus * price_per_dbu

    return {
        "total_dbus": total_dbus,
        "price_per_dbu": price_per_dbu,
        "estimated_total_cost": estimated_cost,
        "avg_daily_cost": estimated_cost / summary["days_count"] if summary["days_count"] > 0 else 0,
        "days_count": summary["days_count"]
    }


@st.cache_data(ttl=600)
def get_cluster_utilization_for_cost(start_date: str, end_date: str) -> pd.DataFrame:
    """Get cluster utilization metrics for cost efficiency analysis.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with cluster utilization and cost efficiency metrics
    """
    sql = f"""
        WITH cluster_metrics AS (
            SELECT
                cluster_id,
                COUNT(*) as measurement_count,
                AVG(cpu_percent) as avg_cpu_percent,
                AVG(memory_used_bytes / memory_total_bytes * 100) as avg_memory_percent
            FROM system.compute.node_timeline
            WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
            GROUP BY cluster_id
        ),
        cluster_costs AS (
            SELECT
                cluster_id,
                SUM(usage_quantity) as total_dbus
            FROM system.billing.usage
            WHERE usage_date BETWEEN '{start_date}' AND '{end_date}'
            AND usage_unit = 'DBUs'
            AND cluster_id IS NOT NULL
            GROUP BY cluster_id
        )
        SELECT
            c.cluster_id,
            cl.cluster_name,
            cc.total_dbus,
            cm.avg_cpu_percent,
            cm.avg_memory_percent,
            cm.measurement_count,
            CASE
                WHEN cm.avg_cpu_percent < 30 AND cm.avg_memory_percent < 30 THEN 'Under-utilized'
                WHEN cm.avg_cpu_percent > 80 OR cm.avg_memory_percent > 80 THEN 'Over-utilized'
                ELSE 'Well-utilized'
            END as utilization_category
        FROM cluster_costs cc
        JOIN system.compute.clusters c ON cc.cluster_id = c.cluster_id
        LEFT JOIN cluster_metrics cm ON cc.cluster_id = cm.cluster_id
        LEFT JOIN system.compute.clusters cl ON cc.cluster_id = cl.cluster_id
        WHERE cc.total_dbus > 0
        ORDER BY cc.total_dbus DESC
        LIMIT 50
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_top_cost_drivers(start_date: str, end_date: str, top_n: int = 10) -> Dict:
    """Identify top cost drivers across different dimensions.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        top_n: Number of top items to return per category

    Returns:
        Dictionary with top cost drivers by cluster, SKU, and user
    """
    # Top clusters
    clusters_df = get_dbu_by_cluster(start_date, end_date, limit=top_n)

    # Top SKUs
    sku_df = get_dbu_by_sku(start_date, end_date)
    top_skus = sku_df.head(top_n) if not sku_df.empty else pd.DataFrame()

    # Top users by cluster ownership
    sql_users = f"""
        SELECT
            c.creator_user_name as user,
            COUNT(DISTINCT b.cluster_id) as cluster_count,
            SUM(b.usage_quantity) as total_dbus
        FROM system.billing.usage b
        JOIN system.compute.clusters c ON b.cluster_id = c.cluster_id
        WHERE b.usage_date BETWEEN '{start_date}' AND '{end_date}'
        AND b.usage_unit = 'DBUs'
        AND c.creator_user_name IS NOT NULL
        GROUP BY c.creator_user_name
        ORDER BY total_dbus DESC
        LIMIT {top_n}
    """
    users_df = execute_query(sql_users)

    return {
        "top_clusters": clusters_df,
        "top_skus": top_skus,
        "top_users": users_df
    }


@st.cache_data(ttl=300)
def calculate_idle_time_cost(start_date: str, end_date: str, price_per_dbu: float = 0.70) -> pd.DataFrame:
    """Estimate cost waste from idle cluster time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        price_per_dbu: Average price per DBU in USD

    Returns:
        DataFrame with idle time analysis and cost waste estimates
    """
    # This is a simplified analysis based on low CPU utilization
    sql = f"""
        WITH cluster_activity AS (
            SELECT
                cluster_id,
                COUNT(*) as total_measurements,
                SUM(CASE WHEN cpu_percent < 10 THEN 1 ELSE 0 END) as idle_measurements,
                AVG(cpu_percent) as avg_cpu_percent
            FROM system.compute.node_timeline
            WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
            GROUP BY cluster_id
        ),
        cluster_costs AS (
            SELECT
                cluster_id,
                SUM(usage_quantity) as total_dbus
            FROM system.billing.usage
            WHERE usage_date BETWEEN '{start_date}' AND '{end_date}'
            AND usage_unit = 'DBUs'
            AND cluster_id IS NOT NULL
            GROUP BY cluster_id
        )
        SELECT
            c.cluster_id,
            cl.cluster_name,
            cc.total_dbus,
            ca.avg_cpu_percent,
            ca.idle_measurements,
            ca.total_measurements,
            (ca.idle_measurements * 1.0 / ca.total_measurements * 100) as idle_percent,
            (ca.idle_measurements * 1.0 / ca.total_measurements * cc.total_dbus) as estimated_idle_dbus
        FROM cluster_costs cc
        JOIN system.compute.clusters cl ON cc.cluster_id = cl.cluster_id
        LEFT JOIN cluster_activity ca ON cc.cluster_id = ca.cluster_id
        WHERE ca.idle_measurements > 0
        AND (ca.idle_measurements * 1.0 / ca.total_measurements) > 0.5
        ORDER BY estimated_idle_dbus DESC
        LIMIT 20
    """

    df = execute_query(sql)

    if not df.empty:
        # Calculate estimated cost waste
        df["estimated_idle_cost"] = df["estimated_idle_dbus"] * price_per_dbu

    return df


def get_default_date_range(days: int = 30) -> Tuple[str, str]:
    """Get default date range for queries.

    Args:
        days: Number of days to look back

    Returns:
        Tuple of (start_date, end_date) in 'YYYY-MM-DD' format
    """
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=days)

    return start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")


@st.cache_data(ttl=300)
def get_dbu_by_date(start_date: str, end_date: str) -> pd.DataFrame:
    """Get daily DBU consumption for trend analysis.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with daily DBU consumption
    """
    sql = f"""
        SELECT
            usage_date,
            SUM(usage_quantity) as total_dbus,
            COUNT(DISTINCT cluster_id) as cluster_count,
            COUNT(DISTINCT COALESCE(cluster_id, warehouse_id)) as resource_count
        FROM system.billing.usage
        WHERE usage_date BETWEEN '{start_date}' AND '{end_date}'
        AND usage_unit = 'DBUs'
        GROUP BY usage_date
        ORDER BY usage_date
    """

    return execute_query(sql)
