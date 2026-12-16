FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Test/lint tools are only installed when INSTALL_DEV=true (docker-compose sets it for local dev).
ARG INSTALL_DEV=false
COPY requirements.txt requirements-dev.txt ./
RUN if [ "$INSTALL_DEV" = "true" ]; then pip install --no-cache-dir -r requirements-dev.txt; \
    else pip install --no-cache-dir -r requirements.txt; fi

COPY . .
RUN chmod +x entrypoint.sh

EXPOSE 8000

CMD ["sh", "./entrypoint.sh"]
