"""Delta Lake operations monitoring service.

Provides methods to track and analyze Delta Lake operations including:
- Read/write throughput
- OPTIMIZE and VACUUM operations
- File count and size monitoring
- Table version history
- Merge/update/delete operations
"""

from typing import Dict
import pandas as pd
import streamlit as st

from clients.sql_client import execute_query


@st.cache_data(ttl=300)
def get_delta_operations_summary(start_date: str, end_date: str) -> Dict:
    """Get high-level Delta operations summary.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        Dictionary with Delta operations metrics
    """
    sql = f"""
        SELECT
            COUNT(DISTINCT table_name) as active_tables,
            SUM(CASE WHEN operation_type LIKE '%READ%' THEN 1 ELSE 0 END) as read_operations,
            SUM(CASE WHEN operation_type LIKE '%WRITE%' THEN 1 ELSE 0 END) as write_operations,
            SUM(bytes_read) as total_bytes_read,
            SUM(bytes_written) as total_bytes_written
        FROM system.access.table_lineage
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
    """

    df = execute_query(sql)

    if df.empty:
        return {
            "active_tables": 0,
            "read_operations": 0,
            "write_operations": 0,
            "total_bytes_read": 0,
            "total_bytes_written": 0
        }

    row = df.iloc[0]

    return {
        "active_tables": int(row["active_tables"]) if pd.notna(row["active_tables"]) else 0,
        "read_operations": int(row["read_operations"]) if pd.notna(row["read_operations"]) else 0,
        "write_operations": int(row["write_operations"]) if pd.notna(row["write_operations"]) else 0,
        "total_bytes_read": int(row["total_bytes_read"]) if pd.notna(row["total_bytes_read"]) else 0,
        "total_bytes_written": int(row["total_bytes_written"]) if pd.notna(row["total_bytes_written"]) else 0
    }


