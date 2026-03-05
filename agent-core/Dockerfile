FROM python:3.11-slim

WORKDIR /app

# Install system dependencies including Xvfb for headless display
RUN apt-get update && apt-get install -y \
    postgresql-client \
    xvfb \
    x11-xserver-utils \
    xdotool \
    xclip \
    imagemagick \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY /requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . /app

# Create entrypoint script to start Xvfb before running the app
RUN echo '#!/bin/bash\n\
Xvfb :99 -screen 0 1280x800x24 &\n\
export DISPLAY=:99\n\
sleep 2\n\
python -m orchestrator.autonomous_loop' > /app/entrypoint.sh && \
chmod +x /app/entrypoint.sh

# Run with Xvfb
CMD ["/app/entrypoint.sh"]
