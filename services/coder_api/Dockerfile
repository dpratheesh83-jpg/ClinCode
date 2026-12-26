FROM python:3.11-slim
WORKDIR /app
COPY services/coder_api/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt || true
COPY libs ./libs
COPY ml ./ml
COPY config ./config
COPY services/coder_api ./services/coder_api
ENV PYTHONPATH=/app:/app/ml/src PYTHONUNBUFFERED=1
CMD ["python", "services/coder_api/src/main.py", "8001"]
