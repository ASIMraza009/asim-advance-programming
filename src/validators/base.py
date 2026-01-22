"""
Base validator class for MedData Pipeline.

This module defines the abstract base class that all validators must inherit from,
providing a consistent interface for validation operations.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from src.models import ValidationResult


class BaseValidator(ABC):
    """
    Abstract base class for all validators.
    
    Validators are responsible for checking specific aspects of CSV files
    and returning a ValidationResult indicating success or failure.
    
    Attributes:
        name: Human-readable name of the validator
        description: Brief description of what the validator checks
    """
    
    def __init__(self, name: str = "", description: str = ""):
        """
        Initialize the validator.
        
        Args:
            name: Name of the validator (defaults to class name)
            description: Description of the validator's purpose
        """
        self.name = name or self.__class__.__name__
        self.description = description
    
    @abstractmethod
    def validate(self, file_path: Path, filename: Optional[str] = None) -> ValidationResult:
        """
        Perform validation on the given file.
        
        Args:
            file_path: Path to the file to validate
            filename: Optional filename (if different from file_path.name)
            
        Returns:
            ValidationResult containing the outcome of validation
        """
        pass
    
    def _create_result(self, is_valid: bool = True) -> ValidationResult:
        """
        Create a ValidationResult with this validator's name.
        
        Args:
            is_valid: Initial validity state
            
        Returns:
            ValidationResult instance
        """
        return ValidationResult(is_valid=is_valid, validator_name=self.name)
    
    def __repr__(self) -> str:
        """Return string representation of the validator."""
        return f"{self.__class__.__name__}(name='{self.name}')"
