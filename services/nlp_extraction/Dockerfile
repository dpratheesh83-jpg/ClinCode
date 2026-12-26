FROM python:3.11-slim
WORKDIR /app
COPY services/nlp_extraction/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt || true
COPY libs ./libs
COPY ml ./ml
COPY config ./config
COPY services/nlp_extraction ./services/nlp_extraction
ENV PYTHONPATH=/app:/app/ml/src PYTHONUNBUFFERED=1
CMD ["python", "services/nlp_extraction/src/main.py"]
