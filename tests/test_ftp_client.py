"""
Tests for the FTP client module.

This module contains tests for FTPClient functionality using mocks
to avoid requiring an actual FTP server.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.config import FTPConfig
from src.ftp_client import FTPClient, ftp_connection
from src.exceptions import (
    FTPConnectionError,
    FTPAuthenticationError,
    FTPDownloadError,
    FTPDirectoryError,
)


class TestFTPClient:
    """Tests for FTPClient class."""
    
    @pytest.fixture
    def ftp_config(self):
        """Create a test FTP configuration."""
        return FTPConfig(
            host="test.server.com",
            port=21,
            username="testuser",
            password="testpass",
            remote_directory="/data"
        )
    
    @pytest.fixture
    def mock_ftp(self):
        """Create a mock FTP object."""
        with patch("ftplib.FTP") as mock:
            mock_instance = MagicMock()
            mock.return_value = mock_instance
            yield mock_instance
    
    def test_connect_success(self, ftp_config, mock_ftp):
        """Test successful FTP connection."""
        client = FTPClient(ftp_config)
        
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            
            client.connect()
            
            assert client.connected
            mock_instance.connect.assert_called_once_with(
                host="test.server.com",
                port=21,
                timeout=ftp_config.timeout
            )
            mock_instance.login.assert_called_once_with(
                user="testuser",
                passwd="testpass"
            )
    
    def test_connect_failure(self, ftp_config):
        """Test FTP connection failure handling."""
        import ftplib
        
        client = FTPClient(ftp_config)
        
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            mock_instance.connect.side_effect = ftplib.error_temp("Connection refused")
            
            with pytest.raises(FTPConnectionError):
                client.connect()
            
            assert not client.connected
    
    def test_connect_auth_failure(self, ftp_config):
        """Test FTP authentication failure handling."""
        import ftplib
        
        client = FTPClient(ftp_config)
        
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            mock_instance.login.side_effect = ftplib.error_perm("530 Login incorrect")
            
            with pytest.raises(FTPAuthenticationError):
                client.connect()
    
    def test_disconnect(self, ftp_config):
        """Test FTP disconnection."""
        client = FTPClient(ftp_config)
        
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            
            client.connect()
            client.disconnect()
            
            assert not client.connected
            mock_instance.quit.assert_called_once()
    
    def test_list_med_files(self, ftp_config):
        """Test listing MED_DATA files."""
        client = FTPClient(ftp_config)
        
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            mock_instance.nlst.return_value = [
                "MED_DATA_20230603140104.csv",
                "MED_DATA_20230603140105.csv",
                "other_file.txt",
                "README.md"
            ]
            
            client.connect()
            files = client.list_med_files()
            
            assert len(files) == 2
            assert "MED_DATA_20230603140104.csv" in files
            assert "MED_DATA_20230603140105.csv" in files
            assert "other_file.txt" not in files
    
    def test_download_file(self, ftp_config, tmp_path):
        """Test downloading a file."""
        client = FTPClient(ftp_config)
        
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            
            # Simulate file download by writing to the callback
            def mock_retrbinary(cmd, callback):
                callback(b"test,data\n")
                callback(b"more,data\n")
            
            mock_instance.retrbinary = mock_retrbinary
            
            client.connect()
            local_path = client.download_file("test.csv", tmp_path)
            
            assert local_path.exists()
            assert local_path.name == "test.csv"
            content = local_path.read_text()
            assert "test,data" in content
    
    def test_download_file_failure(self, ftp_config, tmp_path):
        """Test download failure handling."""
        import ftplib
        
        client = FTPClient(ftp_config)
        
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            mock_instance.retrbinary.side_effect = ftplib.error_perm("550 File not found")
            
            client.connect()
            
            with pytest.raises(FTPDownloadError):
                client.download_file("nonexistent.csv", tmp_path)
    
    def test_context_manager(self, ftp_config):
        """Test using FTPClient as context manager."""
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            
            with FTPClient(ftp_config) as client:
                assert client.connected
            
            # Should be disconnected after context
            mock_instance.quit.assert_called()
    
    def test_file_exists(self, ftp_config):
        """Test checking if file exists on server."""
        client = FTPClient(ftp_config)
        
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            mock_instance.nlst.return_value = ["file1.csv", "file2.csv"]
            
            client.connect()
            
            assert client.file_exists("file1.csv")
            assert not client.file_exists("nonexistent.csv")
    
    def test_ensure_connected_error(self, ftp_config):
        """Test that operations fail if not connected."""
        client = FTPClient(ftp_config)
        
        with pytest.raises(FTPConnectionError):
            client.list_med_files()
    
    def test_not_connected_property(self, ftp_config):
        """Test connected property when not connected."""
        client = FTPClient(ftp_config)
        assert not client.connected


class TestFTPConnectionContextManager:
    """Tests for ftp_connection context manager function."""
    
    def test_ftp_connection_success(self):
        """Test the ftp_connection context manager."""
        config = FTPConfig(host="test.server.com")
        
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            
            with ftp_connection(config) as client:
                assert client.connected
            
            mock_instance.quit.assert_called()
    
    def test_ftp_connection_exception_cleanup(self):
        """Test that connection is cleaned up on exception."""
        config = FTPConfig(host="test.server.com")
        
        with patch("ftplib.FTP") as mock_ftp_class:
            mock_instance = MagicMock()
            mock_ftp_class.return_value = mock_instance
            
            try:
                with ftp_connection(config) as client:
                    raise ValueError("Test error")
            except ValueError:
                pass
            
            # Should still call quit
            mock_instance.quit.assert_called()
