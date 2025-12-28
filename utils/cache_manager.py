"""Cache management utilities for Streamlit."""

import streamlit as st
from typing import Dict


def clear_all_caches() -> None:
    """Clear all Streamlit caches (data and resource)."""
    st.cache_data.clear()
    st.cache_resource.clear()


def get_cache_stats() -> Dict[str, int]:
    """Get statistics about cache usage.

    Returns:
        Dictionary with cache statistics (currently placeholder)
    """
    # Note: Streamlit doesn't provide direct cache statistics API
    # This is a placeholder for potential future functionality
    return {
        "data_cache_items": 0,  # Not available from Streamlit
        "resource_cache_items": 0,  # Not available from Streamlit
        "status": "Caches are active"
    }


def with_cache_bypass(func):
    """Decorator to bypass cache for specific function calls.

    Usage:
        @with_cache_bypass
        def my_function():
            # This will bypass any @st.cache_data decorators
            pass
    """
    def wrapper(*args, **kwargs):
        # Clear cache before calling function
        st.cache_data.clear()
        result = func(*args, **kwargs)
        return result
    return wrapper
