# Build context là gốc dự án.
FROM python:3.13.5-slim-bookworm AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build
# Tách dependency khỏi source để sửa code không phải cài lại thư viện.
COPY backend/requirements.txt ./requirements.txt
# Mặc định CPU; Compose GPU chọn wheel CUDA trong cùng Dockerfile.
ARG TORCH_VARIANT=cpu
RUN python -m pip install --no-cache-dir --prefix=/install \
    "torch==2.15.0+${TORCH_VARIANT}" \
    --index-url "https://download.pytorch.org/whl/${TORCH_VARIANT}" \
    && PYTHONPATH=/install/lib/python3.13/site-packages python -m pip install \
    --no-cache-dir --prefix=/install -r requirements.txt

# Runtime chỉ nhận dependency đã cài và source cần chạy.
FROM python:3.13.5-slim-bookworm AS runtime

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --create-home app

WORKDIR /app
COPY --from=builder /install /usr/local
COPY --chown=app:app backend/app ./app
COPY --chown=app:app backend/scripts ./scripts
COPY --chown=app:app backend/migrations ./migrations
COPY --chown=app:app backend/alembic.ini ./alembic.ini

USER app
EXPOSE 18000
# app.middleware in log truy cập gọn hơn (có IP thật, câu hỏi chat); tắt access log mặc định để không lặp.
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "18000", "--no-access-log"]
