#!/usr/bin/env python3
"""
Database Size Checker
Shows PostgreSQL database size and table information
"""

import sys
from pathlib import Path

# Add parent directory to path so we can import config
sys.path.insert(0, str(Path(__file__).parent.parent))

import config
import psycopg2

print("=" * 60)
print("PostgreSQL Database Information")
print("=" * 60)
print()
print(f"Database Name: {config.POSTGRES_DATABASE}")
print(f"Host: {config.POSTGRES_HOST}")
print(f"Port: {config.POSTGRES_PORT}")
print(f"User: {config.POSTGRES_USER}")
print()
print("=" * 60)
print("Database Size on Disk")
print("=" * 60)

# Connect to PostgreSQL
conn = psycopg2.connect(
    host=config.POSTGRES_HOST,
    port=config.POSTGRES_PORT,
    database=config.POSTGRES_DATABASE,
    user=config.POSTGRES_USER,
    password=config.POSTGRES_PASSWORD
)

cursor = conn.cursor()

# Get database size (this works without special permissions)
cursor.execute("""
    SELECT pg_size_pretty(pg_database_size(%s)) as size,
           pg_database_size(%s) as bytes
""", (config.POSTGRES_DATABASE, config.POSTGRES_DATABASE))

size_result = cursor.fetchone()
size_pretty = size_result[0]
size_bytes = size_result[1]

print()
print(f"Total Database Size: {size_pretty} ({size_bytes:,} bytes)")
print()

# Get individual table sizes
cursor.execute("""
    SELECT 
        schemaname || '.' || tablename as table_name,
        pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size,
        pg_total_relation_size(schemaname||'.'||tablename) as bytes
    FROM pg_tables
    WHERE schemaname = 'public'
    ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
""")

tables = cursor.fetchall()

if tables:
    print("Individual Table Sizes:")
    print("-" * 60)
    for table_name, size, bytes_size in tables:
        print(f"  {table_name:30s} {size:>15s} ({bytes_size:,} bytes)")
else:
    print("No tables found.")

print()
print("=" * 60)
print("Where is the data actually stored?")
print("=" * 60)
print()
print("PostgreSQL stores data in its system directory, NOT in your")
print("project folder. The exact location depends on your installation:")
print()
print("Common locations:")
print("  • Linux:   /var/lib/postgresql/15/main/")
print("  • macOS:   /usr/local/var/postgres/")
print("  • Docker:  Inside the container volume")
print()
print("To find your exact data directory, run:")
print("  psql -U postgres -c 'SHOW data_directory;'")
print()
print("=" * 60)
print("What DOES store files in your project?")
print("=" * 60)
print()
print("Your project folder contains:")
print("  • archive_data/media/ - Downloaded Discord attachments")
print("  • discord_archive.log - Application logs")
print()

cursor.close()
conn.close()
