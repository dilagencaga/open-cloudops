FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update -qq \
    && apt-get upgrade -y -qq \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 cloudops \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin cloudops

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=cloudops:cloudops app ./app

USER 10001:10001

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
