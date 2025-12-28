"""Data processing utilities for transforming and aggregating data."""

from typing import List, Optional
import pandas as pd
import numpy as np


def aggregate_by_time(
    df: pd.DataFrame,
    time_column: str,
    value_column: str,
    granularity: str = "D",
    agg_func: str = "sum"
) -> pd.DataFrame:
    """Aggregate data by time periods.

    Args:
        df: Input DataFrame
        time_column: Name of the timestamp column
        value_column: Name of the value column to aggregate
        granularity: Pandas time frequency ('D'=day, 'H'=hour, 'W'=week, 'M'=month)
        agg_func: Aggregation function ('sum', 'mean', 'count', 'max', 'min')

    Returns:
        Aggregated DataFrame with time index
    """
    if df.empty:
        return df

    # Convert to datetime if not already
    df[time_column] = pd.to_datetime(df[time_column])

    # Set time column as index and aggregate
    df_indexed = df.set_index(time_column)
    aggregated = df_indexed[value_column].resample(granularity).agg(agg_func)

    return aggregated.reset_index()


def calculate_percentiles(
    df: pd.DataFrame,
    value_column: str,
    percentiles: List[int] = [50, 75, 90, 95, 99]
) -> dict:
    """Calculate percentiles for a numeric column.

    Args:
        df: Input DataFrame
        value_column: Name of the column to calculate percentiles for
        percentiles: List of percentile values (0-100)

    Returns:
        Dictionary with percentile values
    """
    if df.empty or value_column not in df.columns:
        return {f"p{p}": 0 for p in percentiles}

    result = {}
    for p in percentiles:
        result[f"p{p}"] = df[value_column].quantile(p / 100.0)

    return result


def filter_dataframe(
    df: pd.DataFrame,
    filters: dict
) -> pd.DataFrame:
    """Filter DataFrame based on column conditions.

    Args:
        df: Input DataFrame
        filters: Dictionary of column_name: value or column_name: (operator, value)
                 Examples:
                 - {'cluster_id': 'abc123'} - exact match
                 - {'duration_ms': ('>', 1000)} - greater than
                 - {'state': ('in', ['RUNNING', 'PENDING'])} - in list

    Returns:
        Filtered DataFrame
    """
    if df.empty:
        return df

    filtered_df = df.copy()

    for column, condition in filters.items():
        if column not in filtered_df.columns:
            continue

        if isinstance(condition, tuple):
            operator, value = condition

            if operator == '>':
                filtered_df = filtered_df[filtered_df[column] > value]
            elif operator == '>=':
                filtered_df = filtered_df[filtered_df[column] >= value]
            elif operator == '<':
                filtered_df = filtered_df[filtered_df[column] < value]
            elif operator == '<=':
                filtered_df = filtered_df[filtered_df[column] <= value]
            elif operator == '==':
                filtered_df = filtered_df[filtered_df[column] == value]
            elif operator == '!=':
                filtered_df = filtered_df[filtered_df[column] != value]
            elif operator == 'in':
                filtered_df = filtered_df[filtered_df[column].isin(value)]
            elif operator == 'not in':
                filtered_df = filtered_df[~filtered_df[column].isin(value)]
        else:
            # Direct equality match
            filtered_df = filtered_df[filtered_df[column] == condition]

    return filtered_df


def calculate_duration_stats(df: pd.DataFrame, duration_column: str) -> dict:
    """Calculate duration statistics.

    Args:
        df: Input DataFrame
        duration_column: Name of the duration column (in milliseconds)

    Returns:
        Dictionary with min, max, mean, median duration in seconds
    """
    if df.empty or duration_column not in df.columns:
        return {
            "min_seconds": 0,
            "max_seconds": 0,
            "mean_seconds": 0,
            "median_seconds": 0
        }

    durations_sec = df[duration_column] / 1000.0

    return {
        "min_seconds": durations_sec.min(),
        "max_seconds": durations_sec.max(),
        "mean_seconds": durations_sec.mean(),
        "median_seconds": durations_sec.median()
    }


def calculate_success_rate(df: pd.DataFrame, state_column: str, success_values: List[str]) -> float:
    """Calculate success rate based on state values.

    Args:
        df: Input DataFrame
        state_column: Name of the state/status column
        success_values: List of values that indicate success (e.g., ['SUCCESS', 'SUCCEEDED'])

    Returns:
        Success rate as a percentage (0-100)
    """
    if df.empty or state_column not in df.columns:
        return 0.0

    total = len(df)
    successful = len(df[df[state_column].isin(success_values)])

    return (successful / total * 100) if total > 0 else 0.0


def identify_outliers(
    df: pd.DataFrame,
    value_column: str,
    method: str = "iqr",
    threshold: float = 1.5
) -> pd.DataFrame:
    """Identify outliers in a numeric column.

    Args:
        df: Input DataFrame
        value_column: Name of the column to check for outliers
        method: Method to use ('iqr' or 'zscore')
        threshold: Threshold for outlier detection (1.5 for IQR, 3 for z-score)

    Returns:
        DataFrame containing only outlier rows
    """
    if df.empty or value_column not in df.columns:
        return pd.DataFrame()

    if method == "iqr":
        Q1 = df[value_column].quantile(0.25)
        Q3 = df[value_column].quantile(0.75)
        IQR = Q3 - Q1
        lower_bound = Q1 - threshold * IQR
        upper_bound = Q3 + threshold * IQR

        outliers = df[(df[value_column] < lower_bound) | (df[value_column] > upper_bound)]

    elif method == "zscore":
        mean = df[value_column].mean()
        std = df[value_column].std()
        z_scores = np.abs((df[value_column] - mean) / std)
        outliers = df[z_scores > threshold]

    else:
        raise ValueError(f"Unknown method: {method}")

    return outliers
