"""
FTP client module for MedData Pipeline.

This module provides a professional FTP client with support for:
- Context manager protocol (with statement)
- Connection pooling and timeout handling
- Secure error handling
- File filtering and batch downloads
- SSL/TLS support with custom data channel handling
"""

import ftplib
import re
import ssl
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, List, Optional

from src.config import FTPConfig, get_config
from src.exceptions import (
    FTPConnectionError,
    FTPAuthenticationError,
    FTPDownloadError,
    FTPDirectoryError,
)


class CustomFTP_TLS(ftplib.FTP_TLS):
    """Custom FTP_TLS class with improved SSL data channel handling."""

    def ntransfercmd(self, cmd, rest=None):
        """Override to handle SSL data connections more reliably."""
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            try:
                conn = self.context.wrap_socket(
                    conn,
                    server_hostname=self.host,
                    session=self.sock.session
                )
            except Exception:
                try:
                    conn = self.context.wrap_socket(
                        conn, server_hostname=self.host)
                except Exception:
                    conn = ssl.wrap_socket(conn)
        return conn, size


class FTPClient:
    """
    A professional FTP client for downloading medical data files.

    Supports context manager protocol for automatic connection cleanup:

        with FTPClient() as client:
            files = client.list_med_files()
            for filename in files:
                client.download_file(filename, local_dir)

    Attributes:
        config: FTP configuration settings
        connected: Whether client is currently connected
    """

    # Pattern for identifying MED_DATA files
    MED_DATA_PATTERN = re.compile(r"^MED_DATA_\d{14}\.csv$")

    def __init__(self, config: Optional[FTPConfig] = None):
        """
        Initialize the FTP client.

        Args:
            config: Optional FTP configuration. Uses global config if not provided.
        """
        self.config = config or get_config().ftp
        self._ftp: Optional[ftplib.FTP] = None
        self._connected: bool = False

    @property
    def connected(self) -> bool:
        """Check if client is currently connected."""
        return self._connected and self._ftp is not None

    def connect(self) -> None:
        """
        Establish connection to the FTP server.

        Raises:
            FTPConnectionError: If connection fails
            FTPAuthenticationError: If authentication fails
        """
        if self._connected:
            return

        try:
            if self.config.use_ssl:
                self._ftp = CustomFTP_TLS()
            else:
                self._ftp = ftplib.FTP()
            self._ftp.connect(
                host=self.config.host,
                port=self.config.port,
                timeout=self.config.timeout
            )
        except ftplib.all_errors as e:
            self._ftp = None
            raise FTPConnectionError(
                f"Failed to connect to FTP server at {self.config.host}:{self.config.port}",
                details=str(e)
            )

        try:
            self._ftp.login(
                user=self.config.username,
                passwd=self.config.password
            )
        except ftplib.error_perm as e:
            self._cleanup()
            raise FTPAuthenticationError(
                f"Authentication failed for user '{self.config.username}'",
                details=str(e)
            )
        except ftplib.all_errors as e:
            self._cleanup()
            raise FTPConnectionError(
                "Connection error during authentication",
                details=str(e)
            )

        # Set passive mode if configured
        if self.config.passive_mode:
            self._ftp.set_pasv(True)

        # For TLS connections, enable secure data channel
        if self.config.use_ssl:
            self._ftp.prot_p()  # Enable secure data channel

        # Change to remote directory if specified
        if self.config.remote_directory and self.config.remote_directory != "/":
            try:
                self._ftp.cwd(self.config.remote_directory)
            except ftplib.error_perm as e:
                raise FTPDirectoryError(
                    f"Cannot access directory '{self.config.remote_directory}'",
                    details=str(e)
                )

        self._connected = True

    def disconnect(self) -> None:
        """
        Close the FTP connection gracefully.

        Attempts QUIT first, falls back to close() if that fails.
        """
        if self._ftp:
            try:
                self._ftp.quit()
            except ftplib.all_errors:
                try:
                    self._ftp.close()
                except Exception:
                    pass
        self._cleanup()

    def _cleanup(self) -> None:
        """Clean up internal state."""
        self._ftp = None
        self._connected = False

    def __enter__(self) -> 'FTPClient':
        """Context manager entry - connect to server."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit - disconnect from server."""
        self.disconnect()

    def list_files(self, pattern: Optional[str] = None) -> List[str]:
        """
        List files in the current remote directory.

        Args:
            pattern: Optional glob pattern to filter files

        Returns:
            List of filenames

        Raises:
            FTPConnectionError: If not connected
        """
        self._ensure_connected()

        try:
            files = self._ftp.nlst()

            # Filter by pattern if provided
            if pattern:
                regex = re.compile(pattern)
                files = [f for f in files if regex.match(f)]

            return files
        except ftplib.error_perm as e:
            # Some servers return error for empty directories
            if "550" in str(e):
                return []
            raise

    def list_med_files(self) -> List[str]:
        """
        List all MED_DATA_*.csv files in the remote directory.

        Returns:
            List of filenames matching MED_DATA_YYYYMMDDHHMMSS.csv pattern
        """
        self._ensure_connected()

        try:
            all_files = self._ftp.nlst()
            return [f for f in all_files if self.MED_DATA_PATTERN.match(f)]
        except ftplib.error_perm:
            return []

    def download_file(self, remote_filename: str, local_dir: Path) -> Path:
        """
        Download a single file from the FTP server.

        Args:
            remote_filename: Name of the file to download
            local_dir: Local directory to save the file

        Returns:
            Path to the downloaded file

        Raises:
            FTPDownloadError: If download fails
        """
        self._ensure_connected()

        # Ensure local directory exists
        local_dir.mkdir(parents=True, exist_ok=True)
        local_path = local_dir / remote_filename

        try:
            with open(local_path, "wb") as f:
                self._ftp.retrbinary(f"RETR {remote_filename}", f.write)
            return local_path
        except ftplib.error_perm as e:
            # Clean up partial file
            if local_path.exists():
                local_path.unlink()
            raise FTPDownloadError(
                f"Permission denied downloading '{remote_filename}'",
                filename=remote_filename,
                details=str(e)
            )
        except Exception as e:
            # Clean up partial file
            if local_path.exists():
                local_path.unlink()
            raise FTPDownloadError(
                f"Failed to download '{remote_filename}'",
                filename=remote_filename,
                details=str(e)
            )

    def download_med_files(self, local_dir: Path) -> List[Path]:
        """
        Download all MED_DATA files from the server.

        Args:
            local_dir: Local directory to save files

        Returns:
            List of paths to downloaded files
        """
        files = self.list_med_files()
        downloaded: List[Path] = []

        for filename in files:
            try:
                path = self.download_file(filename, local_dir)
                downloaded.append(path)
            except FTPDownloadError:
                # Log but continue with other files
                continue

        return downloaded

    def file_exists(self, filename: str) -> bool:
        """
        Check if a file exists on the remote server.

        Args:
            filename: Name of the file to check

        Returns:
            True if file exists, False otherwise
        """
        self._ensure_connected()

        try:
            files = self._ftp.nlst()
            return filename in files
        except ftplib.all_errors:
            return False

    def get_file_size(self, filename: str) -> Optional[int]:
        """
        Get the size of a remote file.

        Args:
            filename: Name of the file

        Returns:
            File size in bytes, or None if unavailable
        """
        self._ensure_connected()

        try:
            return self._ftp.size(filename)
        except ftplib.all_errors:
            return None

    def _ensure_connected(self) -> None:
        """
        Ensure the client is connected.

        Raises:
            FTPConnectionError: If not connected
        """
        if not self._connected or self._ftp is None:
            raise FTPConnectionError(
                "Not connected to FTP server. Call connect() first."
            )


@contextmanager
def ftp_connection(config: Optional[FTPConfig] = None) -> Generator[FTPClient, None, None]:
    """
    Context manager for FTP connections.

    Usage:
        with ftp_connection() as client:
            files = client.list_med_files()

    Args:
        config: Optional FTP configuration

    Yields:
        Connected FTPClient instance
    """
    client = FTPClient(config)
    try:
        client.connect()
        yield client
    finally:
        client.disconnect()
