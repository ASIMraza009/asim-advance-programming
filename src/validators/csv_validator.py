"""
CSV content validator for MedData Pipeline.

This module provides comprehensive validation of CSV file contents including:
- Empty file detection
- Header validation
- Row structure validation
- Data type and range validation
- Duplicate detection
"""

import csv
import re
from pathlib import Path
from typing import List, Optional, Set, Tuple

from src.config import get_config
from src.models import ValidationResult
from src.validators.base import BaseValidator


class CSVValidator(BaseValidator):
    """
    Comprehensive validator for CSV file contents.
    
    Performs the following checks:
    1. File is not empty (zero bytes)
    2. File is valid CSV format
    3. Header row matches expected columns exactly
    4. All data rows have correct number of columns
    5. Reading values are valid numbers
    6. Reading values are within acceptable range (0 <= x < 10)
    7. Reading values have at most 3 decimal places
    8. No duplicate batch_id values
    """
    
    # Regex for validating numeric format: digits with up to 3 decimal places
    NUMERIC_PATTERN = re.compile(r"^\d+(\.\d{1,3})?$")
    
    def __init__(self):
        """Initialize the CSV validator with configuration."""
        super().__init__(
            name="CSVValidator",
            description="Validates CSV structure and content"
        )
        self._config = get_config().validation
    
    def validate(self, file_path: Path, filename: Optional[str] = None) -> ValidationResult:
        """
        Perform comprehensive validation of CSV file contents.
        
        Args:
            file_path: Path to the CSV file to validate
            filename: Optional filename (unused, for interface compatibility)
            
        Returns:
            ValidationResult with all detected errors
        """
        result = self._create_result(is_valid=True)
        
        # Check 1: File exists
        if not file_path.exists():
            result.add_error(f"File not found: {file_path}")
            return result
        
        # Check 2: File is not empty
        empty_check = self._check_empty_file(file_path)
        if not empty_check.is_valid:
            return empty_check
        
        # Check 3-8: Content validation
        content_result = self._validate_content(file_path)
        result.merge(content_result)
        
        return result
    
    def _check_empty_file(self, file_path: Path) -> ValidationResult:
        """
        Check if file is empty (zero bytes).
        
        Args:
            file_path: Path to the file
            
        Returns:
            ValidationResult indicating if file is non-empty
        """
        result = self._create_result(is_valid=True)
        
        try:
            with open(file_path, "rb") as f:
                first_byte = f.read(1)
                if first_byte == b"":
                    result.add_error("Zero-byte file (empty file)")
        except IOError as e:
            result.add_error(f"Cannot read file: {e}")
        
        return result
    
    def _validate_content(self, file_path: Path) -> ValidationResult:
        """
        Validate CSV content including headers and data rows.
        
        Args:
            file_path: Path to the CSV file
            
        Returns:
            ValidationResult with all content validation errors
        """
        result = self._create_result(is_valid=True)
        
        try:
            with open(file_path, newline="", encoding="utf-8") as f:
                reader = csv.reader(f)
                
                # Validate header
                header_result, header = self._validate_header(reader)
                result.merge(header_result)
                
                # If header is invalid, we can still try to validate data
                if header is None:
                    return result
                
                # Validate data rows
                data_result = self._validate_data_rows(reader, header)
                result.merge(data_result)
                
        except csv.Error as e:
            result.add_error(f"CSV parsing error: {e}")
        except UnicodeDecodeError as e:
            result.add_error(f"File encoding error (expected UTF-8): {e}")
        except Exception as e:
            result.add_error(f"Unexpected error while validating: {e}")
        
        return result
    
    def _validate_header(self, reader: csv.reader) -> Tuple[ValidationResult, Optional[List[str]]]:
        """
        Validate the CSV header row.
        
        Args:
            reader: CSV reader positioned at start of file
            
        Returns:
            Tuple of (ValidationResult, header list or None)
        """
        result = self._create_result(is_valid=True)
        
        try:
            header = next(reader, None)
        except StopIteration:
            header = None
        
        if header is None:
            result.add_error("Missing header row")
            return result, None
        
        # Check if header matches expected columns exactly
        expected = self._config.expected_headers
        if header != expected:
            result.add_error(
                f"Invalid header. Expected: {expected}, Got: {header}"
            )
            # Return the header anyway so we can try to validate data
            return result, None
        
        return result, header
    
    def _validate_data_rows(self, reader: csv.reader, header: List[str]) -> ValidationResult:
        """
        Validate all data rows in the CSV.
        
        Args:
            reader: CSV reader positioned after header
            header: The validated header row
            
        Returns:
            ValidationResult with all row validation errors
        """
        result = self._create_result(is_valid=True)
        seen_batch_ids: Set[str] = set()
        expected_columns = len(header)
        
        for line_number, row in enumerate(reader, start=2):
            # Check column count
            if len(row) != expected_columns:
                result.add_error(
                    f"Line {line_number}: Wrong column count. "
                    f"Expected {expected_columns}, got {len(row)}"
                )
                continue  # Skip further validation for malformed rows
            
            # Check for duplicate batch_id
            batch_id = row[0].strip()
            if batch_id in seen_batch_ids:
                result.add_error(
                    f"Line {line_number}: Duplicate batch_id '{batch_id}'"
                )
            else:
                seen_batch_ids.add(batch_id)
            
            # Validate reading values
            reading_errors = self._validate_readings(row, line_number, header)
            for error in reading_errors:
                result.add_error(error)
        
        return result
    
    def _validate_readings(
        self, 
        row: List[str], 
        line_number: int, 
        header: List[str]
    ) -> List[str]:
        """
        Validate the reading values in a data row.
        
        Args:
            row: The data row to validate
            line_number: Line number for error messages
            header: The header row for column names
            
        Returns:
            List of error messages for invalid readings
        """
        errors: List[str] = []
        start_idx = self._config.reading_start_index
        end_idx = self._config.reading_end_index
        
        for i in range(start_idx, end_idx):
            if i >= len(row):
                break
                
            raw_value = row[i].strip()
            column_name = header[i] if i < len(header) else f"column_{i}"
            
            # Check 1: Value can be parsed as float
            try:
                value = float(raw_value)
            except ValueError:
                errors.append(
                    f"Line {line_number}, {column_name}: "
                    f"Not a valid number: '{raw_value}'"
                )
                continue
            
            # Check 2: Value is within range [0, 10)
            if value < self._config.min_reading_value:
                errors.append(
                    f"Line {line_number}, {column_name}: "
                    f"Value below minimum ({self._config.min_reading_value}): {value}"
                )
            elif value >= self._config.max_reading_value:
                errors.append(
                    f"Line {line_number}, {column_name}: "
                    f"Value must be less than {self._config.max_reading_value}: {value}"
                )
            
            # Check 3: Value has at most 3 decimal places
            if not self.NUMERIC_PATTERN.match(raw_value):
                errors.append(
                    f"Line {line_number}, {column_name}: "
                    f"Value must have at most {self._config.max_decimal_places} "
                    f"decimal places: '{raw_value}'"
                )
        
        return errors
    
    def get_row_count(self, file_path: Path) -> int:
        """
        Get the number of data rows in a CSV file.
        
        Args:
            file_path: Path to the CSV file
            
        Returns:
            Number of data rows (excluding header)
        """
        try:
            with open(file_path, newline="", encoding="utf-8") as f:
                reader = csv.reader(f)
                next(reader, None)  # Skip header
                return sum(1 for _ in reader)
        except Exception:
            return 0
