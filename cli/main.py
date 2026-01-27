"""
Command Line Interface for MedData Pipeline.

This module provides a user-friendly CLI for interacting with the
MedData processing pipeline.
"""

from tools.generate_samples import SampleGenerator
from src.storage import Storage
from src.pipeline import MedDataPipeline
from src.exceptions import FTPError, PipelineError
from src.error_logger import ErrorLogger
from src.config import FTPConfig, get_config
import argparse
import sys
from getpass import getpass
from pathlib import Path
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))


class CLIColors:
    """ANSI color codes for terminal output."""

    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    ENDC = "\033[0m"
    BOLD = "\033[1m"

    @classmethod
    def disable(cls):
        """Disable colors (for non-terminal output)."""
        cls.HEADER = ""
        cls.BLUE = ""
        cls.CYAN = ""
        cls.GREEN = ""
        cls.YELLOW = ""
        cls.RED = ""
        cls.ENDC = ""
        cls.BOLD = ""


def print_header(text: str) -> None:
    """Print a styled header."""
    print(f"\n{CLIColors.BOLD}{CLIColors.CYAN}{'=' * 50}{CLIColors.ENDC}")
    print(f"{CLIColors.BOLD}{CLIColors.CYAN}{text.center(50)}{CLIColors.ENDC}")
    print(f"{CLIColors.BOLD}{CLIColors.CYAN}{'=' * 50}{CLIColors.ENDC}\n")


def print_success(text: str) -> None:
    """Print a success message."""
    print(f"{CLIColors.GREEN}✓ {text}{CLIColors.ENDC}")


def print_error(text: str) -> None:
    """Print an error message."""
    print(f"{CLIColors.RED}✗ {text}{CLIColors.ENDC}")


def print_warning(text: str) -> None:
    """Print a warning message."""
    print(f"{CLIColors.YELLOW}⚠ {text}{CLIColors.ENDC}")


def print_info(text: str) -> None:
    """Print an info message."""
    print(f"{CLIColors.BLUE}ℹ {text}{CLIColors.ENDC}")


