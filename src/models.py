"""
Data models for MedData Pipeline.

This module defines data classes that represent the core data structures
used throughout the application.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import List, Optional


class ValidationStatus(Enum):
    """Enumeration of possible validation statuses."""
    PENDING = "pending"
    VALID = "valid"
    INVALID = "invalid"
    ERROR = "error"


class ProcessingStatus(Enum):
    """Enumeration of possible file processing statuses."""
    DOWNLOADED = "downloaded"
    VALIDATED = "validated"
    ARCHIVED = "archived"
    REJECTED = "rejected"
    ERROR = "error"


@dataclass
class ValidationResult:
    """
    Represents the result of a validation operation.
    
    Attributes:
        is_valid: Whether the validation passed
        errors: List of error messages if validation failed
        warnings: List of warning messages (non-fatal issues)
        validator_name: Name of the validator that produced this result
    """
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    validator_name: str = ""
    
    def add_error(self, error: str) -> None:
        """Add an error message and mark as invalid."""
        self.errors.append(error)
        self.is_valid = False
    
    def add_warning(self, warning: str) -> None:
        """Add a warning message (doesn't affect validity)."""
        self.warnings.append(warning)
    
    def merge(self, other: 'ValidationResult') -> 'ValidationResult':
        """
        Merge another ValidationResult into this one.
        
        Args:
            other: Another ValidationResult to merge
            
        Returns:
            Self for method chaining
        """
        self.is_valid = self.is_valid and other.is_valid
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)
        return self


@dataclass
class CSVRecord:
    """
    Represents a single record (row) from a CSV file.
    
    Attributes:
        batch_id: Unique identifier for the batch
        timestamp: Time of the recording
        readings: List of 10 numeric readings
        line_number: Line number in the original file
    """
    batch_id: str
    timestamp: str
    readings: List[float]
    line_number: int
    
    @classmethod
    def from_row(cls, row: List[str], line_number: int) -> 'CSVRecord':
        """
        Create a CSVRecord from a CSV row.
        
        Args:
            row: List of string values from CSV
            line_number: Line number in the file
            
        Returns:
            CSVRecord instance
            
        Raises:
            ValueError: If row cannot be parsed
        """
        if len(row) != 12:
            raise ValueError(f"Expected 12 columns, got {len(row)}")
        
        readings = []
        for i, val in enumerate(row[2:], start=1):
            try:
                readings.append(float(val.strip()))
            except ValueError:
                raise ValueError(f"Invalid reading{i}: '{val}'")
        
        return cls(
            batch_id=row[0].strip(),
            timestamp=row[1].strip(),
            readings=readings,
            line_number=line_number
        )


@dataclass
class FileInfo:
    """
    Represents metadata about a processed file.
    
    Attributes:
        filename: Name of the file
        path: Full path to the file
        md5_hash: MD5 hash of file contents
        size: File size in bytes
        created_at: When the file was first seen
        processed_at: When the file was processed
        status: Current processing status
    """
    filename: str
    path: Path
    md5_hash: Optional[str] = None
    size: int = 0
    created_at: Optional[datetime] = None
    processed_at: Optional[datetime] = None
    status: ProcessingStatus = ProcessingStatus.DOWNLOADED
    
    def __post_init__(self):
        """Initialize timestamps and calculate size."""
        if self.created_at is None:
            self.created_at = datetime.utcnow()
        if self.path.exists():
            self.size = self.path.stat().st_size


@dataclass
class ErrorLogEntry:
    """
    Represents an error log entry.
    
    Attributes:
        guid: Unique identifier for this error (from external API or generated)
        filename: Name of the file that caused the error
        md5_hash: MD5 hash of the file (if calculable)
        errors: List of validation error messages
        timestamp: When the error was logged
        file_path: Path where the file was moved (if applicable)
    """
    guid: str
    filename: str
    errors: List[str]
    md5_hash: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    file_path: Optional[str] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "guid": self.guid,
            "filename": self.filename,
            "md5_hash": self.md5_hash,
            "errors": self.errors,
            "timestamp": self.timestamp.isoformat(),
            "file_path": self.file_path
        }


@dataclass
class PipelineResult:
    """
    Represents the result of processing a single file through the pipeline.
    
    Attributes:
        filename: Name of the processed file
        source_path: Original file location
        destination_path: Final file location (archive or rejected)
        validation_result: Result of validation
        processing_status: Final processing status
        error_guid: GUID if file had errors
        processed_at: When processing completed
    """
    filename: str
    source_path: Path
    destination_path: Optional[Path] = None
    validation_result: Optional[ValidationResult] = None
    processing_status: ProcessingStatus = ProcessingStatus.DOWNLOADED
    error_guid: Optional[str] = None
    processed_at: datetime = field(default_factory=datetime.utcnow)
    
    @property
    def is_successful(self) -> bool:
        """Check if file was processed successfully."""
        return self.processing_status == ProcessingStatus.ARCHIVED


@dataclass
class PipelineSummary:
    """
    Summary of a complete pipeline run.
    
    Attributes:
        total_files: Total number of files processed
        successful: Number of successfully archived files
        failed: Number of rejected/failed files
        skipped: Number of skipped files (duplicates)
        results: List of individual file results
        started_at: When the pipeline started
        completed_at: When the pipeline completed
    """
    total_files: int = 0
    successful: int = 0
    failed: int = 0
    skipped: int = 0
    results: List[PipelineResult] = field(default_factory=list)
    started_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    
    def add_result(self, result: PipelineResult) -> None:
        """Add a processing result and update counters."""
        self.results.append(result)
        self.total_files += 1
        
        if result.processing_status == ProcessingStatus.ARCHIVED:
            self.successful += 1
        elif result.processing_status in (ProcessingStatus.REJECTED, ProcessingStatus.ERROR):
            self.failed += 1
        else:
            self.skipped += 1
    
    def complete(self) -> None:
        """Mark the pipeline run as complete."""
        self.completed_at = datetime.utcnow()
    
    @property
    def duration_seconds(self) -> Optional[float]:
        """Calculate the duration of the pipeline run."""
        if self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
