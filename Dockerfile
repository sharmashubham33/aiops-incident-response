FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

# Create data directory for ChromaDB and SQLite
RUN mkdir -p /app/data

EXPOSE 8000
CMD ["uvicorn", "src.incident_processor.alert_handler:app", "--host", "0.0.0.0", "--port", "8000"]
