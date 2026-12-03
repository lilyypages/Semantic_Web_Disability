FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY logic/ ./logic/
COPY ontology/ABK_Ontology.ttl ./ontology/ABK_Ontology.ttl
COPY frontend/ ./frontend/
COPY static/ ./static/

EXPOSE 8000

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
