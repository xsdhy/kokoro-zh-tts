# ---- 阶段 1：构建前端静态文件 ----
FROM node:20-slim AS frontend

WORKDIR /fe

# 先复制依赖清单，利用 Docker layer cache 加速重复构建。
COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build


# ---- 阶段 2：下载并校验模型资产 ----
FROM python:3.11-slim AS assets

WORKDIR /workspace

# curl 仅在资产阶段使用，不进入最终运行时镜像。
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY models/fetch_models.sh ./models/fetch_models.sh
RUN MODEL_DIR=/workspace/models bash ./models/fetch_models.sh


# ---- 阶段 3：运行时镜像 ----
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# 运行时只保留必要系统依赖：
# - espeak-ng：供中英混排时的英文音素回退使用；
# - libsndfile1：soundfile 写 WAV 时需要的系统库；
# - curl：容器 HEALTHCHECK 使用。
RUN apt-get update \
    && apt-get install -y --no-install-recommends espeak-ng libsndfile1 curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt \
    && python -c "import jieba; jieba.initialize()"

COPY backend/app ./app
COPY --from=assets /workspace/models ./models
COPY --from=frontend /fe/dist ./static

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS "http://127.0.0.1:${PORT}/health" || exit 1

# 使用 shell 形式读取 PORT 环境变量；不传任何变量时默认监听 8080。
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
