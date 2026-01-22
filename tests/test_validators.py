"""
Tests for the validator modules.

This module contains comprehensive tests for:
- Filename validation
- CSV content validation
- Validation pipeline
"""

import csv
from pathlib import Path

import pytest

from src.validators.filename import FilenameValidator
from src.validators.csv_validator import CSVValidator
from src.validators.pipeline import ValidationPipeline, validate_file


class TestFilenameValidator:
    """Tests for FilenameValidator."""
    
    @pytest.fixture
    def validator(self):
        """Create a filename validator instance."""
        return FilenameValidator()
    
    def test_valid_filename(self, validator, tmp_path):
        """Test that valid filenames pass validation."""
        valid_names = [
            "MED_DATA_20230603140104.csv",
            "MED_DATA_20241231235959.csv",
            "MED_DATA_20000101000000.csv",
        ]
        
        for name in valid_names:
            file_path = tmp_path / name
            file_path.touch()
            result = validator.validate(file_path)
            assert result.is_valid, f"Expected '{name}' to be valid"
            assert len(result.errors) == 0
    
    def test_invalid_filename_wrong_prefix(self, validator, tmp_path):
        """Test that files with wrong prefix are rejected."""
        file_path = tmp_path / "MEDICAL_DATA_20230603140104.csv"
        file_path.touch()
        
        result = validator.validate(file_path)
        
        assert not result.is_valid
        assert len(result.errors) == 1
        assert "Invalid filename format" in result.errors[0]
    
    def test_invalid_filename_wrong_extension(self, validator, tmp_path):
        """Test that files with wrong extension are rejected."""
        file_path = tmp_path / "MED_DATA_20230603140104.txt"
        file_path.touch()
        
        result = validator.validate(file_path)
        
        assert not result.is_valid
        assert "Invalid filename format" in result.errors[0]
    
    def test_invalid_filename_short_timestamp(self, validator, tmp_path):
        """Test that files with short timestamp are rejected."""
        file_path = tmp_path / "MED_DATA_202306.csv"
        file_path.touch()
        
        result = validator.validate(file_path)
        
        assert not result.is_valid
    
    def test_extract_timestamp(self, validator):
        """Test timestamp extraction from filename."""
        timestamp = validator.extract_timestamp("MED_DATA_20230603140104.csv")
        assert timestamp == "20230603140104"
        
        # Invalid filename returns None
        assert validator.extract_timestamp("INVALID.csv") is None
    
    def test_is_med_data_file(self):
        """Test static method for quick filename check."""
        assert FilenameValidator.is_med_data_file("MED_DATA_20230603140104.csv")
        assert not FilenameValidator.is_med_data_file("OTHER_FILE.csv")
        assert not FilenameValidator.is_med_data_file("MED_DATA_123.txt")


class TestCSVValidator:
    """Tests for CSVValidator."""
    
    @pytest.fixture
    def validator(self):
        """Create a CSV validator instance."""
        return CSVValidator()
    
    def test_valid_csv(self, validator, valid_csv):
        """Test that valid CSV files pass validation."""
        result = validator.validate(valid_csv)
        
        assert result.is_valid
        assert len(result.errors) == 0
    
    def test_empty_file(self, validator, empty_csv):
        """Test that empty files are rejected."""
        result = validator.validate(empty_csv)
        
        assert not result.is_valid
        assert any("Zero-byte" in e or "empty" in e.lower() for e in result.errors)
    
    def test_missing_file(self, validator, tmp_path):
        """Test that missing files are handled."""
        file_path = tmp_path / "nonexistent.csv"
        
        result = validator.validate(file_path)
        
        assert not result.is_valid
        assert any("not found" in e.lower() for e in result.errors)
    
    def test_bad_header(self, validator, bad_header_csv):
        """Test that files with incorrect headers are rejected."""
        result = validator.validate(bad_header_csv)
        
        assert not result.is_valid
        assert any("header" in e.lower() for e in result.errors)
    
    def test_duplicate_batch_ids(self, validator, duplicate_batch_csv):
        """Test that duplicate batch IDs are detected."""
        result = validator.validate(duplicate_batch_csv)
        
        assert not result.is_valid
        assert any("duplicate" in e.lower() for e in result.errors)
    
    def test_invalid_readings(self, validator, invalid_readings_csv):
        """Test that invalid reading values are detected."""
        result = validator.validate(invalid_readings_csv)
        
        assert not result.is_valid
        # Should detect value >= 10, non-numeric, and decimal places
        assert len(result.errors) >= 1
    
    def test_wrong_column_count(self, validator, wrong_columns_csv):
        """Test that rows with wrong column counts are detected."""
        result = validator.validate(wrong_columns_csv)
        
        assert not result.is_valid
        assert any("column" in e.lower() for e in result.errors)
    
    def test_reading_value_too_high(self, validator, tmp_path):
        """Test that reading values >= 10 are rejected."""
        file_path = tmp_path / "test.csv"
        header = ["batch_id", "timestamp"] + [f"reading{i}" for i in range(1, 11)]
        
        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerow(["1", "14:00:00", "10.0", "5.0", "3.0", "4.0",
                           "2.0", "7.0", "1.0", "6.0", "8.0", "9.0"])
        
        result = validator.validate(file_path)
        
        assert not result.is_valid
        assert any("10" in e for e in result.errors)
    
    def test_reading_non_numeric(self, validator, tmp_path):
        """Test that non-numeric readings are rejected."""
        file_path = tmp_path / "test.csv"
        header = ["batch_id", "timestamp"] + [f"reading{i}" for i in range(1, 11)]
        
        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerow(["1", "14:00:00", "abc", "5.0", "3.0", "4.0",
                           "2.0", "7.0", "1.0", "6.0", "8.0", "9.0"])
        
        result = validator.validate(file_path)
        
        assert not result.is_valid
        assert any("not a valid number" in e.lower() for e in result.errors)
    
    def test_reading_too_many_decimals(self, validator, tmp_path):
        """Test that readings with >3 decimal places are rejected."""
        file_path = tmp_path / "test.csv"
        header = ["batch_id", "timestamp"] + [f"reading{i}" for i in range(1, 11)]
        
        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerow(["1", "14:00:00", "5.12345", "5.0", "3.0", "4.0",
                           "2.0", "7.0", "1.0", "6.0", "8.0", "9.0"])
        
        result = validator.validate(file_path)
        
        assert not result.is_valid
        assert any("decimal" in e.lower() for e in result.errors)
    
    def test_get_row_count(self, validator, valid_csv):
        """Test row counting functionality."""
        count = validator.get_row_count(valid_csv)
        assert count == 5  # Generated with 5 rows


