FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app

# Install runtime dependencies
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# Copy application source
COPY . .

# Create runtime directories used by the app (templates/scheduled outputs)
RUN mkdir -p /app/scheduled_outputs /app/templates && chown -R root:root /app

EXPOSE 5000

# Use gunicorn for production-like process management. The Flask app object is defined in app.py as `app`.
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "app:app"]


