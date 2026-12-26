# Репетитор для сервера без видеокарты. Модели в образ не входят: их один раз качает hosting/release.sh в отдельную папку.
FROM python:3.12-slim-trixie AS deps
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=from=ghcr.io/astral-sh/uv:0.11.0,source=/uv,target=/bin/uv uv sync --frozen --no-dev --no-cache --python /usr/local/bin/python \
 && cd .venv/lib/python3.12/site-packages/torch && rm -rf include share test bin/protoc*

FROM python:3.12-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app PATH="/app/.venv/bin:$PATH" HOME=/tmp
WORKDIR /app
RUN useradd --uid 10012 --no-create-home tutor && mkdir -p /data out && chown 10012 /data out
COPY --from=deps /app/.venv ./.venv
COPY tools/fetch.py ./tools/
RUN python tools/fetch.py --page
COPY lab/cases.py lab/pseudo.py ./lab/
COPY server.py site_api.py ./
COPY tutor ./tutor
COPY web ./web
ARG COMMIT=""
# две переменные про память: без них PyTorch и malloc держат лишние сотни мегабайт
ENV LT_COMMIT=$COMMIT LT_HOST=0.0.0.0 LT_SITE=1 LT_HOME=/data ONEDNN_PRIMITIVE_CACHE_CAPACITY=8 MALLOC_ARENA_MAX=2
USER 10012
EXPOSE 8791
HEALTHCHECK --interval=30s --timeout=5s --start-period=240s --start-interval=3s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8791/healthz', timeout=4)"]
CMD ["python", "-W", "ignore", "server.py"]
