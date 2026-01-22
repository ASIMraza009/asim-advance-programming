"""
Custom exceptions for MedData Pipeline.

This module defines a hierarchy of custom exceptions for better
error handling and more informative error messages.
"""

from typing import List, Optional


class MedDataError(Exception):
    """Base exception for all MedData Pipeline errors."""
    
    def __init__(self, message: str, details: Optional[str] = None):
        self.message = message
        self.details = details
        super().__init__(self.message)
    
    def __str__(self) -> str:
        if self.details:
            return f"{self.message}: {self.details}"
        return self.message


# =============================================================================
# Validation Exceptions
# =============================================================================

class ValidationError(MedDataError):
    """Base exception for validation errors."""
    
    def __init__(self, message: str, errors: Optional[List[str]] = None):
        self.errors = errors or []
        super().__init__(message)
    
    def __str__(self) -> str:
        if self.errors:
            error_list = "\n  - ".join(self.errors)
            return f"{self.message}:\n  - {error_list}"
        return self.message


class FilenameValidationError(ValidationError):
    """Raised when a filename doesn't match the expected pattern."""
    pass


class EmptyFileError(ValidationError):
    """Raised when a file is empty (zero bytes)."""
    pass


class CSVParseError(ValidationError):
    """Raised when a CSV file cannot be parsed."""
    pass


class HeaderValidationError(ValidationError):
    """Raised when CSV headers don't match expected format."""
    pass


class RowValidationError(ValidationError):
    """Raised when a CSV row has validation errors."""
    
    def __init__(self, message: str, line_number: int, errors: Optional[List[str]] = None):
        self.line_number = line_number
        super().__init__(message, errors)


class DuplicateBatchIdError(ValidationError):
    """Raised when duplicate batch IDs are found."""
    pass


class ReadingValueError(ValidationError):
    """Raised when reading values are invalid."""
    pass


# =============================================================================
# FTP Exceptions
# =============================================================================

class FTPError(MedDataError):
    """Base exception for FTP-related errors."""
    pass


class FTPConnectionError(FTPError):
    """Raised when FTP connection fails."""
    pass


class FTPAuthenticationError(FTPError):
    """Raised when FTP authentication fails."""
    pass


class FTPDownloadError(FTPError):
    """Raised when file download fails."""
    
    def __init__(self, message: str, filename: str, details: Optional[str] = None):
        self.filename = filename
        super().__init__(message, details)


class FTPDirectoryError(FTPError):
    """Raised when directory operations fail."""
    pass


# =============================================================================
# Storage Exceptions
# =============================================================================

class StorageError(MedDataError):
    """Base exception for storage-related errors."""
    pass


class DatabaseError(StorageError):
    """Raised when database operations fail."""
    pass


class FileArchiveError(StorageError):
    """Raised when file archiving fails."""
    pass


class DuplicateFileError(StorageError):
    """Raised when attempting to process an already-processed file."""
    
    def __init__(self, message: str, filename: str, md5: str):
        self.filename = filename
        self.md5 = md5
        super().__init__(message)


# =============================================================================
# Pipeline Exceptions
# =============================================================================

class PipelineError(MedDataError):
    """Base exception for pipeline processing errors."""
    pass


class ProcessingError(PipelineError):
    """Raised when file processing fails."""
    
    def __init__(self, message: str, filename: str, errors: Optional[List[str]] = None):
        self.filename = filename
        self.errors = errors or []
        super().__init__(message)
