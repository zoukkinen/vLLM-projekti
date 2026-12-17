FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/launcher /app/launcher
COPY config /app/config
COPY README.md release.json* /app/
ENV CATALOG_PATH=/app/config/models.json
EXPOSE 8080
CMD ["uvicorn", "launcher.web:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--no-access-log", "--no-proxy-headers"]