class TestValidationPipeline:
    """Tests for ValidationPipeline."""
    
    def test_pipeline_valid_file(self, valid_csv):
        """Test that valid files pass the complete pipeline."""
        pipeline = ValidationPipeline()
        result = pipeline.validate(valid_csv)
        
        assert result.is_valid
        assert len(result.errors) == 0
    
    def test_pipeline_invalid_filename(self, bad_filename_csv):
        """Test that files with invalid names are rejected."""
        pipeline = ValidationPipeline()
        result = pipeline.validate(bad_filename_csv)
        
        assert not result.is_valid
        assert any("filename" in e.lower() for e in result.errors)
    
    def test_pipeline_empty_file(self, empty_csv):
        """Test that empty files are rejected."""
        pipeline = ValidationPipeline()
        result = pipeline.validate(empty_csv)
        
        assert not result.is_valid
    
    def test_pipeline_fail_fast_mode(self, tmp_path, sample_generator):
        """Test fail-fast mode stops on first error."""
        # Create a file with multiple issues
        file_path = tmp_path / "BAD_NAME.csv"  # Invalid name
        sample_generator.generate_bad_header(file_path)  # Also invalid header
        
        pipeline = ValidationPipeline(fail_fast=True)
        result = pipeline.validate(file_path)
        
        assert not result.is_valid
        # Should have stopped after filename error (first validator)
        assert len(result.errors) == 1
    
    def test_pipeline_collect_all_mode(self, tmp_path, sample_generator):
        """Test collect-all mode gathers all errors."""
        # Create a file with multiple issues
        file_path = tmp_path / "MED_DATA_20230603140104.csv"
        sample_generator.generate_invalid_readings(file_path)
        
        pipeline = ValidationPipeline(fail_fast=False)
        result = pipeline.validate(file_path)
        
        assert not result.is_valid
        # Should have multiple errors from different rows
        assert len(result.errors) > 1
    
    def test_validate_multiple_files(self, tmp_path, sample_generator):
        """Test validating multiple files at once."""
        # Create several files
        files = []
        for i in range(3):
            file_path = tmp_path / f"MED_DATA_2023060314010{i}.csv"
            sample_generator.generate_valid(file_path, num_rows=3)
            files.append(file_path)
        
        pipeline = ValidationPipeline()
        results = pipeline.validate_multiple(files)
        
        assert len(results) == 3
        assert all(r.is_valid for r in results.values())
    
    def test_add_custom_validator(self):
        """Test adding a custom validator to the pipeline."""
        pipeline = ValidationPipeline()
        initial_count = len(pipeline)
        
        # Add the same validator again (for testing)
        pipeline.add_validator(FilenameValidator())
        
        assert len(pipeline) == initial_count + 1
    
    def test_remove_validator(self):
        """Test removing a validator from the pipeline."""
        pipeline = ValidationPipeline()
        initial_count = len(pipeline)
        
        removed = pipeline.remove_validator("FilenameValidator")
        
        assert removed
        assert len(pipeline) == initial_count - 1
    
    def test_convenience_function(self, valid_csv):
        """Test the convenience validate_file function."""
        result = validate_file(valid_csv)
        
        assert result.is_valid
