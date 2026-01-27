#!/usr/bin/env python3
"""
Quick FTP Configuration Tool

This script helps you quickly set up and test your FTP configuration
without going through the interactive CLI.
"""

import os
import sys


def set_environment():
    """Set FTP environment variables for this session."""
    print("Setting FTP environment variables...")

    # Your working configuration
    os.environ['FTP_HOST'] = '127.0.0.1'
    os.environ['FTP_PORT'] = '21'
    os.environ['FTP_USER'] = 'testuser'
    os.environ['FTP_PASS'] = 'admin'
    os.environ['FTP_SSL'] = 'true'

    print("✅ Environment variables set:")
    print(f"   FTP_HOST = {os.environ['FTP_HOST']}")
    print(f"   FTP_PORT = {os.environ['FTP_PORT']}")
    print(f"   FTP_USER = {os.environ['FTP_USER']}")
    print(f"   FTP_PASS = {os.environ['FTP_PASS']}")
    print(f"   FTP_SSL = {os.environ['FTP_SSL']}")


def test_connection():
    """Test the FTP connection."""
    print("\n" + "="*50)
    print("Testing FTP Connection...")
    print("="*50)

    try:
        from src.config import reset_config, get_config
        from src.ftp_client import FTPClient

        # Reset and reload config
        reset_config()
        config = get_config()

        print(f"Configuration loaded:")
        print(f"  Host: {config.ftp.host}:{config.ftp.port}")
        print(f"  User: {config.ftp.username}")
        print(f"  SSL:  {config.ftp.use_ssl}")

        print("\nAttempting connection...")
        client = FTPClient(config.ftp)
        client.connect()
        print("✅ Connection successful!")

        print("Testing file listing...")
        files = client.list_med_files()
        print(f"✅ Found {len(files)} MED_DATA files")

        if files:
            print("Files found:")
            for file in files[:5]:
                print(f"  • {file}")
            if len(files) > 5:
                print(f"  ... and {len(files) - 5} more")

        client.disconnect()
        print("\n🎉 FTP Configuration is working correctly!")
        return True

    except Exception as e:
        print(f"\n❌ Error: {e}")
        print("\n💡 Make sure your FTP server is running with:")
        print("   • Host: 127.0.0.1")
        print("   • Port: 21")
        print("   • Username: testuser")
        print("   • Password: admin")
        print("   • SSL/TLS enabled")
        return False


def main():
    print("FTP Configuration Quick Setup")
    print("=" * 50)

    # Set environment variables
    set_environment()

    # Test connection
    if test_connection():
        print(f"\n✅ Your FTP client is now configured and working!")
        print(f"\nTo make these settings permanent, add them to your .env file:")
        print(f"echo 'FTP_HOST=127.0.0.1' > .env")
        print(f"echo 'FTP_PORT=21' >> .env")
        print(f"echo 'FTP_USER=testuser' >> .env")
        print(f"echo 'FTP_PASS=admin' >> .env")
        print(f"echo 'FTP_SSL=true' >> .env")

        print(f"\nYou can now run: python main.py")
    else:
        print(f"\n❌ FTP configuration failed. Please check your FTP server setup.")


if __name__ == "__main__":
    main()
