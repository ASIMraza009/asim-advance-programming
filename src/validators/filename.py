"""
Filename validator for MedData Pipeline.

This module validates that CSV filenames match the expected pattern
as specified in the assignment requirements.
"""

import re
from pathlib import Path
from typing import Optional

from src.config import get_config
from src.models import ValidationResult
from src.validators.base import BaseValidator


class FilenameValidator(BaseValidator):
    """
    Validator for checking filename format.
    
    Validates that filenames match the pattern: MED_DATA_YYYYMMDDHHMMSS.csv
    
    Example valid filenames:
        - MED_DATA_20230603140104.csv
        - MED_DATA_20241231235959.csv
    
    Example invalid filenames:
        - MED_DATA_2023.csv (timestamp too short)
        - MEDICAL_DATA_20230603140104.csv (wrong prefix)
        - MED_DATA_20230603140104.txt (wrong extension)
    """
    
    def __init__(self):
        """Initialize the filename validator with pattern from config."""
        super().__init__(
            name="FilenameValidator",
            description="Validates filename matches MED_DATA_YYYYMMDDHHMMSS.csv pattern"
        )
        config = get_config()
        self._pattern = re.compile(config.validation.filename_pattern)
    
    def validate(self, file_path: Path, filename: Optional[str] = None) -> ValidationResult:
        """
        Validate the filename format.
        
        Args:
            file_path: Path to the file (used for getting filename if not provided)
            filename: Optional explicit filename to validate
            
        Returns:
            ValidationResult indicating if filename is valid
        """
        result = self._create_result(is_valid=True)
        
        # Use provided filename or extract from path
        name_to_check = filename if filename else file_path.name
        
        # Check if filename matches expected pattern
        if not self._pattern.match(name_to_check):
            result.add_error(
                f"Invalid filename format: '{name_to_check}'. "
                f"Expected format: MED_DATA_YYYYMMDDHHMMSS.csv"
            )
        
        return result
    
    def extract_timestamp(self, filename: str) -> Optional[str]:
        """
        Extract the timestamp portion from a valid filename.
        
        Args:
            filename: The filename to extract timestamp from
            
        Returns:
            The 14-digit timestamp string if valid, None otherwise
        """
        match = self._pattern.match(filename)
        if match:
            return match.group(1)
        return None
    
    @staticmethod
    def is_med_data_file(filename: str) -> bool:
        """
        Quick check if a filename looks like a MED_DATA file.
        
        Args:
            filename: The filename to check
            
        Returns:
            True if the filename starts with MED_DATA_
        """
        return filename.startswith("MED_DATA_") and filename.endswith(".csv")
