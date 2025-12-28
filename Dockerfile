# Trading Automation Engine Dockerfile
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY src/ ./src/
COPY config/ ./config/

# Set Python to run in unbuffered mode for better logging
ENV PYTHONUNBUFFERED=1

# Run the trading engine
CMD ["python", "-m", "src"]
