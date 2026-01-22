"""
Storage module for MedData Pipeline.

This module handles:
- File archiving with date-based folder structure
- SQLite database for tracking processed files
- MD5 hash calculation for deduplication
- File operations (copy, move, delete)
"""

import hashlib
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from src.config import PathConfig, get_config
from src.exceptions import (
    DatabaseError,
    DuplicateFileError,
    FileArchiveError,
    StorageError,
)
from src.models import FileInfo, ProcessingStatus


class Storage:
    """
    Handles file storage, archiving, and database operations.
    
    Features:
    - Organized file archiving (YYYY/MM/DD structure)
    - SQLite tracking of processed files
    - MD5-based duplicate detection
    - Rejected file management
    
    Attributes:
        paths: Path configuration
        db_path: Path to SQLite database
    """
    
    # Database schema
    DB_SCHEMA = """
        CREATE TABLE IF NOT EXISTS processed_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            md5_hash TEXT UNIQUE NOT NULL,
            original_path TEXT,
            archive_path TEXT,
            file_size INTEGER,
            status TEXT DEFAULT 'processed',
            processed_at TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE TABLE IF NOT EXISTS error_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            md5_hash TEXT,
            guid TEXT,
            errors TEXT NOT NULL,
            rejected_path TEXT,
            logged_at TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE INDEX IF NOT EXISTS idx_processed_md5 ON processed_files(md5_hash);
        CREATE INDEX IF NOT EXISTS idx_processed_filename ON processed_files(filename);
        CREATE INDEX IF NOT EXISTS idx_errors_guid ON error_logs(guid);
    """
    
    def __init__(self, paths: Optional[PathConfig] = None):
        """
        Initialize the storage manager.
        
        Args:
            paths: Optional path configuration. Uses global config if not provided.
        """
        self.paths = paths or get_config().paths
        self.db_path = self.paths.database_path
        
        # Ensure directories exist
        self.paths.ensure_directories()
        
        # Initialize database
        self._init_database()
    
    def _init_database(self) -> None:
        """Initialize the SQLite database with schema."""
        try:
            with self._get_connection() as conn:
                conn.executescript(self.DB_SCHEMA)
                conn.commit()
        except sqlite3.Error as e:
            raise DatabaseError(f"Failed to initialize database", details=str(e))
    
    def _get_connection(self) -> sqlite3.Connection:
        """
        Get a database connection.
        
        Returns:
            SQLite connection object
        """
        return sqlite3.connect(str(self.db_path))
    
    # =========================================================================
    # MD5 Hash Operations
    # =========================================================================
    
    def compute_md5(self, file_path: Path) -> str:
        """
        Compute MD5 hash of a file.
        
        Args:
            file_path: Path to the file
            
        Returns:
            MD5 hash as hexadecimal string
            
        Raises:
            StorageError: If file cannot be read
        """
        try:
            hasher = hashlib.md5()
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except IOError as e:
            raise StorageError(f"Cannot compute MD5 for {file_path}", details=str(e))
    
    def is_duplicate(self, file_path: Path) -> bool:
        """
        Check if a file has already been processed (by MD5 hash).
        
        Args:
            file_path: Path to the file to check
            
        Returns:
            True if file has been processed before
        """
        try:
            md5 = self.compute_md5(file_path)
            return self.is_hash_seen(md5)
        except StorageError:
            return False
    
    def is_hash_seen(self, md5_hash: str) -> bool:
        """
        Check if an MD5 hash exists in the database.
        
        Args:
            md5_hash: The MD5 hash to check
            
        Returns:
            True if hash exists in processed files
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT 1 FROM processed_files WHERE md5_hash = ?",
                (md5_hash,)
            )
            return cursor.fetchone() is not None
    
    # =========================================================================
    # Archive Operations
    # =========================================================================
    
    def archive_file(self, source_path: Path) -> Path:
        """
        Archive a valid file to the date-organized archive directory.
        
        Files are stored in: archive/YYYY/MM/DD/filename
        
        Args:
            source_path: Path to the file to archive
            
        Returns:
            Path to the archived file
            
        Raises:
            DuplicateFileError: If file has already been processed
            FileArchiveError: If archiving fails
        """
        # Check for duplicates
        md5 = self.compute_md5(source_path)
        if self.is_hash_seen(md5):
            raise DuplicateFileError(
                f"File has already been processed",
                filename=source_path.name,
                md5=md5
            )
        
        # Create date-based archive path
        now = datetime.utcnow()
        archive_subdir = self.paths.archive_dir / now.strftime("%Y/%m/%d")
        archive_subdir.mkdir(parents=True, exist_ok=True)
        
        dest_path = archive_subdir / source_path.name
        
        # Handle filename conflicts
        if dest_path.exists():
            timestamp = now.strftime("%H%M%S")
            stem = source_path.stem
            suffix = source_path.suffix
            dest_path = archive_subdir / f"{stem}_{timestamp}{suffix}"
        
        try:
            shutil.copy2(source_path, dest_path)
        except IOError as e:
            raise FileArchiveError(
                f"Failed to archive file {source_path.name}",
                details=str(e)
            )
        
        # Record in database
        self._record_processed_file(source_path, dest_path, md5)
        
        return dest_path
    
    def _record_processed_file(
        self,
        source_path: Path,
        archive_path: Path,
        md5_hash: str
    ) -> None:
        """Record a processed file in the database."""
        try:
            with self._get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO processed_files 
                    (filename, md5_hash, original_path, archive_path, file_size, status, processed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        source_path.name,
                        md5_hash,
                        str(source_path),
                        str(archive_path),
                        source_path.stat().st_size if source_path.exists() else 0,
                        ProcessingStatus.ARCHIVED.value,
                        datetime.utcnow().isoformat()
                    )
                )
                conn.commit()
        except sqlite3.IntegrityError:
            # Duplicate - already recorded
            pass
        except sqlite3.Error as e:
            raise DatabaseError(f"Failed to record processed file", details=str(e))
    
    # =========================================================================
    # Rejected File Operations
    # =========================================================================
    
    def reject_file(
        self,
        source_path: Path,
        errors: List[str],
        guid: Optional[str] = None
    ) -> Path:
        """
        Move an invalid file to the rejected directory.
        
        Files are stored in: rejected/YYYY/MM/DD/filename
        
        Args:
            source_path: Path to the file to reject
            errors: List of validation errors
            guid: Optional GUID for error tracking
            
        Returns:
            Path to the rejected file
        """
        # Create date-based rejected path
        now = datetime.utcnow()
        rejected_subdir = self.paths.rejected_dir / now.strftime("%Y/%m/%d")
        rejected_subdir.mkdir(parents=True, exist_ok=True)
        
        dest_path = rejected_subdir / source_path.name
        
        # Handle filename conflicts
        if dest_path.exists():
            timestamp = now.strftime("%H%M%S")
            stem = source_path.stem
            suffix = source_path.suffix
            dest_path = rejected_subdir / f"{stem}_{timestamp}{suffix}"
        
        try:
            shutil.copy2(source_path, dest_path)
        except IOError as e:
            raise FileArchiveError(
                f"Failed to reject file {source_path.name}",
                details=str(e)
            )
        
        # Record error in database
        self._record_error(source_path, errors, dest_path, guid)
        
        # Create accompanying .log file
        self._create_error_log_file(dest_path, errors, guid)
        
        return dest_path
    
    def _record_error(
        self,
        source_path: Path,
        errors: List[str],
        rejected_path: Path,
        guid: Optional[str]
    ) -> None:
        """Record an error in the database."""
        try:
            md5 = None
            try:
                md5 = self.compute_md5(source_path)
            except StorageError:
                pass
            
            with self._get_connection() as conn:
                conn.execute(
                    """
                    INSERT INTO error_logs 
                    (filename, md5_hash, guid, errors, rejected_path, logged_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        source_path.name,
                        md5,
                        guid,
                        "\n".join(errors),
                        str(rejected_path),
                        datetime.utcnow().isoformat()
                    )
                )
                conn.commit()
        except sqlite3.Error as e:
            # Log but don't fail
            pass
    
    def _create_error_log_file(
        self,
        file_path: Path,
        errors: List[str],
        guid: Optional[str]
    ) -> Path:
        """Create a .log file alongside the rejected file."""
        log_path = file_path.with_suffix(".log")
        
        try:
            with open(log_path, "w", encoding="utf-8") as f:
                f.write(f"GUID: {guid or 'N/A'}\n")
                f.write(f"Timestamp: {datetime.utcnow().isoformat()}\n")
                f.write(f"File: {file_path.name}\n")
                f.write("-" * 40 + "\n")
                f.write("Validation Errors:\n")
                for i, error in enumerate(errors, 1):
                    f.write(f"  {i}. {error}\n")
            return log_path
        except IOError:
            return log_path
    
    # =========================================================================
    # Query Operations
    # =========================================================================
    
    def get_processed_count(self) -> int:
        """Get the total number of processed files."""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM processed_files")
            return cursor.fetchone()[0]
    
    def get_error_count(self) -> int:
        """Get the total number of error logs."""
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM error_logs")
            return cursor.fetchone()[0]
    
    def get_recent_errors(self, limit: int = 10) -> List[Tuple]:
        """
        Get recent error logs.
        
        Args:
            limit: Maximum number of records to return
            
        Returns:
            List of tuples (filename, guid, errors, logged_at)
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT filename, guid, errors, logged_at
                FROM error_logs
                ORDER BY logged_at DESC
                LIMIT ?
                """,
                (limit,)
            )
            return cursor.fetchall()
    
    def get_file_by_hash(self, md5_hash: str) -> Optional[Tuple]:
        """
        Get processed file info by MD5 hash.
        
        Args:
            md5_hash: The MD5 hash to look up
            
        Returns:
            Tuple of file info or None
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM processed_files WHERE md5_hash = ?",
                (md5_hash,)
            )
            return cursor.fetchone()
    
    # =========================================================================
    # Cleanup Operations
    # =========================================================================
    
    def cleanup_incoming(self) -> int:
        """
        Remove all files from the incoming directory.
        
        Returns:
            Number of files removed
        """
        count = 0
        for file_path in self.paths.incoming_dir.glob("*"):
            if file_path.is_file():
                try:
                    file_path.unlink()
                    count += 1
                except IOError:
                    pass
        return count
