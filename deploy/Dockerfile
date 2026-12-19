FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /app

RUN pip install --no-cache-dir \
    "fastapi[standard]" \
    boto3 \
    python-dotenv \
    requests \
    streamlit

COPY rag/ /app/rag/
COPY ui/ /app/ui/

EXPOSE 8000 8501

CMD ["streamlit", "run", "ui/upload.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
