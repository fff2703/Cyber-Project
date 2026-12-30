# Образ runner: единственный сервис, у которого есть доступ к Docker
# Собирается из корня проекта: docker build -f runner/Dockerfile .
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

WORKDIR /app
COPY runner/requirements.txt runner/requirements.txt
RUN pip install --no-cache-dir -r runner/requirements.txt

COPY common/ common/
COPY runner/ runner/

# runner работает от root: ему нужен docker.sock
# это сознательно: порт наружу не открыт, операция одна
CMD ["python", "-m", "runner.runner"]
