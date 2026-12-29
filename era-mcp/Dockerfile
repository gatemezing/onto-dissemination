# era-mcp over Streamable HTTP, as a non-root user.
# Open registers answer anyone; closed registers stay off unless ERA_AUTH_ISSUER and ERA_PUBLIC_URL are
# set (OAuth), and then answer only a bearer token with ERA_AUTH_SCOPE. Credentials for closed registers
# go in as mounted secret files (ERA_<ENV>_<REPO>_PASSWORD_FILE), never in the image.
#
#   docker build -t era-mcp era-mcp/
#   docker run --rm -p 127.0.0.1:8000:8000 era-mcp
FROM python:3.13-slim AS build
WORKDIR /src
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir --root-user-action=ignore --prefix=/install .

FROM python:3.13-slim
COPY --from=build /install /usr/local
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin era
USER 10001:10001
ENV ERA_TRANSPORT=http \
    ERA_HOST=0.0.0.0 \
    ERA_PORT=8000 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('ERA_PORT', '8000') + '/healthz', timeout=4)"]
ENTRYPOINT ["era-mcp"]
