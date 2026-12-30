# Образ песочницы: в нём запускается код ученика
# Версия Python зафиксирована по digest: образ не поменяется незаметно
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

COPY sandbox_main.py /sandbox_main.py

# не root: даже внутри контейнера код ученика работает с минимальными правами
USER nobody

CMD ["python", "/sandbox_main.py"]
