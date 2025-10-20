# Utility Scripts

This directory contains utility scripts for database management and maintenance.

## Available Scripts

### `db_size.py`
Check the size of the PostgreSQL database and table information.

```bash
python scripts/db_size.py
```

Shows:
- Database connection info
- Total database size
- Individual table sizes
- Where data is actually stored

### `setup.py`
Initial database setup and schema creation (not needed if using main.py).

```bash
python scripts/setup.py
```

Use this if you need to:
- Recreate database schema
- Verify database connection
- Initialize a fresh database

### `test_output.py`
Test the progress bar and logging output system.

```bash
python scripts/test_output.py
```

## Usage

All scripts can be run from the project root directory using:

```bash
python scripts/script_name.py
```

**Note:** Scripts automatically add the parent directory to their Python path,
so they can import `config` and other modules from the main project.

## Requirements

These scripts use the same dependencies as the main project:
- Python 3.8+
- PostgreSQL connection (for db_size.py and setup.py)
- `.env` file with database credentials

These scripts are optional utilities and are not required for normal archiving operations.
