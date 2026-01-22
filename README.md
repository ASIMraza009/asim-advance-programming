# MedData CSV Processing Pipeline

A professional Python application for downloading, validating, and archiving medical data CSV files from an FTP server.

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Usage](#usage)
- [CSV File Specifications](#csv-file-specifications)
- [Validation Rules](#validation-rules)
- [Architecture](#architecture)
- [Testing](#testing)
- [Docker Support](#docker-support)

## 🔍 Overview

This application provides a complete pipeline for processing medical data CSV files:

1. **Download** - Connect to FTP servers and download MED_DATA_*.csv files
2. **Validate** - Apply comprehensive validation rules to ensure data integrity
3. **Archive** - Store valid files in a date-organized folder structure
4. **Log Errors** - Record validation errors with unique GUIDs for tracking

## ✨ Features

- **FTP Integration**: Secure connection and file transfer from FTP servers
- **Comprehensive Validation**: Multiple validation checks including:
  - Filename format verification
  - CSV structure validation
  - Header verification
  - Data type and range validation
  - Duplicate detection
- **MD5 Deduplication**: Prevents reprocessing of identical files
- **Organized Archiving**: Valid files stored in `YYYY/MM/DD/` folder hierarchy
- **Error Logging**: Detailed error logs with GUID tracking via external API
- **SQLite Tracking**: Persistent storage of processed files and error logs
- **CLI Interface**: User-friendly command-line interface
- **Docker Support**: Containerized deployment ready

## 📁 Project Structure

```
Assignment/
├── src/
│   ├── __init__.py
│   ├── config.py          # Configuration management
│   ├── exceptions.py      # Custom exceptions
│   ├── models.py          # Data models
│   ├── validators/
│   │   ├── __init__.py
│   │   ├── base.py        # Base validator class
│   │   ├── filename.py    # Filename validation
│   │   ├── csv_validator.py  # CSV content validation
│   │   └── pipeline.py    # Validation pipeline
│   ├── ftp_client.py      # FTP operations
│   ├── storage.py         # File storage & database
│   ├── error_logger.py    # Error logging with GUID
│   └── pipeline.py        # Main processing pipeline
├── cli/
│   ├── __init__.py
│   └── main.py            # CLI application
├── tests/
│   ├── __init__.py
│   ├── conftest.py        # Pytest fixtures
│   ├── test_validators.py # Validator tests
│   ├── test_ftp_client.py # FTP client tests
│   ├── test_storage.py    # Storage tests
│   └── test_pipeline.py   # Integration tests
├── tools/
│   ├── __init__.py
│   └── generate_samples.py # Sample file generator
├── data/
│   ├── incoming/          # Downloaded files
│   ├── archive/           # Valid processed files
│   └── rejected/          # Invalid files
├── logs/
│   └── errors.jsonl       # Error log file
├── main.py                # Application entry point
├── requirements.txt       # Python dependencies
├── Dockerfile             # Docker configuration
├── docker-compose.yml     # Docker Compose setup
└── README.md              # This file
```

## 🚀 Installation

### Prerequisites

- Python 3.9 or higher
- pip (Python package manager)

### Setup

1. **Clone/Navigate to the project directory**:
   ```bash
   cd Assignment
   ```

2. **Create a virtual environment** (recommended):
   ```bash
   python -m venv venv
   venv\Scripts\activate  # Windows
   # or
   source venv/bin/activate  # Linux/Mac
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## 💻 Usage

### Running the CLI

```bash
python main.py
```

### Available Commands

The CLI provides the following options:

1. **Generate Sample Files** - Create test CSV files for validation testing
2. **Validate Local Files** - Validate CSV files in the incoming folder
3. **Download from FTP** - Connect to FTP and download MED_DATA files
4. **Run Full Pipeline** - Download, validate, and archive files
5. **View Error Logs** - Display recent validation errors
6. **Exit** - Close the application

### Command Line Arguments

```bash
python main.py --help
python main.py generate    # Generate sample files
python main.py validate    # Validate local files
python main.py download    # Download from FTP
python main.py pipeline    # Run full pipeline
```

## 📄 CSV File Specifications

### Filename Format

Files must follow the naming convention:
```
MED_DATA_YYYYMMDDHHMMSS.csv
```

Example: `MED_DATA_20230603140104.csv`

### File Structure

| Column | Name | Description |
|--------|------|-------------|
| 1 | batch_id | Unique identifier for the batch |
| 2 | timestamp | Time of recording |
| 3-12 | reading1-reading10 | Numeric readings (0.000-9.999) |

### Example Content

```csv
batch_id,timestamp,reading1,reading2,reading3,reading4,reading5,reading6,reading7,reading8,reading9,reading10
749100,14:01:04,5.303,9.392,7.513,7.743,2.884,7.106,5.486,0.924,4.299,8.368
```

## ✅ Validation Rules

1. **File Not Empty**: Rejects zero-byte files
2. **Valid Filename**: Must match `MED_DATA_YYYYMMDDHHMMSS.csv` pattern
3. **Valid CSV Format**: Must be parseable as RFC 4180 compliant CSV
4. **Correct Headers**: Must have exactly 12 columns with specified names
5. **Consistent Row Shape**: All rows must have 12 columns
6. **Valid Readings**: Values must be numeric, 0 ≤ x < 10, max 3 decimal places
7. **Unique Batch IDs**: No duplicate batch_id values within a file
8. **Not Previously Processed**: MD5 hash must be unique (no duplicate files)

## 🏗️ Architecture

### Design Patterns Used

- **Singleton Pattern**: ErrorLogger ensures single instance for logging
- **Strategy Pattern**: Validators can be swapped/extended
- **Pipeline Pattern**: Sequential processing of validation rules
- **Repository Pattern**: Storage class abstracts data persistence
- **Context Manager**: FTP client supports `with` statement

### Key Components

- **Config**: Centralized configuration using dataclasses
- **Validators**: Modular validation system with base class
- **FTPClient**: Handles all FTP operations with error handling
- **Storage**: Manages file archiving and SQLite database
- **ErrorLogger**: Thread-safe logging with external GUID API
- **Pipeline**: Orchestrates the complete processing workflow

## 🧪 Testing

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_validators.py

# Run with verbose output
pytest -v
```

### Test Categories

- **Unit Tests**: Individual component testing
- **Integration Tests**: End-to-end pipeline testing
- **Mock Tests**: FTP operations with mocked server

## 🐳 Docker Support

### Build and Run

```bash
# Build the image
docker build -t meddata-pipeline .

# Run the container
docker run -it meddata-pipeline

# Using Docker Compose
docker-compose up
```

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| FTP_HOST | FTP server hostname | localhost |
| FTP_USER | FTP username | anonymous |
| FTP_PASS | FTP password | (empty) |
| FTP_PORT | FTP port | 21 |

## 📝 License

This project is developed as part of an academic assignment.

## 👥 Author

Advanced Programming Assignment - Unit 11