class MedDataCLI:
    """
    Interactive command-line interface for MedData Pipeline.

    Provides menu-driven access to pipeline functionality:
    - Generate sample files
    - Validate local files
    - Download from FTP
    - Run complete pipeline
    - View error logs
    """

    def __init__(self):
        """Initialize the CLI."""
        self.config = get_config()
        self.pipeline = MedDataPipeline(self.config)
        self.storage = Storage(self.config.paths)
        self.sample_generator = SampleGenerator()

    def run(self) -> None:
        """Run the interactive CLI loop."""
        print_header("MedData CSV Processing Pipeline")

        while True:
            self._show_menu()
            choice = input("\nEnter your choice (1-7): ").strip()

            try:
                if choice == "1":
                    self._generate_samples()
                elif choice == "2":
                    self._validate_local()
                elif choice == "3":
                    self._download_from_ftp()
                elif choice == "4":
                    self._run_full_pipeline()
                elif choice == "5":
                    self._view_error_logs()
                elif choice == "6":
                    self._test_ftp_connection()
                elif choice == "7":
                    print_info("Goodbye!")
                    break
                else:
                    print_error("Invalid choice. Please enter 1-7.")
            except KeyboardInterrupt:
                print("\n")
                print_warning("Operation cancelled.")
            except Exception as e:
                print_error(f"An error occurred: {e}")

    def _show_menu(self) -> None:
        """Display the main menu."""
        print(f"\n{CLIColors.BOLD}Main Menu:{CLIColors.ENDC}")
        print("-" * 30)
        print("1. Generate Sample Files")
        print("2. Validate Local Files")
        print("3. Download from FTP Server")
        print("4. Run Full Pipeline")
        print("5. View Error Logs")
        print("6. Test FTP Connection")
        print("7. Exit")

    def _generate_samples(self) -> None:
        """Generate sample CSV files for testing."""
        print_header("Generate Sample Files")

        target_dir = self.config.paths.incoming_dir
        print_info(f"Target directory: {target_dir}")

        print("\nGenerating sample files...")
        files = self.sample_generator.generate_all(target_dir)

        print(
            f"\n{CLIColors.GREEN}Generated {len(files)} sample files:{CLIColors.ENDC}")
        for file_path in files:
            print(f"  • {file_path.name}")

        print_success("Sample files generated successfully!")

    def _validate_local(self) -> None:
        """Validate CSV files in the incoming directory."""
        print_header("Validate Local Files")

        source_dir = self.config.paths.incoming_dir
        print_info(f"Scanning directory: {source_dir}")

        files = list(source_dir.glob("*.csv"))

        if not files:
            print_warning("No CSV files found in the incoming directory.")
            print_info(f"Add files to: {source_dir}")
            return

        print(f"\nFound {len(files)} CSV files. Validating...\n")

        valid_count = 0
        invalid_count = 0

        for file_path in files:
            result = self.pipeline.validate_only(file_path)

            if result.is_valid:
                print_success(f"{file_path.name} - Valid")
                valid_count += 1
            else:
                print_error(f"{file_path.name} - Invalid")
                for error in result.errors:
                    print(f"    • {error}")
                invalid_count += 1

        print(f"\n{CLIColors.BOLD}Summary:{CLIColors.ENDC}")
        print(f"  Valid:   {valid_count}")
        print(f"  Invalid: {invalid_count}")

    def _download_from_ftp(self) -> None:
        """Download files from FTP server."""
        print_header("Download from FTP Server")

        # Get current config defaults
        current_config = get_config().ftp

        print(
            "Enter FTP connection details (press Enter to use defaults from environment):")
        print(
            f"  Current defaults: {current_config.host}:{current_config.port}, user={current_config.username}, ssl={current_config.use_ssl}")
        print()

        host = input(f"  Host [{current_config.host}]: ").strip(
        ) or current_config.host
        port = input(f"  Port [{current_config.port}]: ").strip() or str(
            current_config.port)
        username = input(f"  Username [{current_config.username}]: ").strip(
        ) or current_config.username
        password = getpass(
            f"  Password [{'*' * len(current_config.password) if current_config.password else 'none'}]: ") or current_config.password
        remote_dir = input(f"  Remote directory [{current_config.remote_directory}]: ").strip(
        ) or current_config.remote_directory
        use_ssl = input(
            f"  Use SSL [{current_config.use_ssl}] (y/n): ").strip().lower()

        if use_ssl in ('y', 'yes', 'true', '1'):
            use_ssl = True
        elif use_ssl in ('n', 'no', 'false', '0'):
            use_ssl = False
        else:
            use_ssl = current_config.use_ssl

        ftp_config = FTPConfig(
            host=host,
            port=int(port),
            username=username,
            password=password,
            remote_directory=remote_dir,
            use_ssl=use_ssl
        )

        print_info(f"Connecting to {host}:{port}...")

        try:
            from src.ftp_client import FTPClient

            with FTPClient(ftp_config) as client:
                print_success("Connected to FTP server!")

                files = client.list_med_files()

                if not files:
                    print_warning(
                        "No MED_DATA_*.csv files found on the server.")
                    return

                print(f"\nFound {len(files)} files. Downloading...\n")

                incoming_dir = self.config.paths.incoming_dir
                for filename in files:
                    local_path = client.download_file(filename, incoming_dir)
                    print_success(f"Downloaded: {filename}")

                print(
                    f"\n{CLIColors.GREEN}Download complete! Files saved to:{CLIColors.ENDC}")
                print(f"  {incoming_dir}")

        except FTPError as e:
            print_error(f"FTP Error: {e}")

    def _run_full_pipeline(self) -> None:
        """Run the complete pipeline (validate and archive local files)."""
        print_header("Run Full Pipeline")

        source_dir = self.config.paths.incoming_dir
        files = list(source_dir.glob("*.csv"))

        if not files:
            print_warning("No CSV files found in the incoming directory.")
            print_info(
                "Use option 1 to generate samples or option 3 to download from FTP.")
            return

        print(f"Processing {len(files)} files...\n")

        summary = self.pipeline.run_local()

        # Display results
        print(f"\n{CLIColors.BOLD}Pipeline Results:{CLIColors.ENDC}")
        print("-" * 40)

        for result in summary.results:
            if result.is_successful:
                print_success(f"{result.filename}")
                print(f"    → Archived to: {result.destination_path}")
            else:
                print_error(f"{result.filename}")
                if result.error_guid:
                    print(f"    GUID: {result.error_guid}")
                if result.destination_path:
                    print(f"    → Rejected to: {result.destination_path}")
                if result.validation_result:
                    for error in result.validation_result.errors[:3]:
                        print(f"    • {error}")
                    if len(result.validation_result.errors) > 3:
                        print(
                            f"    • ... and {len(result.validation_result.errors) - 3} more errors")

        print(f"\n{CLIColors.BOLD}Summary:{CLIColors.ENDC}")
        print(f"  Total:      {summary.total_files}")
        print(
            f"  Successful: {CLIColors.GREEN}{summary.successful}{CLIColors.ENDC}")
        print(f"  Failed:     {CLIColors.RED}{summary.failed}{CLIColors.ENDC}")
        if summary.duration_seconds:
            print(f"  Duration:   {summary.duration_seconds:.2f} seconds")

    def _test_ftp_connection(self) -> None:
        """Test FTP connection with current configuration."""
        print_header("Test FTP Connection")

        config = get_config().ftp
        print(f"Testing connection with current configuration:")
        print(f"  Host: {config.host}")
        print(f"  Port: {config.port}")
        print(f"  Username: {config.username}")
        print(f"  SSL: {config.use_ssl}")
        print()

        try:
            from src.ftp_client import FTPClient

            print_info("Attempting connection...")
            with FTPClient(config) as client:
                print_success("✅ Connection successful!")

                print_info("Testing directory listing...")
                files = client.list_med_files()
                print_success(f"✅ Directory listing successful!")
                print(f"  Found {len(files)} MED_DATA files")

                if files:
                    print("  Files:")
                    for file in files[:5]:  # Show first 5 files
                        print(f"    • {file}")
                    if len(files) > 5:
                        print(f"    ... and {len(files) - 5} more files")
                else:
                    print_warning("  No MED_DATA_*.csv files found")

        except FTPError as e:
            print_error(f"❌ FTP Error: {e}")
            print()
            print("💡 Troubleshooting tips:")
            print("   • Check if your FTP server is running")
            print("   • Verify host and port in .env file")
            print("   • Confirm username and password")
            print("   • Check SSL settings")
        except Exception as e:
            print_error(f"❌ Unexpected error: {e}")

    def _view_error_logs(self) -> None:
        """View recent error logs."""
        print_header("Recent Error Logs")

        error_logger = ErrorLogger.get_instance()
        errors = error_logger.get_recent_errors(limit=10)

        if not errors:
            print_info("No error logs found.")
            return

        print(f"Showing {len(errors)} most recent errors:\n")

        for entry in errors:
            print(f"{CLIColors.BOLD}GUID: {entry.guid}{CLIColors.ENDC}")
            print(f"  File:      {entry.filename}")
            print(f"  Timestamp: {entry.timestamp}")
            print(f"  Errors:")
            for error in entry.errors[:3]:
                print(f"    • {error}")
            if len(entry.errors) > 3:
                print(f"    • ... and {len(entry.errors) - 3} more")
            print()


def run_cli() -> None:
    """Run the interactive CLI."""
    cli = MedDataCLI()
    cli.run()


def main():
    """
    Main entry point with argument parsing.

    Supports both interactive mode and command-line arguments.
    """
    parser = argparse.ArgumentParser(
        description="MedData CSV Processing Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py              # Interactive mode
  python main.py generate     # Generate sample files
  python main.py validate     # Validate local files
  python main.py pipeline     # Run full pipeline
        """
    )

    parser.add_argument(
        "command",
        nargs="?",
        choices=["generate", "validate", "download", "pipeline", "logs"],
        help="Command to run (optional, starts interactive mode if not provided)"
    )

    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable colored output"
    )

    args = parser.parse_args()

    # Disable colors if requested
    if args.no_color:
        CLIColors.disable()

    cli = MedDataCLI()

    if args.command is None:
        # Interactive mode
        cli.run()
    elif args.command == "generate":
        cli._generate_samples()
    elif args.command == "validate":
        cli._validate_local()
    elif args.command == "download":
        cli._download_from_ftp()
    elif args.command == "pipeline":
        cli._run_full_pipeline()
    elif args.command == "logs":
        cli._view_error_logs()


if __name__ == "__main__":
    main()
