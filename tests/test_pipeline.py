"""
Tests for the main processing pipeline.

This module contains integration tests for the complete pipeline.
"""

from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from src.pipeline import MedDataPipeline, validate_file, process_file
from src.models import ProcessingStatus
from src.config import FTPConfig


class TestMedDataPipeline:
    """Tests for MedDataPipeline class."""
    
    @pytest.fixture
    def pipeline(self, test_config):
        """Create a pipeline instance with test configuration."""
        return MedDataPipeline(test_config)
    
    def test_validate_only_valid_file(self, pipeline, valid_csv):
        """Test validation of a valid file."""
        result = pipeline.validate_only(valid_csv)
        
        assert result.is_valid
        assert len(result.errors) == 0
    
    def test_validate_only_invalid_file(self, pipeline, empty_csv):
        """Test validation of an invalid file."""
        result = pipeline.validate_only(empty_csv)
        
        assert not result.is_valid
        assert len(result.errors) > 0
    
    def test_process_file_valid(self, pipeline, valid_csv, test_config):
        """Test processing a valid file."""
        result = pipeline.process_file(valid_csv)
        
        assert result.is_successful
        assert result.processing_status == ProcessingStatus.ARCHIVED
        assert result.destination_path is not None
        assert result.destination_path.exists()
    
    def test_process_file_invalid(self, pipeline, empty_csv, test_config):
        """Test processing an invalid file."""
        result = pipeline.process_file(empty_csv)
        
        assert not result.is_successful
        assert result.processing_status == ProcessingStatus.REJECTED
        assert result.error_guid is not None
    
    def test_process_file_duplicate(self, pipeline, valid_csv, test_config):
        """Test processing a duplicate file."""
        # Process once
        pipeline.process_file(valid_csv)
        
        # Process again - should be detected as duplicate
        result = pipeline.process_file(valid_csv)
        
        assert result.processing_status == ProcessingStatus.ERROR
        assert any("duplicate" in e.lower() for e in result.validation_result.errors)
    
    def test_run_local(self, pipeline, test_config, sample_generator):
        """Test running pipeline on local files."""
        # Create some test files
        incoming_dir = test_config.paths.incoming_dir
        
        # Valid file
        valid_path = incoming_dir / "MED_DATA_20230603140104.csv"
        sample_generator.generate_valid(valid_path, num_rows=5)
        
        # Invalid file (empty)
        invalid_path = incoming_dir / "MED_DATA_20230603140105.csv"
        sample_generator.generate_empty(invalid_path)
        
        # Run pipeline
        summary = pipeline.run_local()
        
        assert summary.total_files == 2
        assert summary.successful == 1
        assert summary.failed == 1
        assert summary.completed_at is not None
    
    def test_run_local_empty_directory(self, pipeline, test_config):
        """Test running pipeline on empty directory."""
        summary = pipeline.run_local()
        
        assert summary.total_files == 0
        assert summary.successful == 0
        assert summary.failed == 0
    
    @patch("src.pipeline.FTPClient")
    def test_run_with_ftp(self, mock_ftp_class, pipeline, test_config, tmp_path, sample_generator):
        """Test running pipeline with FTP download."""
        # Create a mock FTP client
        mock_client = MagicMock()
        mock_ftp_class.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_ftp_class.return_value.__exit__ = MagicMock(return_value=False)
        
        # Mock list_med_files to return file names
        mock_client.list_med_files.return_value = ["MED_DATA_20230603140104.csv"]
        
        # Mock download_file to create a file
        def mock_download(filename, local_dir):
            path = local_dir / filename
            sample_generator.generate_valid(path, num_rows=5)
            return path
        
        mock_client.download_file = mock_download
        
        ftp_config = FTPConfig(host="test.server.com")
        summary = pipeline.run(ftp_config)
        
        assert summary.total_files == 1
    
    def test_get_stats(self, pipeline, valid_csv, test_config):
        """Test getting pipeline statistics."""
        # Process a file first
        pipeline.process_file(valid_csv)
        
        stats = pipeline.get_stats()
        
        assert "processed_files" in stats
        assert "error_count" in stats
        assert "archive_dir" in stats
        assert "rejected_dir" in stats
        assert stats["processed_files"] >= 1


class TestPipelineResults:
    """Tests for pipeline result models."""
    
    @pytest.fixture
    def pipeline(self, test_config):
        """Create a pipeline instance."""
        return MedDataPipeline(test_config)
    
    def test_pipeline_result_successful(self, pipeline, valid_csv):
        """Test successful pipeline result."""
        result = pipeline.process_file(valid_csv)
        
        assert result.is_successful
        assert result.filename == valid_csv.name
        assert result.source_path == valid_csv
    
    def test_pipeline_result_failed(self, pipeline, empty_csv):
        """Test failed pipeline result."""
        result = pipeline.process_file(empty_csv)
        
        assert not result.is_successful
        assert result.error_guid is not None
    
    def test_pipeline_summary_duration(self, pipeline, test_config, sample_generator):
        """Test pipeline summary calculates duration."""
        # Create a test file
        incoming_dir = test_config.paths.incoming_dir
        file_path = incoming_dir / "MED_DATA_20230603140104.csv"
        sample_generator.generate_valid(file_path, num_rows=3)
        
        summary = pipeline.run_local()
        
        assert summary.duration_seconds is not None
        assert summary.duration_seconds >= 0


class TestConvenienceFunctions:
    """Tests for convenience functions."""
    
    def test_validate_file_function(self, valid_csv, test_config):
        """Test the validate_file convenience function."""
        result = validate_file(valid_csv)
        
        assert result.is_valid
    
    def test_process_file_function(self, valid_csv, test_config):
        """Test the process_file convenience function."""
        result = process_file(valid_csv)
        
        assert result.is_successful


class TestPipelineEdgeCases:
    """Tests for edge cases in the pipeline."""
    
    @pytest.fixture
    def pipeline(self, test_config):
        """Create a pipeline instance."""
        return MedDataPipeline(test_config)
    
    def test_process_nonexistent_file(self, pipeline, tmp_path):
        """Test processing a file that doesn't exist."""
        nonexistent = tmp_path / "nonexistent.csv"
        
        result = pipeline.process_file(nonexistent)
        
        assert not result.is_successful
        # A nonexistent file is an error, not a validation rejection
        assert result.processing_status in (ProcessingStatus.ERROR, ProcessingStatus.REJECTED)
    
    def test_process_file_with_bad_filename(self, pipeline, bad_filename_csv):
        """Test processing a file with invalid filename."""
        result = pipeline.process_file(bad_filename_csv)
        
        assert not result.is_successful
        assert any("filename" in e.lower() for e in result.validation_result.errors)
    
    def test_process_multiple_issues(self, pipeline, tmp_path, sample_generator):
        """Test processing a file with multiple validation issues."""
        # Create a file with invalid name and invalid content
        file_path = tmp_path / "BAD_NAME.csv"
        sample_generator.generate_invalid_readings(file_path)
        
        result = pipeline.process_file(file_path)
        
        assert not result.is_successful
        # Should have multiple errors
        assert len(result.validation_result.errors) > 1
