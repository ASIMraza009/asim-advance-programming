"""
Configuration module for MedData Pipeline.

This module provides centralized configuration management using dataclasses
for type safety and easy modification of application settings.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

# Try to load environment variables from .env file
try:
    from dotenv import load_dotenv
    env_file = Path(__file__).parent.parent / ".env"
    if env_file.exists():
        load_dotenv(env_file)
except ImportError:
    # dotenv not installed, continue with system env vars only
    pass


@dataclass
class FTPConfig:
    """Configuration for FTP connection settings."""

    host: str = field(default_factory=lambda: os.getenv(
        "FTP_HOST", "localhost"))
    port: int = field(default_factory=lambda: int(os.getenv("FTP_PORT", "21")))
    username: str = field(
        default_factory=lambda: os.getenv("FTP_USER", "anonymous"))
    password: str = field(default_factory=lambda: os.getenv("FTP_PASS", ""))
    remote_directory: str = "/"
    timeout: int = 30
    passive_mode: bool = True
    use_ssl: bool = field(default_factory=lambda: os.getenv(
        "FTP_SSL", "false").lower() == "true")


@dataclass
class PathConfig:
    """Configuration for file system paths."""

    base_dir: Path = field(
        default_factory=lambda: Path(__file__).parent.parent)
    data_dir: Path = field(init=False)
    incoming_dir: Path = field(init=False)
    archive_dir: Path = field(init=False)
    rejected_dir: Path = field(init=False)
    logs_dir: Path = field(init=False)
    database_path: Path = field(init=False)

    def __post_init__(self):
        """Initialize derived paths after base_dir is set."""
        self.data_dir = self.base_dir / "data"
        self.incoming_dir = self.data_dir / "incoming"
        self.archive_dir = self.data_dir / "archive"
        self.rejected_dir = self.data_dir / "rejected"
        self.logs_dir = self.base_dir / "logs"
        self.database_path = self.data_dir / "meddata.db"

    def ensure_directories(self) -> None:
        """Create all necessary directories if they don't exist."""
        directories = [
            self.data_dir,
            self.incoming_dir,
            self.archive_dir,
            self.rejected_dir,
            self.logs_dir,
        ]
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)


@dataclass
class ValidationConfig:
    """Configuration for CSV validation rules."""

    # Expected column headers
    expected_headers: List[str] = field(default_factory=lambda: [
        "batch_id", "timestamp",
        "reading1", "reading2", "reading3", "reading4", "reading5",
        "reading6", "reading7", "reading8", "reading9", "reading10"
    ])

    # Filename pattern (without anchors for flexibility)
    filename_pattern: str = r"^MED_DATA_(\d{14})\.csv$"

    # Reading value constraints
    min_reading_value: float = 0.0
    max_reading_value: float = 10.0  # exclusive: value must be < 10.0
    max_decimal_places: int = 3

    # Reading column indices (0-based)
    reading_start_index: int = 2
    reading_end_index: int = 12  # exclusive


@dataclass
class LoggingConfig:
    """Configuration for error logging."""

    # External UUID API endpoint
    uuid_api_url: str = "https://www.uuidtools.com/api/generate/v1"
    uuid_api_timeout: int = 5

    # Whether to use external GUID API (can be disabled for offline mode)
    use_external_guid: bool = True

    # Error log file format
    error_log_filename: str = "errors.jsonl"


@dataclass
class AppConfig:
    """Main application configuration combining all sub-configurations."""

    ftp: FTPConfig = field(default_factory=FTPConfig)
    paths: PathConfig = field(default_factory=PathConfig)
    validation: ValidationConfig = field(default_factory=ValidationConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    def __post_init__(self):
        """Ensure all directories exist after initialization."""
        self.paths.ensure_directories()


# Global configuration instance (can be overridden for testing)
_config: AppConfig = None


def get_config() -> AppConfig:
    """
    Get the global application configuration.

    Returns:
        AppConfig: The application configuration instance.
    """
    global _config
    if _config is None:
        _config = AppConfig()
    return _config


def set_config(config: AppConfig) -> None:
    """
    Set a custom configuration (useful for testing).

    Args:
        config: The configuration to use.
    """
    global _config
    _config = config


def reset_config() -> None:
    """Reset the configuration to default (useful for testing)."""
    global _config
    _config = None
