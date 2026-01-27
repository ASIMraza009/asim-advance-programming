#!/usr/bin/env python3
"""
FTP Server Test Script

This script helps identify and test your FTP server configuration.
Run this to determine the correct settings for your application.
"""

import ftplib
import socket


def test_ftp_connection(host, port, username, password, use_ssl=False):
    """Test FTP connection with given parameters."""
    print(f"\n=== Testing FTP Connection ===")
    print(f"Host: {host}")
    print(f"Port: {port}")
    print(f"Username: {username}")
    print(f"SSL: {use_ssl}")

    try:
        # Test basic connectivity
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10)
        result = sock.connect_ex((host, port))
        if result != 0:
            print(f"❌ Cannot connect to {host}:{port}")
            return False
        sock.close()
        print(f"✅ Socket connection to {host}:{port} successful")

        # Test FTP connection
        if use_ssl:
            ftp = ftplib.FTP_TLS()
        else:
            ftp = ftplib.FTP()

        ftp.connect(host, port, timeout=30)
        print("✅ FTP connection established")

        # Test login
        ftp.login(username, password)
        print("✅ FTP login successful")

        # Test directory listing
        ftp.set_pasv(True)
        if use_ssl:
            ftp.prot_c()  # Try clear data channel

        files = ftp.nlst()
        print(f"✅ Directory listing successful: {len(files)} files")

        ftp.quit()
        print("✅ All tests passed!")
        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def main():
    """Test different FTP configurations."""
    print("FTP Server Configuration Tester")
    print("=" * 40)

    # Test configurations
    configs = [
        # Test your described setup
        ("127.0.0.1", 14148, "testuser", "admin", False),
        # Test standard FTP
        ("127.0.0.1", 21, "testuser", "admin", False),
        # Test with SSL
        ("127.0.0.1", 21, "testuser", "admin", True),
        # Test anonymous
        ("127.0.0.1", 21, "anonymous", "", False),
    ]

    working_configs = []

    for host, port, user, password, ssl in configs:
        if test_ftp_connection(host, port, user, password, ssl):
            working_configs.append((host, port, user, password, ssl))

    print(f"\n=== RESULTS ===")
    if working_configs:
        print("Working configurations found:")
        for i, (host, port, user, password, ssl) in enumerate(working_configs, 1):
            print(f"{i}. Host: {host}, Port: {port}, User: {user}, SSL: {ssl}")
            print(f"   .env settings:")
            print(f"   FTP_HOST={host}")
            print(f"   FTP_PORT={port}")
            print(f"   FTP_USER={user}")
            print(f"   FTP_PASS={password}")
            print(f"   FTP_SSL={'true' if ssl else 'false'}")
            print()
    else:
        print("❌ No working FTP configurations found!")
        print("\nTroubleshooting suggestions:")
        print("1. Verify your FTP server is running")
        print("2. Check the port number")
        print("3. Verify username/password")
        print("4. Check firewall settings")


if __name__ == "__main__":
    main()