@st.cache_data(ttl=300)
def get_table_read_write_stats(start_date: str, end_date: str, limit: int = 50) -> pd.DataFrame:
    """Get read/write statistics per table.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Maximum number of tables to return

    Returns:
        DataFrame with per-table read/write stats
    """
    sql = f"""
        SELECT
            table_name,
            COUNT(*) as total_operations,
            SUM(CASE WHEN operation_type LIKE '%READ%' THEN 1 ELSE 0 END) as read_count,
            SUM(CASE WHEN operation_type LIKE '%WRITE%' THEN 1 ELSE 0 END) as write_count,
            SUM(bytes_read) as total_bytes_read,
            SUM(bytes_written) as total_bytes_written,
            MAX(event_time) as last_access_time
        FROM system.access.table_lineage
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND table_name IS NOT NULL
        GROUP BY table_name
        ORDER BY total_operations DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_read_write_throughput(start_date: str, end_date: str) -> pd.DataFrame:
    """Get read/write throughput trends over time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with throughput trends
    """
    sql = f"""
        SELECT
            DATE(event_time) as operation_date,
            SUM(bytes_read) as total_bytes_read,
            SUM(bytes_written) as total_bytes_written,
            COUNT(DISTINCT table_name) as tables_accessed
        FROM system.access.table_lineage
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY DATE(event_time)
        ORDER BY operation_date
    """

    return execute_query(sql)


@st.cache_data(ttl=600)
def get_optimize_vacuum_operations(start_date: str, end_date: str) -> pd.DataFrame:
    """Track OPTIMIZE and VACUUM operations from query history.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with OPTIMIZE/VACUUM operations
    """
    sql = f"""
        SELECT
            DATE(start_time) as operation_date,
            CASE
                WHEN UPPER(query_text) LIKE '%OPTIMIZE%' THEN 'OPTIMIZE'
                WHEN UPPER(query_text) LIKE '%VACUUM%' THEN 'VACUUM'
                ELSE 'OTHER'
            END as operation_type,
            COUNT(*) as operation_count,
            AVG(duration_ms) as avg_duration_ms,
            SUM(rows_produced) as total_rows_affected
        FROM system.query.history
        WHERE start_time BETWEEN '{start_date}' AND '{end_date}'
        AND (UPPER(query_text) LIKE '%OPTIMIZE%' OR UPPER(query_text) LIKE '%VACUUM%')
        GROUP BY DATE(start_time), operation_type
        ORDER BY operation_date DESC
        LIMIT 200
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_most_active_tables(start_date: str, end_date: str, limit: int = 20) -> pd.DataFrame:
    """Identify most active Delta tables.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Number of tables to return

    Returns:
        DataFrame with most active tables
    """
    sql = f"""
        SELECT
            table_name,
            COUNT(*) as total_operations,
            COUNT(DISTINCT event_time::date) as active_days,
            SUM(bytes_read + bytes_written) as total_bytes,
            MAX(event_time) as last_access_time
        FROM system.access.table_lineage
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND table_name IS NOT NULL
        GROUP BY table_name
        ORDER BY total_operations DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_table_operation_types(start_date: str, end_date: str) -> pd.DataFrame:
    """Breakdown of Delta operation types.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with operation type breakdown
    """
    sql = f"""
        SELECT
            operation_type,
            COUNT(*) as operation_count,
            COUNT(DISTINCT table_name) as tables_affected,
            SUM(bytes_read + bytes_written) as total_bytes
        FROM system.access.table_lineage
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND operation_type IS NOT NULL
        GROUP BY operation_type
        ORDER BY operation_count DESC
    """

    return execute_query(sql)


@st.cache_data(ttl=600)
def get_merge_update_delete_stats(start_date: str, end_date: str) -> pd.DataFrame:
    """Track MERGE, UPDATE, DELETE operations from query history.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with DML operation statistics
    """
    sql = f"""
        SELECT
            DATE(start_time) as operation_date,
            CASE
                WHEN UPPER(query_text) LIKE '%MERGE%' THEN 'MERGE'
                WHEN UPPER(query_text) LIKE '%UPDATE%' THEN 'UPDATE'
                WHEN UPPER(query_text) LIKE '%DELETE%' THEN 'DELETE'
                ELSE 'OTHER'
            END as operation_type,
            COUNT(*) as operation_count,
            AVG(duration_ms) as avg_duration_ms,
            SUM(rows_produced) as total_rows_affected
        FROM system.query.history
        WHERE start_time BETWEEN '{start_date}' AND '{end_date}'
        AND (
            UPPER(query_text) LIKE '%MERGE%'
            OR UPPER(query_text) LIKE '%UPDATE%'
            OR UPPER(query_text) LIKE '%DELETE%'
        )
        GROUP BY DATE(start_time), operation_type
        ORDER BY operation_date DESC
        LIMIT 200
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_table_size_trends(start_date: str, end_date: str) -> pd.DataFrame:
    """Track table size growth over time.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with table size trends
    """
    sql = f"""
        SELECT
            DATE(event_time) as operation_date,
            table_name,
            SUM(bytes_written) as bytes_written_daily,
            COUNT(*) as write_operations
        FROM system.access.table_lineage
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND bytes_written > 0
        GROUP BY DATE(event_time), table_name
        ORDER BY operation_date DESC, bytes_written_daily DESC
        LIMIT 500
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_read_heavy_tables(start_date: str, end_date: str, limit: int = 20) -> pd.DataFrame:
    """Identify read-heavy tables (candidates for caching).

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Number of tables to return

    Returns:
        DataFrame with read-heavy tables
    """
    sql = f"""
        WITH table_stats AS (
            SELECT
                table_name,
                SUM(CASE WHEN operation_type LIKE '%READ%' THEN 1 ELSE 0 END) as read_count,
                SUM(CASE WHEN operation_type LIKE '%WRITE%' THEN 1 ELSE 0 END) as write_count,
                SUM(bytes_read) as total_bytes_read
            FROM system.access.table_lineage
            WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
            AND table_name IS NOT NULL
            GROUP BY table_name
        )
        SELECT
            table_name,
            read_count,
            write_count,
            total_bytes_read,
            CASE
                WHEN write_count > 0 THEN read_count * 1.0 / write_count
                ELSE read_count
            END as read_write_ratio
        FROM table_stats
        WHERE read_count > 0
        ORDER BY read_count DESC, read_write_ratio DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=300)
def get_write_heavy_tables(start_date: str, end_date: str, limit: int = 20) -> pd.DataFrame:
    """Identify write-heavy tables (candidates for optimization).

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        limit: Number of tables to return

    Returns:
        DataFrame with write-heavy tables
    """
    sql = f"""
        SELECT
            table_name,
            COUNT(*) as write_count,
            SUM(bytes_written) as total_bytes_written,
            AVG(bytes_written) as avg_bytes_per_write,
            COUNT(DISTINCT event_time::date) as active_days
        FROM system.access.table_lineage
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        AND operation_type LIKE '%WRITE%'
        AND table_name IS NOT NULL
        GROUP BY table_name
        ORDER BY write_count DESC
        LIMIT {limit}
    """

    return execute_query(sql)


@st.cache_data(ttl=600)
def get_table_access_patterns(start_date: str, end_date: str) -> pd.DataFrame:
    """Analyze table access patterns by hour.

    Args:
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format

    Returns:
        DataFrame with hourly access patterns
    """
    sql = f"""
        SELECT
            HOUR(event_time) as hour_of_day,
            COUNT(*) as total_operations,
            SUM(CASE WHEN operation_type LIKE '%READ%' THEN 1 ELSE 0 END) as read_operations,
            SUM(CASE WHEN operation_type LIKE '%WRITE%' THEN 1 ELSE 0 END) as write_operations
        FROM system.access.table_lineage
        WHERE event_time BETWEEN '{start_date}' AND '{end_date}'
        GROUP BY HOUR(event_time)
        ORDER BY hour_of_day
    """

    return execute_query(sql)
