FROM python:3.12-slim

WORKDIR /mockup
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY mockup.yaml VERSION ./
COPY app ./app
COPY data_schema ./data_schema
COPY docs ./docs

ENV MOCKUP_DATA_DIR=/data
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --retries=10 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/__mockup/health')"

CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
