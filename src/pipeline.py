"""
Main processing pipeline for MedData Pipeline.

This module orchestrates the complete file processing workflow:
1. Download files from FTP server
2. Validate each file
3. Archive valid files or reject invalid ones
4. Log errors with GUIDs
"""

from pathlib import Path
from typing import List, Optional

from src.config import AppConfig, FTPConfig, get_config
from src.error_logger import ErrorLogger
from src.exceptions import (
    DuplicateFileError,
    FTPError,
    PipelineError,
    StorageError,
)
from src.ftp_client import FTPClient
from src.models import (
    PipelineResult,
    PipelineSummary,
    ProcessingStatus,
    ValidationResult,
)
from src.storage import Storage
from src.validators import ValidationPipeline


class MedDataPipeline:
    """
    Main pipeline for processing medical data CSV files.
    
    This class orchestrates the complete workflow:
    1. Connect to FTP server
    2. Download MED_DATA_*.csv files
    3. Validate each file against requirements
    4. Archive valid files to date-organized folders
    5. Reject invalid files with error logging
    
    Usage:
        pipeline = MedDataPipeline()
        summary = pipeline.run()
        print(f"Processed {summary.total_files} files")
    
    Attributes:
        config: Application configuration
        storage: Storage manager for archiving
        validator: Validation pipeline
        error_logger: Error logging service
    """
    
    def __init__(self, config: Optional[AppConfig] = None):
        """
        Initialize the pipeline with configuration.
        
        Args:
            config: Optional application configuration
        """
        self.config = config or get_config()
        self.storage = Storage(self.config.paths)
        self.validator = ValidationPipeline()
        self.error_logger = ErrorLogger.get_instance(self.config.logging)
    
    def run(self, ftp_config: Optional[FTPConfig] = None) -> PipelineSummary:
        """
        Run the complete pipeline: download, validate, and archive.
        
        Args:
            ftp_config: Optional FTP configuration (uses config.ftp if not provided)
            
        Returns:
            PipelineSummary with results of all processed files
        """
        summary = PipelineSummary()
        
        # Use provided config or default
        ftp_settings = ftp_config or self.config.ftp
        
        # Download files from FTP
        try:
            downloaded_files = self._download_files(ftp_settings)
        except FTPError as e:
            raise PipelineError(f"FTP download failed: {e}", filename="N/A")
        
        # Process each downloaded file
        for file_path in downloaded_files:
            result = self.process_file(file_path)
            summary.add_result(result)
            
            # Clean up source file after processing
            self._cleanup_source(file_path)
        
        summary.complete()
        return summary
    
    def run_local(self, directory: Optional[Path] = None) -> PipelineSummary:
        """
        Process files from a local directory (no FTP download).
        
        Args:
            directory: Directory containing files to process
                      (defaults to incoming directory)
            
        Returns:
            PipelineSummary with results of all processed files
        """
        summary = PipelineSummary()
        
        # Use provided directory or incoming
        source_dir = directory or self.config.paths.incoming_dir
        
        # Find all CSV files
        files = list(source_dir.glob("*.csv"))
        
        # Process each file
        for file_path in files:
            result = self.process_file(file_path)
            summary.add_result(result)
        
        summary.complete()
        return summary
    
    def process_file(self, file_path: Path) -> PipelineResult:
        """
        Process a single file through validation and archiving.
        
        Args:
            file_path: Path to the file to process
            
        Returns:
            PipelineResult with processing outcome
        """
        result = PipelineResult(
            filename=file_path.name,
            source_path=file_path
        )
        
        # Check for duplicate first
        if self.storage.is_duplicate(file_path):
            result.processing_status = ProcessingStatus.ERROR
            result.validation_result = ValidationResult(
                is_valid=False,
                errors=["File has already been processed (duplicate MD5 hash)"]
            )
            return result
        
        # Validate the file
        validation_result = self.validator.validate(file_path)
        result.validation_result = validation_result
        
        if validation_result.is_valid:
            # Archive valid file
            result = self._archive_valid_file(file_path, result)
        else:
            # Reject invalid file
            result = self._reject_invalid_file(file_path, result, validation_result.errors)
        
        return result
    
    def _download_files(self, ftp_config: FTPConfig) -> List[Path]:
        """
        Download MED_DATA files from FTP server.
        
        Args:
            ftp_config: FTP connection configuration
            
        Returns:
            List of paths to downloaded files
        """
        downloaded: List[Path] = []
        incoming_dir = self.config.paths.incoming_dir
        
        with FTPClient(ftp_config) as client:
            files = client.list_med_files()
            
            for filename in files:
                try:
                    local_path = client.download_file(filename, incoming_dir)
                    downloaded.append(local_path)
                except FTPError:
                    # Log but continue with other files
                    continue
        
        return downloaded
    
    def _archive_valid_file(
        self,
        file_path: Path,
        result: PipelineResult
    ) -> PipelineResult:
        """
        Archive a valid file.
        
        Args:
            file_path: Path to the valid file
            result: PipelineResult to update
            
        Returns:
            Updated PipelineResult
        """
        try:
            archive_path = self.storage.archive_file(file_path)
            result.destination_path = archive_path
            result.processing_status = ProcessingStatus.ARCHIVED
        except DuplicateFileError as e:
            result.processing_status = ProcessingStatus.ERROR
            result.validation_result.add_error(str(e))
        except StorageError as e:
            result.processing_status = ProcessingStatus.ERROR
            result.validation_result.add_error(f"Archive failed: {e}")
        
        return result
    
    def _reject_invalid_file(
        self,
        file_path: Path,
        result: PipelineResult,
        errors: List[str]
    ) -> PipelineResult:
        """
        Reject an invalid file.
        
        Args:
            file_path: Path to the invalid file
            result: PipelineResult to update
            errors: List of validation errors
            
        Returns:
            Updated PipelineResult
        """
        # Generate GUID for error tracking
        try:
            md5 = self.storage.compute_md5(file_path)
        except StorageError:
            md5 = None
        
        guid = self.error_logger.log_error(file_path, errors, md5)
        result.error_guid = guid
        
        # Move to rejected folder
        try:
            rejected_path = self.storage.reject_file(file_path, errors, guid)
            result.destination_path = rejected_path
            result.processing_status = ProcessingStatus.REJECTED
        except StorageError as e:
            result.processing_status = ProcessingStatus.ERROR
            result.validation_result.add_error(f"Rejection failed: {e}")
        
        return result
    
    def _cleanup_source(self, file_path: Path) -> None:
        """
        Clean up the source file after processing.
        
        Args:
            file_path: Path to the source file
        """
        try:
            if file_path.exists():
                file_path.unlink()
        except IOError:
            pass
    
    def validate_only(self, file_path: Path) -> ValidationResult:
        """
        Validate a file without processing it.
        
        Args:
            file_path: Path to the file to validate
            
        Returns:
            ValidationResult with validation outcome
        """
        return self.validator.validate(file_path)
    
    def get_stats(self) -> dict:
        """
        Get pipeline statistics.
        
        Returns:
            Dictionary with processing statistics
        """
        return {
            "processed_files": self.storage.get_processed_count(),
            "error_count": self.storage.get_error_count(),
            "archive_dir": str(self.config.paths.archive_dir),
            "rejected_dir": str(self.config.paths.rejected_dir)
        }


# Convenience functions for direct usage

def validate_file(file_path: Path) -> ValidationResult:
    """
    Validate a single file.
    
    Args:
        file_path: Path to the file to validate
        
    Returns:
        ValidationResult with validation outcome
    """
    pipeline = MedDataPipeline()
    return pipeline.validate_only(file_path)


def process_file(file_path: Path) -> PipelineResult:
    """
    Process a single file through the pipeline.
    
    Args:
        file_path: Path to the file to process
        
    Returns:
        PipelineResult with processing outcome
    """
    pipeline = MedDataPipeline()
    return pipeline.process_file(file_path)


def run_pipeline(ftp_config: Optional[FTPConfig] = None) -> PipelineSummary:
    """
    Run the complete pipeline.
    
    Args:
        ftp_config: Optional FTP configuration
        
    Returns:
        PipelineSummary with all results
    """
    pipeline = MedDataPipeline()
    return pipeline.run(ftp_config)
