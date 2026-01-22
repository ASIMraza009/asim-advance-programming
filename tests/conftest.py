"""
Pytest fixtures for MedData Pipeline tests.

This module provides shared fixtures for all test modules.
"""

import shutil
import sys
from pathlib import Path

import pytest

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import AppConfig, PathConfig, reset_config, set_config
from src.error_logger import ErrorLogger
from tools.generate_samples import SampleGenerator


@pytest.fixture(scope="function")
def temp_paths(tmp_path):
    """Create a temporary path configuration for testing."""
    paths = PathConfig(base_dir=tmp_path)
    paths.ensure_directories()
    return paths


@pytest.fixture(scope="function")
def test_config(temp_paths):
    """Create a test configuration with temporary paths."""
    config = AppConfig()
    config.paths = temp_paths
    config.logging.use_external_guid = False  # Don't call external API in tests
    set_config(config)
    yield config
    reset_config()


@pytest.fixture(scope="function")
def sample_generator():
    """Create a sample generator with fixed seed for reproducibility."""
    return SampleGenerator(seed=42)


@pytest.fixture(scope="function")
def valid_csv(tmp_path, sample_generator):
    """Create a valid CSV file for testing."""
    file_path = tmp_path / "MED_DATA_20230603140104.csv"
    sample_generator.generate_valid(file_path, num_rows=5)
    return file_path


@pytest.fixture(scope="function")
def empty_csv(tmp_path, sample_generator):
    """Create an empty (zero-byte) CSV file for testing."""
    file_path = tmp_path / "MED_DATA_20230603140105.csv"
    sample_generator.generate_empty(file_path)
    return file_path


@pytest.fixture(scope="function")
def duplicate_batch_csv(tmp_path, sample_generator):
    """Create a CSV file with duplicate batch IDs."""
    file_path = tmp_path / "MED_DATA_20230603140106.csv"
    sample_generator.generate_duplicate_batch_ids(file_path)
    return file_path


@pytest.fixture(scope="function")
def invalid_readings_csv(tmp_path, sample_generator):
    """Create a CSV file with invalid readings."""
    file_path = tmp_path / "MED_DATA_20230603140107.csv"
    sample_generator.generate_invalid_readings(file_path)
    return file_path


@pytest.fixture(scope="function")
def bad_header_csv(tmp_path, sample_generator):
    """Create a CSV file with invalid headers."""
    file_path = tmp_path / "MED_DATA_20230603140108.csv"
    sample_generator.generate_bad_header(file_path)
    return file_path


@pytest.fixture(scope="function")
def wrong_columns_csv(tmp_path, sample_generator):
    """Create a CSV file with wrong column counts."""
    file_path = tmp_path / "MED_DATA_20230603140109.csv"
    sample_generator.generate_wrong_columns(file_path)
    return file_path


@pytest.fixture(scope="function")
def bad_filename_csv(tmp_path, sample_generator):
    """Create a valid CSV file with an invalid filename."""
    file_path = tmp_path / "INVALID_FILENAME.csv"
    sample_generator.generate_valid(file_path, num_rows=3)
    return file_path


@pytest.fixture(autouse=True)
def reset_error_logger():
    """Reset the error logger singleton before each test."""
    ErrorLogger.reset_instance()
    yield
    ErrorLogger.reset_instance()
