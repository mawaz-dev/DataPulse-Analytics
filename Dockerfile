FROM ubuntu:24.04
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3 php8.3-cli php8.3-sqlite3 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin datapulse
WORKDIR /app
COPY datapulse/ datapulse/
COPY sql/ sql/
COPY web/ web/
COPY scripts/serve.py scripts/container_start.py scripts/
USER 10001:10001
EXPOSE 8766
HEALTHCHECK --interval=5s --timeout=3s --retries=12 CMD ["python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8766/api/health', timeout=2).close()"]
ENTRYPOINT ["python3", "scripts/container_start.py"]
