"""
Tests for the error logger module.

This module contains tests for the singleton error logger.
"""

from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from src.error_logger import ErrorLogger, log_error
from src.config import LoggingConfig


class TestErrorLogger:
    """Tests for ErrorLogger class."""
    
    @pytest.fixture
    def logger(self, test_config):
        """Create an error logger instance."""
        return ErrorLogger.get_instance()
    
    def test_singleton_pattern(self, test_config):
        """Test that ErrorLogger is a singleton."""
        logger1 = ErrorLogger.get_instance()
        logger2 = ErrorLogger.get_instance()
        
        assert logger1 is logger2
    
    def test_log_error_returns_guid(self, logger, tmp_path):
        """Test that logging an error returns a GUID."""
        test_file = tmp_path / "test.csv"
        test_file.write_text("test content")
        
        guid = logger.log_error(test_file, ["Test error"])
        
        assert guid is not None
        assert len(guid) > 0
    
    def test_log_error_local_guid(self, logger, tmp_path):
        """Test GUID generation without external API."""
        test_file = tmp_path / "test.csv"
        test_file.write_text("test content")
        
        guid = logger.log_error(test_file, ["Test error"], use_external_guid=False)
        
        # Should be a UUID format
        assert "-" in guid
        assert len(guid) == 36  # Standard UUID length
    
    @patch("src.error_logger.requests.get")
    def test_log_error_external_guid(self, mock_get, test_config, tmp_path):
        """Test GUID generation with external API."""
        # Mock successful API response
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = ["external-uuid-12345"]
        mock_get.return_value = mock_response
        
        ErrorLogger.reset_instance()
        test_config.logging.use_external_guid = True
        logger = ErrorLogger.get_instance(test_config.logging)
        
        test_file = tmp_path / "test.csv"
        test_file.write_text("test content")
        
        guid = logger.log_error(test_file, ["Test error"], use_external_guid=True)
        
        assert guid == "external-uuid-12345"
        mock_get.assert_called_once()
    
    @patch("src.error_logger.requests.get")
    def test_log_error_external_api_failure(self, mock_get, test_config, tmp_path):
        """Test fallback to local GUID when API fails."""
        import requests
        # Mock API failure with a requests exception
        mock_get.side_effect = requests.RequestException("Connection failed")
        
        ErrorLogger.reset_instance()
        logger = ErrorLogger.get_instance(test_config.logging)
        
        test_file = tmp_path / "test.csv"
        test_file.write_text("test content")
        
        guid = logger.log_error(test_file, ["Test error"], use_external_guid=True)
        
        # Should fall back to local UUID
        assert guid is not None
        assert "-" in guid  # UUID format
    
    def test_log_error_writes_to_file(self, logger, tmp_path, test_config):
        """Test that errors are written to JSONL file."""
        test_file = tmp_path / "test.csv"
        test_file.write_text("test content")
        
        logger.log_error(test_file, ["Error 1", "Error 2"])
        
        log_file = test_config.paths.logs_dir / "errors.jsonl"
        assert log_file.exists()
        
        content = log_file.read_text()
        assert "Error 1" in content
        assert "Error 2" in content
    
    def test_get_recent_errors(self, logger, tmp_path, test_config):
        """Test retrieving recent errors."""
        # Create some errors
        for i in range(5):
            test_file = tmp_path / f"test_{i}.csv"
            test_file.write_text(f"content {i}")
            logger.log_error(test_file, [f"Error {i}"])
        
        recent = logger.get_recent_errors(limit=3)
        
        assert len(recent) == 3
        # Most recent first
        assert "Error 4" in recent[0].errors
    
    def test_get_error_by_guid(self, logger, tmp_path):
        """Test finding an error by GUID."""
        test_file = tmp_path / "test.csv"
        test_file.write_text("test content")
        
        guid = logger.log_error(test_file, ["Test error"])
        
        found = logger.get_error_by_guid(guid)
        
        assert found is not None
        assert found.guid == guid
        assert "Test error" in found.errors
    
    def test_get_error_by_guid_not_found(self, logger):
        """Test searching for non-existent GUID."""
        found = logger.get_error_by_guid("nonexistent-guid")
        
        assert found is None
    
    def test_get_total_error_count(self, logger, tmp_path):
        """Test counting total errors."""
        initial_count = logger.get_total_error_count()
        
        for i in range(3):
            test_file = tmp_path / f"test_{i}.csv"
            test_file.write_text(f"content {i}")
            logger.log_error(test_file, [f"Error {i}"])
        
        assert logger.get_total_error_count() == initial_count + 3
    
    def test_clear_logs(self, logger, tmp_path, test_config):
        """Test clearing error logs."""
        test_file = tmp_path / "test.csv"
        test_file.write_text("test content")
        logger.log_error(test_file, ["Test error"])
        
        log_file = test_config.paths.logs_dir / "errors.jsonl"
        assert log_file.exists()
        
        logger.clear_logs()
        
        assert not log_file.exists()


class TestLogErrorConvenienceFunction:
    """Tests for the log_error convenience function."""
    
    def test_log_error_function(self, test_config, tmp_path):
        """Test the convenience function."""
        test_file = tmp_path / "test.csv"
        test_file.write_text("test content")
        
        guid = log_error(test_file, ["Test error"])
        
        assert guid is not None
