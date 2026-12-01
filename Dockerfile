FROM python:3.12-slim

# stdio bridge to https://fundingscope.tech/mcp: no dependencies, stdlib only.
WORKDIR /app
COPY src/ ./src/

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app/src

# MCP catalogs start the image without arguments and talk over stdio.
ENTRYPOINT ["python", "-m", "fundingscope_mcp"]
