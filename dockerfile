FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY webhook/webhook.py /app/webhook.py
EXPOSE 8443
CMD ["python", "/app/webhook.py"]
