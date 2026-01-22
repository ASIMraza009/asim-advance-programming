"""
Error logger module for MedData Pipeline.

This module provides a thread-safe singleton error logger that:
- Generates unique GUIDs for each error (via external API or locally)
- Logs errors to a JSONL file
- Integrates with the Storage system for database logging
"""

import json
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import requests

from src.config import LoggingConfig, get_config
from src.models import ErrorLogEntry


class ErrorLogger:
    """
    Thread-safe singleton error logger.
    
    This logger ensures that all error logging goes through a single instance,
    preventing race conditions and maintaining consistent GUID generation.
    
    Features:
    - External GUID generation via UUID API
    - Fallback to local UUID generation
    - JSONL file logging for easy parsing
    - Thread-safe singleton pattern
    
    Usage:
        logger = ErrorLogger.get_instance()
        guid = logger.log_error(file_path, errors)
    """
    
    _instance: Optional['ErrorLogger'] = None
    _lock: threading.Lock = threading.Lock()
    
    def __new__(cls, config: Optional[LoggingConfig] = None):
        """Ensure only one instance exists (singleton pattern)."""
        with cls._lock:
            if cls._instance is None:
                instance = super().__new__(cls)
                instance._initialized = False
                cls._instance = instance
            return cls._instance
    
    def __init__(self, config: Optional[LoggingConfig] = None):
        """
        Initialize the error logger.
        
        Args:
            config: Optional logging configuration
        """
        # Prevent re-initialization
        if self._initialized:
            return
        
        self._config = config or get_config().logging
        self._paths = get_config().paths
        
        # Ensure log directory exists
        self._paths.logs_dir.mkdir(parents=True, exist_ok=True)
        
        # Log file path
        self._log_file = self._paths.logs_dir / self._config.error_log_filename
        
        self._initialized = True
    
    @classmethod
    def get_instance(cls, config: Optional[LoggingConfig] = None) -> 'ErrorLogger':
        """
        Get the singleton instance of the error logger.
        
        Args:
            config: Optional logging configuration
            
        Returns:
            The ErrorLogger singleton instance
        """
        return cls(config)
    
    @classmethod
    def reset_instance(cls) -> None:
        """Reset the singleton instance (useful for testing)."""
        with cls._lock:
            cls._instance = None
    
    def log_error(
        self,
        file_path: Path,
        errors: List[str],
        md5_hash: Optional[str] = None,
        use_external_guid: Optional[bool] = None
    ) -> str:
        """
        Log validation errors for a file.
        
        Args:
            file_path: Path to the file with errors
            errors: List of error messages
            md5_hash: Optional pre-computed MD5 hash
            use_external_guid: Override config setting for GUID generation
            
        Returns:
            The generated GUID for this error entry
        """
        # Determine whether to use external GUID
        use_external = use_external_guid if use_external_guid is not None else self._config.use_external_guid
        
        # Generate GUID
        guid = self._generate_guid(use_external)
        
        # Create log entry
        entry = ErrorLogEntry(
            guid=guid,
            filename=file_path.name,
            md5_hash=md5_hash,
            errors=errors,
            timestamp=datetime.utcnow(),
            file_path=str(file_path)
        )
        
        # Write to JSONL file
        self._write_to_file(entry)
        
        return guid
    
    def _generate_guid(self, use_external: bool = True) -> str:
        """
        Generate a unique GUID.
        
        Args:
            use_external: Whether to try external API first
            
        Returns:
            A unique GUID string
        """
        if use_external:
            guid = self._fetch_external_guid()
            if guid:
                return guid
        
        # Fallback to local generation
        return str(uuid.uuid4())
    
    def _fetch_external_guid(self) -> Optional[str]:
        """
        Fetch a GUID from the external API.
        
        Returns:
            GUID string if successful, None otherwise
        """
        try:
            response = requests.get(
                self._config.uuid_api_url,
                timeout=self._config.uuid_api_timeout
            )
            
            if response.status_code == 200:
                data = response.json()
                # API returns array like ["uuid-string"]
                if isinstance(data, list) and len(data) > 0:
                    return data[0]
        except (requests.RequestException, json.JSONDecodeError, IndexError):
            pass
        
        return None
    
    def _write_to_file(self, entry: ErrorLogEntry) -> None:
        """
        Write an error entry to the JSONL log file.
        
        Args:
            entry: The error log entry to write
        """
        with self._lock:
            try:
                with open(self._log_file, "a", encoding="utf-8") as f:
                    f.write(json.dumps(entry.to_dict()) + "\n")
            except IOError:
                # Silently fail - logging should not break the pipeline
                pass
    
    def get_recent_errors(self, limit: int = 10) -> List[ErrorLogEntry]:
        """
        Read recent errors from the log file.
        
        Args:
            limit: Maximum number of entries to return
            
        Returns:
            List of ErrorLogEntry objects (most recent first)
        """
        entries: List[ErrorLogEntry] = []
        
        if not self._log_file.exists():
            return entries
        
        try:
            with open(self._log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            # Read from end of file
            for line in reversed(lines):
                if len(entries) >= limit:
                    break
                
                line = line.strip()
                if not line:
                    continue
                
                try:
                    data = json.loads(line)
                    entry = ErrorLogEntry(
                        guid=data.get("guid", ""),
                        filename=data.get("filename", ""),
                        md5_hash=data.get("md5_hash"),
                        errors=data.get("errors", []),
                        timestamp=datetime.fromisoformat(data.get("timestamp", "")),
                        file_path=data.get("file_path")
                    )
                    entries.append(entry)
                except (json.JSONDecodeError, ValueError):
                    continue
        except IOError:
            pass
        
        return entries
    
    def get_error_by_guid(self, guid: str) -> Optional[ErrorLogEntry]:
        """
        Find an error entry by its GUID.
        
        Args:
            guid: The GUID to search for
            
        Returns:
            ErrorLogEntry if found, None otherwise
        """
        if not self._log_file.exists():
            return None
        
        try:
            with open(self._log_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    
                    try:
                        data = json.loads(line)
                        if data.get("guid") == guid:
                            return ErrorLogEntry(
                                guid=data.get("guid", ""),
                                filename=data.get("filename", ""),
                                md5_hash=data.get("md5_hash"),
                                errors=data.get("errors", []),
                                timestamp=datetime.fromisoformat(data.get("timestamp", "")),
                                file_path=data.get("file_path")
                            )
                    except (json.JSONDecodeError, ValueError):
                        continue
        except IOError:
            pass
        
        return None
    
    def get_total_error_count(self) -> int:
        """
        Count total number of error entries in the log file.
        
        Returns:
            Total number of error entries
        """
        if not self._log_file.exists():
            return 0
        
        try:
            with open(self._log_file, "r", encoding="utf-8") as f:
                return sum(1 for line in f if line.strip())
        except IOError:
            return 0
    
    def clear_logs(self) -> None:
        """Clear all error logs (useful for testing)."""
        try:
            if self._log_file.exists():
                self._log_file.unlink()
        except IOError:
            pass


# Convenience function for quick access
def log_error(
    file_path: Path,
    errors: List[str],
    md5_hash: Optional[str] = None
) -> str:
    """
    Convenience function to log an error.
    
    Args:
        file_path: Path to the file with errors
        errors: List of error messages
        md5_hash: Optional pre-computed MD5 hash
        
    Returns:
        The generated GUID
    """
    logger = ErrorLogger.get_instance()
    return logger.log_error(file_path, errors, md5_hash)
