FROM python:3.11-slim
WORKDIR /app
COPY services/document_intake/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt || true
COPY libs ./libs
COPY ml ./ml
COPY config ./config
COPY services/document_intake ./services/document_intake
ENV PYTHONPATH=/app:/app/ml/src PYTHONUNBUFFERED=1
CMD ["python", "services/document_intake/src/main.py"]
