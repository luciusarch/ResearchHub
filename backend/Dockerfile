FROM python:3.12.14-slim-bookworm@sha256:392307d22300de8b5986851a12d9176dfc0fc073e65bf6523ebd7dcbeb23564e

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /opt/researchhub/backend

COPY backend/requirements.txt ./
RUN --mount=type=secret,id=build_ca \
    if [ -r /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi \
    && python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements.txt \
    && useradd --create-home --uid 10001 researchhub \
    && chown researchhub:researchhub .
COPY --chown=researchhub:researchhub backend/ ./
COPY --chown=researchhub:researchhub database/ ../database/

USER researchhub
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--no-proxy-headers", "--no-access-log", "--host", "0.0.0.0", "--port", "8000"]
