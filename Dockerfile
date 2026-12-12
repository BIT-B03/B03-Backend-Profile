# syntax=docker/dockerfile:1

FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv/b03

COPY requirements/req_base.txt ./requirements/req_base.txt
RUN pip install --upgrade pip && pip install -r requirements/req_base.txt


FROM base AS dev

COPY requirements/req_dev.txt ./requirements/req_dev.txt
RUN pip install -r requirements/req_dev.txt

COPY . .

CMD ["pytest", "-v"]


FROM base AS production

COPY requirements/req_production.txt ./requirements/req_production.txt
RUN pip install -r requirements/req_production.txt

RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser

COPY app ./app
COPY migrations ./migrations
COPY config.py server.py ./

RUN mkdir -p /srv/b03/instance \
        /srv/b03/static/uploads/avatars \
        /srv/b03/static/uploads/display \
        /srv/b03/static/uploads/previews \
        /srv/b03/static/uploads/thumbnails \
        /srv/b03/app/static/uploads/avatars \
        /srv/b03/app/static/uploads/cv \
    && chown -R appuser:appgroup /srv/b03

USER appuser

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", "--timeout", "60", "server:application"]
