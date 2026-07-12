FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Install system dependencies (minimal)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application
COPY . .

# Create non-root user and writable runtime state directory outside /app.
# /app is bind-mounted in docker-compose, so runtime state under /app can hit host permission issues.
RUN useradd -m -u 1000 botuser \
    && mkdir -p /home/botuser/.local/share/sedona \
    && chown -R botuser:botuser /app /home/botuser
USER botuser

# Default command
CMD ["python", "-m", "bot.main"]
