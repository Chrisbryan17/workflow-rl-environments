FROM python:3.11-slim-bookworm
WORKDIR /app
COPY . /tests/
RUN mkdir -p /logs/verifier && chmod 755 /tests/test.sh
