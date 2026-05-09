FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /app/data /app/storage/repos /app/temp_uploads /app/generated-docs

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

ENV DATABASE_URL=sqlite:////app/data/auto_doc.db

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
