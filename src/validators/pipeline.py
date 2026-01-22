"""
Validation pipeline for MedData Pipeline.

This module provides a pipeline that runs multiple validators in sequence,
collecting all errors and producing a comprehensive validation result.
"""

from pathlib import Path
from typing import List, Optional

from src.models import ValidationResult
from src.validators.base import BaseValidator
from src.validators.filename import FilenameValidator
from src.validators.csv_validator import CSVValidator


class ValidationPipeline:
    """
    A pipeline that runs multiple validators in sequence.
    
    The pipeline collects results from all validators and combines them
    into a single ValidationResult. Validators can be configured to run
    in "fail-fast" mode (stop on first error) or "collect-all" mode
    (run all validators regardless of errors).
    
    Attributes:
        validators: List of validators to run
        fail_fast: Whether to stop on first validation error
    """
    
    def __init__(self, fail_fast: bool = False):
        """
        Initialize the validation pipeline.
        
        Args:
            fail_fast: If True, stop on first validation error
        """
        self.validators: List[BaseValidator] = []
        self.fail_fast = fail_fast
        
        # Register default validators
        self._register_default_validators()
    
    def _register_default_validators(self) -> None:
        """Register the default set of validators."""
        self.add_validator(FilenameValidator())
        self.add_validator(CSVValidator())
    
    def add_validator(self, validator: BaseValidator) -> 'ValidationPipeline':
        """
        Add a validator to the pipeline.
        
        Args:
            validator: The validator to add
            
        Returns:
            Self for method chaining
        """
        self.validators.append(validator)
        return self
    
    def remove_validator(self, validator_name: str) -> bool:
        """
        Remove a validator by name.
        
        Args:
            validator_name: Name of the validator to remove
            
        Returns:
            True if validator was found and removed, False otherwise
        """
        for i, validator in enumerate(self.validators):
            if validator.name == validator_name:
                self.validators.pop(i)
                return True
        return False
    
    def clear_validators(self) -> 'ValidationPipeline':
        """
        Remove all validators from the pipeline.
        
        Returns:
            Self for method chaining
        """
        self.validators.clear()
        return self
    
    def validate(self, file_path: Path, filename: Optional[str] = None) -> ValidationResult:
        """
        Run all validators on the given file.
        
        Args:
            file_path: Path to the file to validate
            filename: Optional explicit filename to use
            
        Returns:
            Combined ValidationResult from all validators
        """
        combined_result = ValidationResult(
            is_valid=True,
            validator_name="ValidationPipeline"
        )
        
        for validator in self.validators:
            result = validator.validate(file_path, filename)
            combined_result.merge(result)
            
            # In fail-fast mode, stop on first error
            if self.fail_fast and not result.is_valid:
                break
        
        return combined_result
    
    def validate_multiple(
        self, 
        file_paths: List[Path]
    ) -> dict[Path, ValidationResult]:
        """
        Validate multiple files.
        
        Args:
            file_paths: List of file paths to validate
            
        Returns:
            Dictionary mapping file paths to their validation results
        """
        results: dict[Path, ValidationResult] = {}
        
        for file_path in file_paths:
            results[file_path] = self.validate(file_path)
        
        return results
    
    def get_validator_names(self) -> List[str]:
        """
        Get names of all registered validators.
        
        Returns:
            List of validator names
        """
        return [v.name for v in self.validators]
    
    def __len__(self) -> int:
        """Return the number of validators in the pipeline."""
        return len(self.validators)
    
    def __repr__(self) -> str:
        """Return string representation of the pipeline."""
        validator_names = ", ".join(self.get_validator_names())
        return f"ValidationPipeline(validators=[{validator_names}], fail_fast={self.fail_fast})"


def validate_file(file_path: Path, filename: Optional[str] = None) -> ValidationResult:
    """
    Convenience function to validate a single file using default pipeline.
    
    Args:
        file_path: Path to the file to validate
        filename: Optional explicit filename
        
    Returns:
        ValidationResult from the validation pipeline
    """
    pipeline = ValidationPipeline()
    return pipeline.validate(file_path, filename)


def get_validation_errors(file_path: Path) -> List[str]:
    """
    Convenience function to get just the error list for a file.
    
    Args:
        file_path: Path to the file to validate
        
    Returns:
        List of error messages (empty if valid)
    """
    result = validate_file(file_path)
    return result.errors
