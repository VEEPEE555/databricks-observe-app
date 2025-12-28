"""Databricks Workspace Client wrapper.

Provides a singleton wrapper around Databricks WorkspaceClient for REST API interactions.
"""

from typing import Dict, List, Optional
import streamlit as st
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.compute import ClusterDetails
from databricks.sdk.service.jobs import Job, Run
from databricks.sdk.service.sql import EndpointInfo

from config.settings import settings


@st.cache_resource
def get_workspace_client() -> WorkspaceClient:
    """Get or create a singleton Databricks WorkspaceClient.

    Returns:
        WorkspaceClient: Authenticated Databricks client

    Raises:
        Exception: If authentication fails
    """
    try:
        client = WorkspaceClient(
            host=settings.DATABRICKS_HOST,
            token=settings.DATABRICKS_TOKEN
        )
        return client
    except Exception as e:
        raise Exception(f"Failed to create Databricks WorkspaceClient: {str(e)}")


def test_connection() -> Dict[str, str]:
    """Test connection to Databricks workspace and return workspace info.

    Returns:
        Dictionary with connection status, user, and workspace info
    """
    try:
        client = get_workspace_client()
        current_user = client.current_user.me()

        return {
            "status": "success",
            "user": current_user.user_name or "Unknown",
            "workspace": settings.DATABRICKS_HOST,
            "message": f"Connected as {current_user.user_name}"
        }
    except Exception as e:
        return {
            "status": "error",
            "user": "",
            "workspace": settings.DATABRICKS_HOST,
            "message": f"Connection failed: {str(e)}"
        }


@st.cache_data(ttl=600)  # Cache for 10 minutes
def get_clusters() -> List[Dict]:
    """Get all clusters in the workspace.

    Returns:
        List of cluster dictionaries with basic info
    """
    try:
        client = get_workspace_client()
        clusters = list(client.clusters.list())

        return [
            {
                "cluster_id": cluster.cluster_id,
                "cluster_name": cluster.cluster_name,
                "state": cluster.state.value if cluster.state else "UNKNOWN",
                "creator": cluster.creator_user_name,
                "start_time": cluster.start_time,
            }
            for cluster in clusters
        ]
    except Exception as e:
        st.error(f"Failed to fetch clusters: {str(e)}")
        return []


@st.cache_data(ttl=600)  # Cache for 10 minutes
def get_jobs() -> List[Dict]:
    """Get all jobs in the workspace.

    Returns:
        List of job dictionaries with basic info
    """
    try:
        client = get_workspace_client()
        jobs = list(client.jobs.list())

        return [
            {
                "job_id": job.job_id,
                "job_name": job.settings.name if job.settings else "Unknown",
                "creator": job.creator_user_name,
                "created_time": job.created_time,
            }
            for job in jobs
        ]
    except Exception as e:
        st.error(f"Failed to fetch jobs: {str(e)}")
        return []


@st.cache_data(ttl=300)  # Cache for 5 minutes
def get_job_runs(job_id: Optional[str] = None, limit: int = 25) -> List[Dict]:
    """Get recent job runs.

    Args:
        job_id: Optional job ID to filter runs
        limit: Maximum number of runs to return

    Returns:
        List of job run dictionaries
    """
    try:
        client = get_workspace_client()

        if job_id:
            runs = list(client.jobs.list_runs(job_id=int(job_id), limit=limit))
        else:
            runs = list(client.jobs.list_runs(limit=limit))

        return [
            {
                "run_id": run.run_id,
                "job_id": run.job_id,
                "run_name": run.run_name,
                "state": run.state.life_cycle_state.value if run.state and run.state.life_cycle_state else "UNKNOWN",
                "result_state": run.state.result_state.value if run.state and run.state.result_state else None,
                "start_time": run.start_time,
                "end_time": run.end_time,
                "duration_ms": (run.end_time - run.start_time) if run.end_time and run.start_time else None,
            }
            for run in runs
        ]
    except Exception as e:
        st.error(f"Failed to fetch job runs: {str(e)}")
        return []


@st.cache_data(ttl=600)  # Cache for 10 minutes
def get_warehouses() -> List[Dict]:
    """Get all SQL warehouses in the workspace.

    Returns:
        List of warehouse dictionaries
    """
    try:
        client = get_workspace_client()
        warehouses = list(client.warehouses.list())

        return [
            {
                "warehouse_id": wh.id,
                "warehouse_name": wh.name,
                "state": wh.state.value if wh.state else "UNKNOWN",
                "cluster_size": wh.cluster_size,
                "num_clusters": wh.num_clusters,
            }
            for wh in warehouses
        ]
    except Exception as e:
        st.error(f"Failed to fetch warehouses: {str(e)}")
        return []


@st.cache_data(ttl=300)  # Cache for 5 minutes
def get_cluster_events(cluster_id: str, limit: int = 50) -> List[Dict]:
    """Get events for a specific cluster.

    Args:
        cluster_id: Cluster ID
        limit: Maximum number of events to return

    Returns:
        List of cluster event dictionaries
    """
    try:
        client = get_workspace_client()
        events = list(client.clusters.events(cluster_id=cluster_id, limit=limit))

        return [
            {
                "timestamp": event.timestamp,
                "type": event.type.value if event.type else "UNKNOWN",
                "details": event.details.as_dict() if event.details else {},
            }
            for event in events
        ]
    except Exception as e:
        st.error(f"Failed to fetch cluster events: {str(e)}")
        return []
