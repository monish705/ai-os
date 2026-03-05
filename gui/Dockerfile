FROM python:3.11-slim

WORKDIR /app

# Install dependencies
RUN pip install flask flask-socketio python-socketio psycopg2-binary python-dotenv

# Copy GUI code
COPY . /app

EXPOSE 5000

CMD ["python", "app.py"]
