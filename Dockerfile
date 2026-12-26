# Репетитор для сервера без видеокарты. Моделей в образе нет (2,2 ГБ): их один раз качает hosting/release.sh в отдельную папку.
FROM ghcr.io/astral-sh/uv:0.11.0 AS uv
FROM python:3.12-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app PATH="/app/.venv/bin:$PATH" UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy HOME=/tmp
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --python /usr/local/bin/python && useradd --uid 10010 --no-create-home tutor
COPY tools/fetch.py ./tools/
RUN python tools/fetch.py --page
COPY tutor ./tutor
COPY lab/cases.py lab/pseudo.py ./lab/
COPY web ./web
COPY server.py site_api.py ./
RUN mkdir -p /data out && chown 10010 /data out
ARG COMMIT=""
ENV LT_COMMIT=$COMMIT LT_HOST=0.0.0.0 LT_SITE=1 LT_HOME=/data
USER 10010
EXPOSE 8791
HEALTHCHECK --interval=30s --timeout=5s --start-period=240s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8791/healthz', timeout=4)"]
CMD ["python", "-W", "ignore", "server.py"]
