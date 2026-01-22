"""
Sample file generator for MedData Pipeline.

This module provides utilities to generate sample CSV files for testing
the validation pipeline. It can create both valid and invalid files
to test various validation scenarios.
"""

import csv
import random
from datetime import datetime
from pathlib import Path
from typing import List, Optional


class SampleGenerator:
    """
    Generator for sample medical data CSV files.
    
    Creates various types of test files:
    - Valid files with correct format
    - Empty files (zero bytes)
    - Files with invalid headers
    - Files with duplicate batch IDs
    - Files with invalid reading values
    - Files with wrong column counts
    
    Usage:
        generator = SampleGenerator()
        generator.generate_valid(output_dir / "valid.csv")
        generator.generate_all(output_dir)
    """
    
    # Standard header as per specification
    HEADER = ["batch_id", "timestamp"] + [f"reading{i}" for i in range(1, 11)]
    
    def __init__(self, seed: Optional[int] = None):
        """
        Initialize the generator.
        
        Args:
            seed: Optional random seed for reproducible output
        """
        if seed is not None:
            random.seed(seed)
    
    def generate_valid(
        self,
        output_path: Path,
        num_rows: int = 10,
        timestamp: Optional[str] = None
    ) -> Path:
        """
        Generate a valid CSV file.
        
        Args:
            output_path: Path where the file will be created
            num_rows: Number of data rows to generate
            timestamp: Optional timestamp to use (defaults to random)
            
        Returns:
            Path to the created file
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADER)
            
            used_batch_ids = set()
            
            for _ in range(num_rows):
                # Generate unique batch ID
                batch_id = self._generate_unique_batch_id(used_batch_ids)
                used_batch_ids.add(batch_id)
                
                # Generate timestamp
                ts = timestamp or self._generate_timestamp()
                
                # Generate valid readings (0 <= x < 10, max 3 decimal places)
                readings = [f"{random.uniform(0, 9.999):.3f}" for _ in range(10)]
                
                writer.writerow([batch_id, ts] + readings)
        
        return output_path
    
    def generate_empty(self, output_path: Path) -> Path:
        """
        Generate an empty (zero-byte) file.
        
        Args:
            output_path: Path where the file will be created
            
        Returns:
            Path to the created file
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.touch()
        return output_path
    
    def generate_bad_header(self, output_path: Path, num_rows: int = 5) -> Path:
        """
        Generate a file with invalid headers.
        
        Args:
            output_path: Path where the file will be created
            num_rows: Number of data rows to generate
            
        Returns:
            Path to the created file
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Wrong header names
        bad_header = ["id", "time"] + [f"value{i}" for i in range(1, 11)]
        
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(bad_header)
            
            for i in range(num_rows):
                batch_id = str(random.randint(1, 999999))
                ts = self._generate_timestamp()
                readings = [f"{random.uniform(0, 9.999):.3f}" for _ in range(10)]
                writer.writerow([batch_id, ts] + readings)
        
        return output_path
    
    def generate_duplicate_batch_ids(
        self,
        output_path: Path,
        num_duplicates: int = 2
    ) -> Path:
        """
        Generate a file with duplicate batch IDs.
        
        Args:
            output_path: Path where the file will be created
            num_duplicates: Number of times to duplicate a batch ID
            
        Returns:
            Path to the created file
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADER)
            
            # Create duplicate batch ID
            duplicate_id = str(random.randint(100, 999))
            
            for i in range(num_duplicates + 2):
                # Use the duplicate ID for first few rows
                batch_id = duplicate_id if i < num_duplicates else str(random.randint(1000, 9999))
                ts = self._generate_timestamp()
                readings = [f"{random.uniform(0, 9.999):.3f}" for _ in range(10)]
                writer.writerow([batch_id, ts] + readings)
        
        return output_path
    
    def generate_invalid_readings(self, output_path: Path) -> Path:
        """
        Generate a file with invalid reading values.
        
        Creates rows with:
        - Values >= 10
        - Non-numeric values
        - Too many decimal places
        
        Args:
            output_path: Path where the file will be created
            
        Returns:
            Path to the created file
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADER)
            
            # Row with value >= 10
            writer.writerow(["1001", "14:01:04", "10.5", "5.5", "3.2", "4.1", 
                           "2.8", "7.3", "1.9", "6.4", "8.2", "9.1"])
            
            # Row with non-numeric value
            writer.writerow(["1002", "14:01:05", "abc", "5.5", "3.2", "4.1",
                           "2.8", "7.3", "1.9", "6.4", "8.2", "9.1"])
            
            # Row with too many decimal places
            writer.writerow(["1003", "14:01:06", "5.5555", "5.5", "3.2", "4.1",
                           "2.8", "7.3", "1.9", "6.4", "8.2", "9.1"])
            
            # Valid row for comparison
            writer.writerow(["1004", "14:01:07", "5.5", "5.5", "3.2", "4.1",
                           "2.8", "7.3", "1.9", "6.4", "8.2", "9.1"])
        
        return output_path
    
    def generate_wrong_columns(self, output_path: Path) -> Path:
        """
        Generate a file with wrong number of columns in some rows.
        
        Args:
            output_path: Path where the file will be created
            
        Returns:
            Path to the created file
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(self.HEADER)
            
            # Valid row
            writer.writerow(["1001", "14:01:04"] + ["5.5"] * 10)
            
            # Row with too few columns
            writer.writerow(["1002", "14:01:05", "5.5", "6.2"])
            
            # Row with too many columns
            writer.writerow(["1003", "14:01:06"] + ["5.5"] * 15)
            
            # Another valid row
            writer.writerow(["1004", "14:01:07"] + ["7.8"] * 10)
        
        return output_path
    
    def generate_malformed_csv(self, output_path: Path) -> Path:
        """
        Generate a malformed CSV file that's hard to parse.
        
        Args:
            output_path: Path where the file will be created
            
        Returns:
            Path to the created file
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, "w", encoding="utf-8") as f:
            # Write some non-CSV content mixed with CSV
            f.write("This is not a proper CSV file\n")
            f.write(",".join(self.HEADER) + "\n")
            f.write("1001,14:01:04,\"unclosed quote,5.5,3.2\n")
        
        return output_path
    
    def generate_all(self, output_dir: Path) -> List[Path]:
        """
        Generate all types of sample files in a directory.
        
        Creates files with proper naming convention (MED_DATA_*.csv)
        and some with invalid names for testing filename validation.
        
        Args:
            output_dir: Directory where files will be created
            
        Returns:
            List of paths to all created files
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        created_files: List[Path] = []
        
        # Generate files with proper naming convention
        timestamp_base = datetime.now()
        
        # Valid file
        ts1 = timestamp_base.strftime("%Y%m%d%H%M%S")
        valid_path = output_dir / f"MED_DATA_{ts1}.csv"
        self.generate_valid(valid_path, num_rows=10)
        created_files.append(valid_path)
        
        # Empty file
        ts2 = self._increment_timestamp(ts1)
        empty_path = output_dir / f"MED_DATA_{ts2}.csv"
        self.generate_empty(empty_path)
        created_files.append(empty_path)
        
        # Duplicate batch IDs
        ts3 = self._increment_timestamp(ts2)
        dupe_path = output_dir / f"MED_DATA_{ts3}.csv"
        self.generate_duplicate_batch_ids(dupe_path)
        created_files.append(dupe_path)
        
        # Invalid readings
        ts4 = self._increment_timestamp(ts3)
        invalid_path = output_dir / f"MED_DATA_{ts4}.csv"
        self.generate_invalid_readings(invalid_path)
        created_files.append(invalid_path)
        
        # Bad header (but valid filename)
        ts5 = self._increment_timestamp(ts4)
        bad_header_path = output_dir / f"MED_DATA_{ts5}.csv"
        self.generate_bad_header(bad_header_path)
        created_files.append(bad_header_path)
        
        # Wrong columns
        ts6 = self._increment_timestamp(ts5)
        wrong_cols_path = output_dir / f"MED_DATA_{ts6}.csv"
        self.generate_wrong_columns(wrong_cols_path)
        created_files.append(wrong_cols_path)
        
        # File with invalid name (for filename validation testing)
        invalid_name_path = output_dir / "INVALID_NAME.csv"
        self.generate_valid(invalid_name_path, num_rows=5)
        created_files.append(invalid_name_path)
        
        return created_files
    
    def _generate_unique_batch_id(self, existing: set) -> str:
        """Generate a unique batch ID."""
        while True:
            batch_id = str(random.randint(1, 999999))
            if batch_id not in existing:
                return batch_id
    
    def _generate_timestamp(self) -> str:
        """Generate a random timestamp string."""
        hour = random.randint(0, 23)
        minute = random.randint(0, 59)
        second = random.randint(0, 59)
        return f"{hour:02d}:{minute:02d}:{second:02d}"
    
    def _increment_timestamp(self, timestamp: str) -> str:
        """Increment a YYYYMMDDHHMMSS timestamp by one second."""
        try:
            dt = datetime.strptime(timestamp, "%Y%m%d%H%M%S")
            from datetime import timedelta
            dt = dt + timedelta(seconds=1)
            return dt.strftime("%Y%m%d%H%M%S")
        except ValueError:
            # Fallback: just increment last digit
            return str(int(timestamp) + 1)


# Convenience functions for direct usage

def generate_valid_csv(path: Path, rows: int = 10) -> Path:
    """Generate a valid CSV file."""
    generator = SampleGenerator()
    return generator.generate_valid(path, rows)


def generate_zero_byte(path: Path) -> Path:
    """Generate an empty file."""
    generator = SampleGenerator()
    return generator.generate_empty(path)


def generate_duplicate_batchids(path: Path) -> Path:
    """Generate a file with duplicate batch IDs."""
    generator = SampleGenerator()
    return generator.generate_duplicate_batch_ids(path)


def generate_all_samples(output_dir: Path) -> List[Path]:
    """Generate all sample files."""
    generator = SampleGenerator()
    return generator.generate_all(output_dir)


if __name__ == "__main__":
    # When run directly, generate samples in the current directory
    output = Path("sample_data")
    generator = SampleGenerator()
    files = generator.generate_all(output)
    
    print(f"Generated {len(files)} sample files in '{output}':")
    for f in files:
        print(f"  - {f.name}")
