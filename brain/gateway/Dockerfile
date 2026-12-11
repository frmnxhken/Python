# syntax=docker/dockerfile:1
#
# Python WhatsApp gateway (the token-protected /notify endpoint the trading PC
# posts to). Stdlib only - no pip install, no requirements.txt.
#
#   docker build -t patternbot/wa-gateway:1.0 .
#   docker run -d --name wa-gateway -p 127.0.0.1:8080:8080 \
#     -e WA_GATEWAY_TOKEN=... -e WA_CHANNEL=whatsapp_js -e WA_JS_TOKEN=... \
#     -e WA_JS_URL=http://wa-js:3001/send patternbot/wa-gateway:1.0

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    WA_HOST=0.0.0.0 \
    WA_PORT=8080

WORKDIR /app

# Same package layout as the repo, so `python -m brain.gateway.wa_service` works
# exactly as documented (only gateway/*.py is needed; .dockerignore drops the rest).
COPY . ./brain/gateway/
RUN mkdir -p /app/brain && touch /app/brain/__init__.py \
    && python -c "import brain.gateway.wa_service" \
    && useradd --system --uid 10001 --shell /usr/sbin/nologin --home-dir /app appuser \
    && chown -R appuser /app

USER appuser

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os,sys,urllib.request; p=os.environ.get('WA_PORT','8080'); sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:'+p+'/health', timeout=4).status==200 else 1)"

CMD ["python", "-m", "brain.gateway.wa_service"]
