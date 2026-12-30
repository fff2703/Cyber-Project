# Образ сервера CodeCell
# Собирается из корня проекта: docker build -f server/Dockerfile .
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

WORKDIR /app
COPY server/requirements.txt server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt

COPY common/ common/
COPY server/ server/
COPY tools/ tools/

# сервер работает не от root: обычный пользователь app (uid 1000)
# папки для базы и логов создаём заранее и отдаём ему: туда монтируются тома
RUN useradd -u 1000 app && mkdir -p /data /app/logs && chown app:app /data /app/logs
USER app

# доступа к Docker у сервера нет: код учеников запускает отдельный сервис runner
CMD ["python", "-m", "server.main"]
