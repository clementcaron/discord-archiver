# Use an official Python runtime as a parent image
FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy the requirements file into the container
COPY requirements.txt .

# Install any needed packages specified in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application code
COPY . .

# Create the data directory
RUN mkdir -p /app/archive_data && chmod 777 /app/archive_data

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV ARCHIVE_PATH=/app/archive_data

# Run main.py when the container launches
CMD ["python", "main.py"]
