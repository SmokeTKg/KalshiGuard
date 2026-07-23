FROM python:3.12-slim

WORKDIR /app

RUN adduser --disabled-password --gecos "" kalshiguard

COPY pyproject.toml requirements-lock.txt ./
COPY app ./app
COPY alembic.ini ./
COPY migrations ./migrations

# `-c requirements-lock.txt` fija cada versión exacta ya verificada
# (sección 41: "Dependencias fijadas").
RUN pip install --no-cache-dir . -c requirements-lock.txt

USER kalshiguard

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
