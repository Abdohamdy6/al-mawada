FROM python:3.12-slim

WORKDIR /srv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY 1.pdf 2.pdf 3.pdf ./
COPY new ./new
COPY app ./app

ARG PREBUILD_TEMPLATES=1
RUN mkdir -p app/data/templates app/data/static_previews app/data/previews app/data/receipts app/data/outputs \
    && if [ "$PREBUILD_TEMPLATES" = "1" ]; then python -c "from app import pdf_engine; pdf_engine.prebuild_all_templates()"; fi

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
