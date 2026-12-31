# Nimbus RAG production backend — pinned Wolfi runtime.
FROM cgr.dev/chainguard/wolfi-base@sha256:dc17cfca41dcfd5aad6efab3e3c74708112ceef2f53f08fb09c9e5db8cb55127

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/nimbus \
    HF_HOME=/home/nimbus/.cache/huggingface \
    GOOGLE_OAUTH_TOKEN_FILE=/home/nimbus/.config/nimbus/token.json \
    TESSDATA_PREFIX=/usr/share/tessdata \
    PYTHONPATH=/app

RUN apk add --no-cache \
       python-3.12=3.12.16_git20261216-r0 \
       py3-pip-wheel=26.3.1-r0 \
       tesseract=5.5.2-r8 \
       tesseract-eng=5.5.2-r8 \
       libgomp=16.2.0-r5 \
       ca-certificates=20261118-r0 \
    && python3.12 -m ensurepip --upgrade \
    && apk del py3-pip-wheel \
    && ln -sf /usr/bin/python3.12 /usr/bin/python \
    && ln -sf /usr/bin/python3.12 /usr/bin/python3 \
    && addgroup -S -g 999 nimbus \
    && adduser -S -D -H -u 999 -G nimbus -h /home/nimbus -s /sbin/nologin nimbus

WORKDIR /app
COPY requirements-prod-lock.txt ./
RUN python -m pip install --no-cache-dir \
    --index-url https://pypi.org/simple \
    --extra-index-url https://download.pytorch.org/whl/cpu \
    --require-hashes -r requirements-prod-lock.txt

COPY requirements-bootstrap-lock.txt ./
RUN python -m pip install --no-cache-dir --require-hashes -r requirements-bootstrap-lock.txt \
    && python -m pip --version \
    && python -m pip check

COPY scripts/docker-entrypoint.sh /usr/local/bin/nimbus-docker-entrypoint
RUN chmod 0755 /usr/local/bin/nimbus-docker-entrypoint
COPY --chown=nimbus:nimbus . .
RUN mkdir -p /app/data /home/nimbus/.cache/huggingface /home/nimbus/.config/nimbus \
    && chown -R nimbus:nimbus /app/data /home/nimbus

USER nimbus
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
    CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=3).read()" || exit 1
ENTRYPOINT ["/usr/local/bin/nimbus-docker-entrypoint"]
CMD ["python", "main.py"]
