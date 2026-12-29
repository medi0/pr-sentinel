FROM python:3.12-slim
WORKDIR /srv
COPY pyproject.toml .
COPY app app
COPY alembic alembic
COPY alembic.ini .
RUN pip install --no-cache-dir .
RUN useradd -m sentinel && chown sentinel /srv
USER sentinel
CMD ["uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000"]
