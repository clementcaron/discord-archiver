#!/usr/bin/env python3
"""
Export PostgreSQL tables to CSV files
"""

import os
import sys
from pathlib import Path
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import psycopg2
from dotenv import load_dotenv

load_dotenv()

def export_table_to_csv(table_name: str, output_dir: str = "."):
    """Export a PostgreSQL table to CSV"""
    
    # Connect to database
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST"),
        port=int(os.getenv("POSTGRES_PORT", 5432)),
        database=os.getenv("POSTGRES_DATABASE"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD")
    )
    
    cursor = conn.cursor()
    
    # Create output directory if it doesn't exist
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_file = output_path / f"{table_name}_{timestamp}.csv"
    
    # Export using COPY command
    with open(csv_file, 'w') as f:
        cursor.copy_expert(f"COPY {table_name} TO STDOUT WITH CSV HEADER", f)
    
    # Get row count
    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
    count = cursor.fetchone()[0]
    
    cursor.close()
    conn.close()
    
    print(f"✅ Exported {count:,} rows from '{table_name}' to: {csv_file}")
    return csv_file

def main():
    """Export all tables"""
    print("=" * 60)
    print("PostgreSQL to CSV Export")
    print("=" * 60)
    
    # Create exports directory
    export_dir = Path(__file__).parent.parent / "exports"
    
    # Export tables
    tables = ["messages", "attachments"]
    
    for table in tables:
        try:
            export_table_to_csv(table, str(export_dir))
        except Exception as e:
            print(f"❌ Error exporting {table}: {e}")
    
    print("=" * 60)
    print("Export complete!")
    print(f"Files saved to: {export_dir}")
    print("=" * 60)

if __name__ == "__main__":
    main()
