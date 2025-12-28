"""SQL client for querying Databricks system tables.

Provides methods to execute SQL queries against system tables using the
Databricks SQL Statement Execution API.
"""

from typing import Optional
import pandas as pd
import streamlit as st
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementState

from config.settings import settings
from clients.databricks_client import get_workspace_client


def execute_query(sql: str, timeout: str = "30s") -> pd.DataFrame:
    """Execute a SQL query and return results as a pandas DataFrame.

    Args:
        sql: SQL query string
        timeout: Query timeout (e.g., "30s", "5m")

    Returns:
        DataFrame with query results, empty if query fails
    """
    try:
        client = get_workspace_client()

        # Execute statement
        response = client.statement_execution.execute_statement(
            warehouse_id=settings.SQL_WAREHOUSE_ID,
            statement=sql,
            wait_timeout=timeout
        )

        # Check if execution succeeded
        if response.status.state != StatementState.SUCCEEDED:
            error_msg = response.status.error.message if response.status.error else "Unknown error"
            st.error(f"Query execution failed: {error_msg}")
            return pd.DataFrame()

        # Parse results into DataFrame
        if not response.result or not response.result.data_array:
            return pd.DataFrame()

        # Get column names
        columns = [col.name for col in response.manifest.schema.columns] if response.manifest and response.manifest.schema else []

        # Convert data to DataFrame
        df = pd.DataFrame(response.result.data_array, columns=columns)

        return df

    except Exception as e:
        st.error(f"Query execution error: {str(e)}")
        return pd.DataFrame()


@st.cache_data(ttl=300)  # Cache for 5 minutes
def get_billing_data(start_date: str, end_date: str) -> pd.DataFrame:
    """Query billing usage data from system.billing.usage.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with billing data
    """
    sql = f"""
        SELECT
            usage_date,
            sku_name,
            usage_quantity,
            usage_unit,
            workspace_id,
            cluster_id,
            usage_metadata
        FROM system.billing.usage
        WHERE usage_date BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY usage_date DESC
    """
    return execute_query(sql)


@st.cache_data(ttl=300)  # Cache for 5 minutes
def get_cluster_metrics(start_date: str, end_date: str, cluster_id: Optional[str] = None) -> pd.DataFrame:
    """Query cluster resource metrics from system.compute.node_timeline.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        cluster_id: Optional cluster ID to filter

    Returns:
        DataFrame with cluster metrics
    """
    cluster_filter = f"AND cluster_id = '{cluster_id}'" if cluster_id else ""

    sql = f"""
        SELECT
            timestamp,
            cluster_id,
            node_id,
            cpu_percent,
            memory_used_bytes,
            memory_total_bytes,
            node_type
        FROM system.compute.node_timeline
        WHERE timestamp BETWEEN '{start_date}' AND '{end_date}'
        {cluster_filter}
        ORDER BY timestamp DESC
        LIMIT 10000
    """
    return execute_query(sql)


@st.cache_data(ttl=600)  # Cache for 10 minutes
def get_job_run_timeline(start_date: str, end_date: str) -> pd.DataFrame:
    """Query job run timeline from system.lakeflow.job_run_timeline.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with job run timeline
    """
    sql = f"""
        SELECT
            period_start_time,
            run_id,
            task_key,
            cluster_id,
            state,
            duration_ms
        FROM system.lakeflow.job_run_timeline
        WHERE period_start_time BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY period_start_time DESC
        LIMIT 5000
    """
    return execute_query(sql)


@st.cache_data(ttl=600)  # Cache for 10 minutes
def get_audit_logs(start_date: str, end_date: str, limit: int = 1000) -> pd.DataFrame:
    """Query audit logs from system.access.audit.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of records to return

    Returns:
        DataFrame with audit logs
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


@st.cache_data(ttl=600)  # Cache for 10 minutes
def get_query_history(start_date: str, end_date: str, limit: int = 1000) -> pd.DataFrame:
    """Query query execution history from system.query.history.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of records to return

    Returns:
        DataFrame with query history
    """
    sql = f"""
        SELECT
            executed_by,
            start_time,
            end_time,
            query_text,
            warehouse_id,
            rows_produced,
            duration_ms
        FROM system.query.history
        WHERE start_time BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY start_time DESC
        LIMIT {limit}
    """
    return execute_query(sql)


@st.cache_data(ttl=600)  # Cache for 10 minutes
def get_clusters_info() -> pd.DataFrame:
    """Query cluster configurations from system.compute.clusters.

    Returns:
        DataFrame with cluster information
    """
    sql = """
        SELECT
            cluster_id,
            cluster_name,
            create_time,
            creator_user_name,
            driver_node_type,
            node_type_id,
            autoscale,
            state
        FROM system.compute.clusters
        ORDER BY create_time DESC
        LIMIT 1000
    """
    return execute_query(sql)


@st.cache_data(ttl=600)  # Cache for 10 minutes
def get_jobs_info() -> pd.DataFrame:
    """Query job definitions from system.lakeflow.jobs.

    Returns:
        DataFrame with job information
    """
    sql = """
        SELECT
            job_id,
            job_name,
            creator_user_name,
            created_time
        FROM system.lakeflow.jobs
        ORDER BY created_time DESC
        LIMIT 1000
    """
    return execute_query(sql)
