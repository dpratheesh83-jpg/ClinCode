FROM python:3.11-slim
WORKDIR /app
COPY services/code_suggester/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt || true
COPY libs ./libs
COPY ml ./ml
COPY config ./config
COPY services/code_suggester ./services/code_suggester
ENV PYTHONPATH=/app:/app/ml/src PYTHONUNBUFFERED=1
CMD ["python", "services/code_suggester/src/main.py"]
