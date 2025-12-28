1
"""Configuration settings for Databricks Observability App.

Loads and validates environment variables from .env file.
"""

import os
from typing import Optional
from dotenv import load_dotenv


class Settings:
    """Application settings loaded from environment variables."""

    def __init__(self):
        """Initialize settings by loading environment variables."""
        # Load .env file if it exists
        load_dotenv()

        # Required settings
        self.DATABRICKS_HOST = self._get_required_env("DATABRICKS_HOST")
        self.DATABRICKS_TOKEN = self._get_required_env("DATABRICKS_TOKEN")
        self.SQL_WAREHOUSE_ID = self._get_required_env("SQL_WAREHOUSE_ID")

        # Optional settings with defaults
        self.DATABRICKS_ACCOUNT_ID = os.getenv("DATABRICKS_ACCOUNT_ID")
        self.APP_TITLE = os.getenv("APP_TITLE", "Databricks Observability Dashboard")
        self.DEFAULT_TIME_RANGE_DAYS = int(os.getenv("DEFAULT_TIME_RANGE_DAYS", "30"))
        self.CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "300"))

    def _get_required_env(self, key: str) -> str:
        """Get required environment variable or raise error.

        Args:
            key: Environment variable name

        Returns:
            Environment variable value

        Raises:
            ValueError: If environment variable is not set
        """
        value = os.getenv(key)
        if not value:
            raise ValueError(
                f"Missing required environment variable: {key}\n"
                f"Please create a .env file from .env.template and fill in your credentials."
            )
        return value

    def validate(self) -> dict:
        """Validate configuration settings.

        Returns:
            Dictionary with validation status and message
        """
        issues = []

        # Validate DATABRICKS_HOST format
        if not self.DATABRICKS_HOST.startswith("https://"):
            issues.append("DATABRICKS_HOST must start with 'https://'")

        # Validate DATABRICKS_TOKEN format (basic check)
        if not self.DATABRICKS_TOKEN.startswith("dapi"):
            issues.append("DATABRICKS_TOKEN should start with 'dapi'")

        # Validate SQL_WAREHOUSE_ID is not empty
        if not self.SQL_WAREHOUSE_ID or len(self.SQL_WAREHOUSE_ID) < 5:
            issues.append("SQL_WAREHOUSE_ID appears to be invalid")

        if issues:
            return {
                "valid": False,
                "message": "Configuration validation failed:\n" + "\n".join(f"- {issue}" for issue in issues)
            }

        return {
            "valid": True,
            "message": "Configuration is valid"
        }

    def __repr__(self) -> str:
        """Return string representation with masked credentials."""
        return (
            f"Settings(\n"
            f"  DATABRICKS_HOST={self.DATABRICKS_HOST}\n"
            f"  DATABRICKS_TOKEN=***{self.DATABRICKS_TOKEN[-4:] if self.DATABRICKS_TOKEN else 'None'}\n"
            f"  SQL_WAREHOUSE_ID={self.SQL_WAREHOUSE_ID}\n"
            f"  APP_TITLE={self.APP_TITLE}\n"
            f"  DEFAULT_TIME_RANGE_DAYS={self.DEFAULT_TIME_RANGE_DAYS}\n"
            f"  CACHE_TTL_SECONDS={self.CACHE_TTL_SECONDS}\n"
            f")"
        )


# Global settings instance
settings = Settings()
