"""User activity monitoring service for Databricks.

Provides methods to track and analyze user activity including:
- Active user sessions
- Concurrent user tracking
- Workspace usage by team
- User activity patterns
"""

from typing import Dict
import pandas as pd
import streamlit as st

from clients.sql_client import execute_query


@st.cache_data(ttl=300)
def get_user_activity_summary(start_date: str, end_date: str) -> Dict:
    """Get high-level user activity summary.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        Dictionary with user activity metrics
    """
    sql = f"""
        SELECT
            COUNT(DISTINCT user_identity) as total_users,
            COUNT(DISTINCT action_name) as unique_actions,
            COUNT(*) as total_events,
            COUNT(DISTINCT DATE(event_time)) as active_days
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
    """

    df = execute_query(sql)

    if df.empty:
        return {
            "total_users": 0,
            "unique_actions": 0,
            "total_events": 0,
            "active_days": 0,
            "avg_events_per_day": 0
        }

    row = df.iloc[0]
    total_events = int(row["total_events"]) if pd.notna(row["total_events"]) else 0
    active_days = int(row["active_days"]) if pd.notna(row["active_days"]) else 1

    return {
        "total_users": int(row["total_users"]) if pd.notna(row["total_users"]) else 0,
        "unique_actions": int(row["unique_actions"]) if pd.notna(row["unique_actions"]) else 0,
        "total_events": total_events,
        "active_days": active_days,
        "avg_events_per_day": total_events / active_days if active_days > 0 else 0
    }


@st.cache_data(ttl=300)
def get_most_active_users(start_date: str, end_date: str, limit: int = 20) -> pd.DataFrame:
    """Get most active users by event count.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Number of users to return

    Returns:
        DataFrame with most active users
    """
    sql = f"""
        SELECT
            user_identity,
            COUNT(*) as total_events,
            COUNT(DISTINCT action_name) as unique_actions,
            COUNT(DISTINCT DATE(event_time)) as active_days,
            MIN(event_time) as first_activity,
            MAX(event_time) as last_activity
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND user_identity IS NOT NULL
        GROUP BY user_identity
        ORDER BY total_events DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_user_activity_trends(start_date: str, end_date: str) -> pd.DataFrame:
    """Get user activity trends over time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with daily user activity
    """
    sql = f"""
        SELECT
            DATE(event_time) as activity_date,
            COUNT(DISTINCT user_identity) as unique_users,
            COUNT(*) as total_events
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY DATE(event_time)
        ORDER BY activity_date
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_action_breakdown(start_date: str, end_date: str) -> pd.DataFrame:
    """Get breakdown of user actions.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with action breakdown
    """
    sql = f"""
        SELECT
            action_name,
            COUNT(*) as event_count,
            COUNT(DISTINCT user_identity) as unique_users
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND action_name IS NOT NULL
        GROUP BY action_name
        ORDER BY event_count DESC
        LIMIT 50
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_hourly_activity_pattern(start_date: str, end_date: str) -> pd.DataFrame:
    """Get hourly activity patterns.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with hourly patterns
    """
    sql = f"""
        SELECT
            HOUR(event_time) as hour_of_day,
            COUNT(DISTINCT user_identity) as unique_users,
            COUNT(*) as total_events
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY HOUR(event_time)
        ORDER BY hour_of_day
    """

    return execute_query(sql)


@st.cache_data(ttl=600)
def get_query_activity_by_user(start_date: str, end_date: str, limit: int = 20) -> pd.DataFrame:
    """Get query execution activity by user.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Number of users to return

    Returns:
        DataFrame with user query activity
    """
    sql = f"""
        SELECT
            executed_by as user,
            COUNT(*) as query_count,
            AVG(duration_ms) as avg_query_duration_ms,
            SUM(rows_produced) as total_rows_produced
        FROM system.query.history
        WHERE start_time BETWEEN '{start_date}' AND '{end_date}'
        AND executed_by IS NOT NULL
        GROUP BY executed_by
        ORDER BY query_count DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_workspace_usage_heatmap(start_date: str, end_date: str) -> pd.DataFrame:
    """Get workspace usage heatmap data.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with heatmap data
    """
    sql = f"""
        SELECT
            HOUR(event_time) as hour_of_day,
            DAYOFWEEK(event_time) as day_of_week,
            COUNT(DISTINCT user_identity) as unique_users,
            COUNT(*) as total_events
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY HOUR(event_time), DAYOFWEEK(event_time)
        ORDER BY day_of_week, hour_of_day
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_user_session_duration(start_date: str, end_date: str) -> pd.DataFrame:
    """Estimate user session durations.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with session duration estimates
    """
    sql = f"""
        WITH user_sessions AS (
            SELECT
                user_identity,
                DATE(event_time) as session_date,
                MIN(event_time) as session_start,
                MAX(event_time) as session_end,
                COUNT(*) as events_in_session
            FROM system.access.audit
            WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
            AND user_identity IS NOT NULL
            GROUP BY user_identity, DATE(event_time)
        )
        SELECT
            user_identity,
            COUNT(*) as session_count,
            AVG(UNIX_TIMESTAMP(session_end) - UNIX_TIMESTAMP(session_start)) / 60 as avg_session_minutes,
            AVG(events_in_session) as avg_events_per_session
        FROM user_sessions
        GROUP BY user_identity
        ORDER BY session_count DESC
        LIMIT 50
    """

    return execute_query(sql)
