# One image for the server, the worker and the start-up tasks.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 HF_HOME=/opt/models
WORKDIR /app

COPY requirements ./requirements
COPY requirements.txt ./
# PyPI's Linux build of torch includes several gigabytes of GPU libraries that are not used here.
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu "$(grep '^torch==' requirements/ai.txt)+cpu" \
    && pip install -r requirements.txt

# The embedding model is part of the image, so nothing is downloaded at run time.
RUN python -c "from sentence_transformers import SentenceTransformer as M; M('sentence-transformers/all-MiniLM-L6-v2', revision='1110a243fdf4706b3f48f1d95db1a4f5529b4d41')" \
    && mkdir -p /opt/models/hub/models--sentence-transformers--all-MiniLM-L6-v2/refs \
    && printf 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 > /opt/models/hub/models--sentence-transformers--all-MiniLM-L6-v2/refs/main
ENV HF_HUB_OFFLINE=1

COPY . .
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app \
    && mkdir -p /data/media && chown app:app /data/media
USER app
ENV MEDIA_ROOT=/data/media HOME=/tmp

EXPOSE 8000
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", \
     "--timeout", "60", "--max-requests", "1000", "--max-requests-jitter", "100", "--worker-tmp-dir", "/dev/shm"]
