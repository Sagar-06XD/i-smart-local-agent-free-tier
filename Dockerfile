# syntax=docker/dockerfile:1
# Backend-only image. Frontend is served by the reverse proxy in staging.
FROM python:3.11.18-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app/backend

# Install the core runtime only from the reviewed Python 3.11 constraint set.
# The optional sentence-transformers/PyTorch stack lives in requirements-ai.txt
# and is deliberately not installed: it does not fit a 512 MB Render Free
# instance. No secrets are copied.
COPY backend/requirements.txt backend/constraints-python3.11.txt ./
RUN python -m pip install -r requirements.txt -c constraints-python3.11.txt

RUN useradd --create-home --uid 10001 smartagent \
 && mkdir -p /app/backend/uploads \
 && chown -R smartagent:smartagent /app

COPY --chown=smartagent:smartagent backend/app ./app
COPY deploy/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

USER smartagent
EXPOSE 8000

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["serve"]
