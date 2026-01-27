#!/usr/bin/env python3
"""
Advanced FTP SSL Test

This script tests various SSL FTP configurations to find one that works.
"""

import ftplib
import ssl
import socket


class CustomFTP_TLS(ftplib.FTP_TLS):
    """Custom FTP_TLS class with better SSL handling."""

    def ntransfercmd(self, cmd, rest=None):
        """Override to handle SSL data connections better."""
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            # Try different SSL wrapping approaches
            try:
                conn = self.context.wrap_socket(
                    conn,
                    server_hostname=self.host,
                    session=self.sock.session  # Reuse SSL session
                )
            except Exception:
                try:
                    # Alternative approach without session reuse
                    conn = self.context.wrap_socket(
                        conn, server_hostname=self.host)
                except Exception:
                    # Last resort - basic SSL wrap
                    conn = ssl.wrap_socket(conn)
        return conn, size


def test_custom_ftp_ssl():
    """Test with custom FTP SSL implementation."""
    print("Testing Custom FTP_TLS implementation...")
    try:
        ftp = CustomFTP_TLS()
        ftp.connect('127.0.0.1', 21, timeout=30)
        ftp.login('testuser', 'admin')
        ftp.set_pasv(True)
        ftp.prot_p()  # Enable SSL for data channel

        files = ftp.nlst()
        print(f"✅ Success with custom SSL! Files: {len(files)}")
        print("First few files:", files[:5] if files else "No files")
        ftp.quit()
        return True
    except Exception as e:
        print(f"❌ Custom SSL error: {e}")
        return False


def test_ftplib_tls_variations():
    """Test different FTP_TLS configurations."""

    print("Testing FTP_TLS without prot_p...")
    try:
        ftp = ftplib.FTP_TLS()
        ftp.connect('127.0.0.1', 21)
        ftp.login('testuser', 'admin')
        ftp.set_pasv(True)
        # Don't call prot_p(), use unencrypted data channel
        files = ftp.nlst()
        print(f"✅ Success without prot_p! Files: {len(files)}")
        ftp.quit()
        return True
    except Exception as e:
        print(f"❌ Error without prot_p: {e}")

    print("Testing with explicit SSL context...")
    try:
        # Create a custom SSL context
        context = ssl.create_default_context()
        context.set_ciphers('DEFAULT')
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE

        ftp = ftplib.FTP_TLS(context=context)
        ftp.connect('127.0.0.1', 21)
        ftp.login('testuser', 'admin')
        ftp.set_pasv(True)
        ftp.prot_p()

        files = ftp.nlst()
        print(f"✅ Success with custom context! Files: {len(files)}")
        ftp.quit()
        return True
    except Exception as e:
        print(f"❌ Error with custom context: {e}")

    return False


def main():
    print("Advanced FTP SSL Configuration Test")
    print("=" * 40)

    # Test custom implementation
    if test_custom_ftp_ssl():
        print("\n🎉 Found working configuration with custom FTP_TLS!")
        return

    # Test variations
    if test_ftplib_tls_variations():
        print("\n🎉 Found working configuration with standard FTP_TLS!")
        return

    print("\n❌ Unable to establish working SSL FTP connection")
    print("\nYour FTP server appears to require SSL but has data channel issues.")
    print("Recommendations:")
    print("1. Check if your FTP server supports AUTH TLS with clear data channels")
    print("2. Consider configuring the FTP server to allow insecure data channels")
    print("3. Use a different FTP server that's more compatible with Python ftplib")


if __name__ == "__main__":
    main()
