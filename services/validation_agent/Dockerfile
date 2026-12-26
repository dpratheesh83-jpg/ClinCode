FROM python:3.11-slim
WORKDIR /app
COPY services/validation_agent/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt || true
COPY libs ./libs
COPY ml ./ml
COPY config ./config
COPY services/validation_agent ./services/validation_agent
ENV PYTHONPATH=/app:/app/ml/src PYTHONUNBUFFERED=1
CMD ["python", "services/validation_agent/src/main.py"]
