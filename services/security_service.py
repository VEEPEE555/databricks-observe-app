"""Security and compliance monitoring service for Databricks.

Provides methods to track and analyze security events including:
- Authentication failures
- Audit trail analysis
- Permission changes
- Suspicious activity detection
"""

from typing import Dict
import pandas as pd
import streamlit as st

from clients.sql_client import execute_query


@st.cache_data(ttl=300)
def get_security_summary(start_date: str, end_date: str) -> Dict:
    """Get high-level security summary.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        Dictionary with security metrics
    """
    sql = f"""
        SELECT
            COUNT(*) as total_audit_events,
            COUNT(DISTINCT user_identity) as unique_users,
            COUNT(CASE WHEN response LIKE '%403%' OR response LIKE '%401%' THEN 1 END) as auth_failures,
            COUNT(CASE WHEN action_name LIKE '%permission%' OR action_name LIKE '%grant%' THEN 1 END) as permission_changes
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
    """

    df = execute_query(sql)

    if df.empty:
        return {
            "total_audit_events": 0,
            "unique_users": 0,
            "auth_failures": 0,
            "permission_changes": 0
        }

    row = df.iloc[0]

    return {
        "total_audit_events": int(row["total_audit_events"]) if pd.notna(row["total_audit_events"]) else 0,
        "unique_users": int(row["unique_users"]) if pd.notna(row["unique_users"]) else 0,
        "auth_failures": int(row["auth_failures"]) if pd.notna(row["auth_failures"]) else 0,
        "permission_changes": int(row["permission_changes"]) if pd.notna(row["permission_changes"]) else 0
    }


@st.cache_data(ttl=300)
def get_authentication_failures(start_date: str, end_date: str, limit: int = 100) -> pd.DataFrame:
    """Get authentication failure events.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of events to return

    Returns:
        DataFrame with authentication failures
    """
    sql = f"""
        SELECT
            event_time,
            user_identity,
            action_name,
            response,
            request_id
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND (response LIKE '%403%' OR response LIKE '%401%' OR response LIKE '%unauthorized%')
        ORDER BY event_time DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_permission_changes(start_date: str, end_date: str, limit: int = 100) -> pd.DataFrame:
    """Track permission and access control changes.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of events to return

    Returns:
        DataFrame with permission changes
    """
    sql = f"""
        SELECT
            event_time,
            user_identity,
            action_name,
            request_id
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND (
            action_name LIKE '%permission%'
            OR action_name LIKE '%grant%'
            OR action_name LIKE '%revoke%'
            OR action_name LIKE '%acl%'
        )
        ORDER BY event_time DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_audit_event_trends(start_date: str, end_date: str) -> pd.DataFrame:
    """Get audit event trends over time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with daily audit event counts
    """
    sql = f"""
        SELECT
            DATE(event_time) as event_date,
            COUNT(*) as total_events,
            COUNT(DISTINCT user_identity) as unique_users,
            COUNT(CASE WHEN response LIKE '%403%' OR response LIKE '%401%' THEN 1 END) as auth_failures
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY DATE(event_time)
        ORDER BY event_date
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_sensitive_actions(start_date: str, end_date: str, limit: int = 100) -> pd.DataFrame:
    """Track sensitive administrative actions.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of events to return

    Returns:
        DataFrame with sensitive actions
    """
    sql = f"""
        SELECT
            event_time,
            user_identity,
            action_name,
            request_id
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND (
            action_name LIKE '%delete%'
            OR action_name LIKE '%drop%'
            OR action_name LIKE '%terminate%'
            OR action_name LIKE '%admin%'
        )
        ORDER BY event_time DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_action_type_breakdown(start_date: str, end_date: str) -> pd.DataFrame:
    """Get breakdown of audit actions.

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
def get_users_with_most_failures(start_date: str, end_date: str, limit: int = 20) -> pd.DataFrame:
    """Identify users with most authentication failures.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Number of users to return

    Returns:
        DataFrame with users and their failure counts
    """
    sql = f"""
        SELECT
            user_identity,
            COUNT(*) as failure_count,
            MIN(event_time) as first_failure,
            MAX(event_time) as last_failure
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND (response LIKE '%403%' OR response LIKE '%401%')
        AND user_identity IS NOT NULL
        GROUP BY user_identity
        ORDER BY failure_count DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def detect_unusual_activity(start_date: str, end_date: str) -> pd.DataFrame:
    """Detect unusual activity patterns (high frequency events).

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with unusual activity
    """
    sql = f"""
        WITH hourly_activity AS (
            SELECT
                user_identity,
                DATE_TRUNC('HOUR', event_time) as hour_bucket,
                COUNT(*) as events_per_hour
            FROM system.access.audit
            WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
            AND user_identity IS NOT NULL
            GROUP BY user_identity, DATE_TRUNC('HOUR', event_time)
        ),
        user_stats AS (
            SELECT
                user_identity,
                AVG(events_per_hour) as avg_events_per_hour,
                STDDEV(events_per_hour) as stddev_events
            FROM hourly_activity
            GROUP BY user_identity
        )
        SELECT
            ha.user_identity,
            ha.hour_bucket,
            ha.events_per_hour,
            us.avg_events_per_hour,
            (ha.events_per_hour - us.avg_events_per_hour) / NULLIF(us.stddev_events, 0) as z_score
        FROM hourly_activity ha
        JOIN user_stats us ON ha.user_identity = us.user_identity
        WHERE ABS((ha.events_per_hour - us.avg_events_per_hour) / NULLIF(us.stddev_events, 0)) > 3
        ORDER BY z_score DESC
        LIMIT 50
    """

    return execute_query(sql)


@st.cache_data(ttl=600)
def get_compliance_audit_trail(start_date: str, end_date: str, limit: int = 200) -> pd.DataFrame:
    """Get comprehensive audit trail for compliance.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of events to return

    Returns:
        DataFrame with audit trail
    """
    sql = f"""
        SELECT
            event_time,
            user_identity,
            action_name,
            request_id,
            response
        FROM system.access.audit
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY event_time DESC
        LIMIT {limit}
    """

    return execute_query(sql)
