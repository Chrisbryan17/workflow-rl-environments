FROM python:3.11-slim-bookworm@sha256:2333bd330d12de02514770b3585cad313644316047cdee24a7acfdece6de6efb
WORKDIR /app
COPY . /tests/
RUN chmod 755 /tests /tests/trusted /tests/test.sh && chmod 644 /tests/*.py /tests/contract.json /tests/trusted/*
