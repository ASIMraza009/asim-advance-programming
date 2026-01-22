#!/usr/bin/env python
"""
MedData CSV Processing Pipeline - Main Entry Point

This is the main entry point for the MedData CSV Processing Pipeline.
Run this file to start the interactive CLI or use command-line arguments.

Usage:
    python main.py              # Interactive mode
    python main.py generate     # Generate sample files
    python main.py validate     # Validate local files
    python main.py pipeline     # Run full pipeline
    python main.py logs         # View error logs
"""

import sys
from pathlib import Path

# Ensure the project root is in the Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from cli.main import main

if __name__ == "__main__":
    main()
