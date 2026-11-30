FROM python:3.11-slim

ENV HOST=0.0.0.0 \
    ALLOW_LOCAL_PATH=0 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --shell /usr/sbin/nologin appuser

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY web ./web
COPY README.md .
RUN chown -R appuser:appuser /app

USER appuser
EXPOSE 7860
CMD ["python", "-m", "app", "7860"]
