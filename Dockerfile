FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/nimbus \
    HF_HOME=/home/nimbus/.cache/huggingface \
    GOOGLE_OAUTH_TOKEN_FILE=/home/nimbus/.config/nimbus/token.json \
    TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata \
    PYTHONPATH=/app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates libgomp1 tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-prod-lock.txt ./
RUN python -m pip install --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cpu --require-hashes -r requirements-prod-lock.txt
COPY requirements-bootstrap-lock.txt ./
RUN python -m pip install --no-cache-dir --require-hashes -r requirements-bootstrap-lock.txt && python -m pip --version

RUN groupadd --system nimbus \
    && useradd --system --gid nimbus --home-dir /home/nimbus --create-home nimbus

COPY scripts/docker-entrypoint.sh /usr/local/bin/nimbus-docker-entrypoint
RUN chmod 0755 /usr/local/bin/nimbus-docker-entrypoint

COPY --chown=nimbus:nimbus . .
RUN mkdir -p /app/data /home/nimbus/.cache/huggingface /home/nimbus/.config/nimbus \
    && chown -R nimbus:nimbus /app/data /home/nimbus

USER nimbus
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=3).read()" || exit 1

ENTRYPOINT ["/usr/local/bin/nimbus-docker-entrypoint"]
CMD ["python", "main.py"]
