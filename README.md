# Kokoro 中文 TTS 服务

基于 `kokoro-onnx` 的中文文本转语音服务，支持 Web GUI 与 HTTP API。项目目标是交付一个开箱即用的 Docker 镜像：模型、音色、前端静态文件和运行时依赖都在镜像构建阶段固化，容器启动后不需要联网下载、不需要挂载模型目录，也不需要额外配置。

## 功能特性

- 中文文本转语音，支持中英混排。
- Web GUI：输入文本、选择音色、调整语速、生成、试听、下载 WAV。
- HTTP API：健康检查、音色列表、文本转语音。
- 单进程单端口：FastAPI 同时提供 API 与前端静态文件。
- CPU 推理：默认使用 ONNX Runtime CPU 执行。
- 长文本分段：按中文标点、软断点和长度阈值切分后拼接。
- 并发保护：通过信号量限制同时推理请求数，排队超时返回 503。
- Docker 开箱即用：多阶段构建前端、下载模型、校验模型、打包运行时。
- 健康检查：镜像内置 `HEALTHCHECK`，指向 `/health`。

## 设计原则

项目遵循以下硬约束，这也是它与一般 TTS 服务的主要区别：

1. **开箱即用**：终端用户只需 `docker run -p 8080:8080 kokoro-zh-tts` 一条命令，打开 `http://localhost:8080` 即可使用，无需挂载卷、下载模型或传任何环境变量。
2. **全部内置**：模型权重、音色文件、jieba 词典、espeak-ng、前端静态文件全部在镜像构建阶段固化，运行时零网络依赖。
3. **单进程单端口**：一个 FastAPI 进程同时托管 GUI 与 API，对外只暴露一个端口（默认 8080）。
4. **配置可选不可必**：所有可调项都有合理默认值，可用环境变量覆盖；不设任何变量也能完整运行。
5. **纯 CPU**：不依赖 GPU/CUDA，基于 CPU 版 onnxruntime。

## 目录结构

```text
.
├── Dockerfile
├── README.md
├── backend
│   ├── requirements.txt
│   └── app
│       ├── __init__.py
│       ├── concurrency.py
│       ├── config.py
│       ├── main.py
│       ├── schemas.py
│       ├── tts_engine.py
│       └── voices.py
├── frontend
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── src
│       ├── main.tsx
│       └── styles.css
├── docker-compose.yml
├── models                    # 模型目录（构建期下载，可挂载覆盖）
│   ├── kokoro-v1.1-zh.onnx
│   ├── voices-v1.1-zh.bin
│   └── config.json
└── scripts
    ├── fetch_models.sh        # 模型下载脚本（含 SHA256 校验）
    ├── docker-entrypoint.sh   # 容器入口：模型缺失时自动下载，再启动服务
    ├── smoke_tts.py
    ├── check_edge_cases.py
    └── observe_resources.py
```

关键目录说明：

| 路径 | 说明 |
|---|---|
| `backend/app/main.py` | FastAPI 应用入口，挂载 API、健康检查和前端静态文件 |
| `backend/app/tts_engine.py` | TTS 核心引擎，负责模型加载、文本切分、音频合成、WAV 编码 |
| `backend/app/config.py` | 环境变量和默认配置集中管理 |
| `backend/app/schemas.py` | API 请求与响应模型，使用 Pydantic 做参数校验 |
| `backend/app/concurrency.py` | 推理并发闸门，限制 CPU 密集型推理请求 |
| `backend/app/voices.py` | 中文音色元数据列表 |
| `frontend/src/main.tsx` | React 单页应用入口 |
| `frontend/src/styles.css` | 前端样式 |
| `scripts/fetch_models.sh` | 模型下载脚本，包含 SHA256 校验 |
| `scripts/docker-entrypoint.sh` | 容器入口脚本，模型缺失时自动下载后再启动服务 |
| `scripts/smoke_tts.py` | 最小冒烟合成验证 |
| `scripts/check_edge_cases.py` | 边界用例验证 |
| `scripts/observe_resources.py` | 本地资源占用观察 |

## 技术栈

### 后端

| 技术 | 用途 |
|---|---|
| Python 3.11 | 后端运行时 |
| FastAPI | HTTP API 与前端静态文件托管 |
| Uvicorn | ASGI 服务 |
| Pydantic v2 | 请求体和响应体校验 |
| kokoro-onnx | Kokoro ONNX 推理封装 |
| misaki[zh] | 中文 G2P，把文本转为音素 |
| espeak-ng | 英文片段音素回退，支持中英混排 |
| numpy | 音频数组处理、后置重采样变速 |
| soundfile / libsndfile | WAV 编码 |

### 前端

| 技术 | 用途 |
|---|---|
| React 18 | Web GUI |
| TypeScript | 前端类型约束 |
| Vite | 前端开发与构建 |
| lucide-react | 图标 |

### 容器

| 技术 | 用途 |
|---|---|
| `node:20-slim` | 前端构建阶段 |
| `python:3.11-slim` | 模型下载阶段和运行时阶段 |
| Docker multi-stage build | 分离构建依赖和运行时依赖 |
| Docker HEALTHCHECK | 容器健康状态探测 |

## 快速运行

构建镜像：

```bash
docker build -t kokoro-zh-tts .
```

启动服务：

```bash
docker run -d -p 8080:8080 --name kokoro-zh-tts kokoro-zh-tts
```

打开 Web GUI：

```text
http://localhost:8080
```

查看健康状态：

```bash
curl http://localhost:8080/health
```

停止并删除容器：

```bash
docker rm -f kokoro-zh-tts
```

## 使用 Docker Compose

仓库提供 `docker-compose.yml` 示例，默认拉取镜像 `xsdhy/kokoro-zh-tts:latest`：

```bash
docker compose up -d
```

查看日志与状态：

```bash
docker compose logs -f
docker compose ps
```

停止：

```bash
docker compose down
```

如需本地构建而非拉取镜像，把 compose 文件中的 `image` 注释掉、启用 `build` 段即可。环境变量均为可选，可按需在 `environment` 下增删。

示例中默认把宿主机 `./models` 挂载到容器 `/app/models`：目录为空时容器首次启动会自动下载模型并持久化到宿主机，之后重启或重建容器都直接复用，无需重复下载（详见“模型挂载与持久化”）。若想完全使用镜像内置模型、不挂载，把 `volumes` 那一行注释掉即可。

## 本地开发

### 1. 准备 Python 环境

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
```

如果本机没有 `espeak-ng`，需要先安装。macOS 可使用：

```bash
brew install espeak-ng
```

### 2. 下载模型

```bash
./scripts/fetch_models.sh
```

脚本会下载并校验以下文件：

| 文件 | 说明 |
|---|---|
| `models/kokoro-v1.1-zh.onnx` | 中文 TTS ONNX 模型 |
| `models/voices-v1.1-zh.bin` | 音色权重 |
| `models/config.json` | vocab 配置 |

模型默认从 Hugging Face 仓库 `xun/kokoro-v1.1-zh-onnx` 下载，脚本带 SHA256 校验，已存在的文件会校验后复用。可通过环境变量调整：

- `KOKORO_ONNX_BASE_URL`：指定下载镜像源（网络受限时可换国内镜像）。
- `MODEL_DIR`：指定下载目录，默认项目下的 `models/`。

### 3. 构建前端

```bash
cd frontend
npm install
npm run build
cd ..
```

后端会优先托管 `frontend/dist`。如果没有构建前端，API 仍可独立使用，访问 `/` 会返回提示信息。

### 4. 启动后端

```bash
.venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8090
```

访问：

```text
http://127.0.0.1:8090
```

> 已执行第 3 步构建前端后，后端会直接托管 `frontend/dist`，访问上面的地址即可看到完整页面。

### 5.（可选）前端热更新开发

调试前端时不必每次都 `npm run build`，可直接启动 Vite 开发服务器：

```bash
cd frontend
npm run dev
```

Vite 默认监听 `http://127.0.0.1:5173`，并已在 `vite.config.ts` 中把 `/api` 与 `/health` 代理到后端 `http://127.0.0.1:8090`。因此请保持后端运行在 `8090` 端口。

## API 文档

服务基于 FastAPI，启动后自带交互式文档：

- Swagger UI：`http://localhost:8080/docs`
- ReDoc：`http://localhost:8080/redoc`
- OpenAPI 描述：`http://localhost:8080/openapi.json`

### GET `/health`

健康检查接口。Docker `HEALTHCHECK` 也调用该接口。

请求：

```bash
curl http://localhost:8080/health
```

响应示例：

```json
{
  "status": "ok",
  "model_loaded": true,
  "default_voice": "zf_001",
  "max_concurrency": 10,
  "queue_timeout": 30.0
}
```

字段说明：

| 字段 | 类型 | 说明 |
|---|---|---|
| `status` | string | `ok` 表示模型已加载，`degraded` 表示模型未加载或资产缺失 |
| `model_loaded` | boolean | TTS 模型是否已经成功加载 |
| `default_voice` | string | 默认音色 id |
| `max_concurrency` | number | 最大同时推理请求数 |
| `queue_timeout` | number | 等待推理槽位的超时时间，单位秒 |

### GET `/api/voices`

返回当前可用中文音色列表（约 100 个：`zf_` 前缀为女声，`zm_` 前缀为男声）。

请求：

```bash
curl http://localhost:8080/api/voices
```

响应示例：

```json
[
  {
    "id": "zf_001",
    "gender": "female",
    "display_name": "中文女声 001"
  },
  {
    "id": "zm_009",
    "gender": "male",
    "display_name": "中文男声 009"
  }
]
```

字段说明：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | Kokoro 音色 id，请在 `/api/tts` 中传入该值 |
| `gender` | string | `female` 或 `male` |
| `display_name` | string | 面向前端展示的中文名称 |

### POST `/api/tts`

文本转语音接口，返回 WAV 音频字节流。

请求：

```bash
curl -o output.wav \
  -H 'Content-Type: application/json' \
  -d '{"text":"你好，欢迎使用本地语音合成服务。","voice":"zf_001","speed":1.0,"format":"wav"}' \
  http://localhost:8080/api/tts
```

请求体：

```json
{
  "text": "你好，欢迎使用本地语音合成服务。",
  "voice": "zf_001",
  "speed": 1.0,
  "format": "wav"
}
```

参数说明：

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|---|---|---:|---|---|
| `text` | string | 是 | 无 | 待合成文本，支持中文和中英混排 |
| `voice` | string | 否 | `DEFAULT_VOICE` | 音色 id，建议先从 `/api/voices` 获取 |
| `speed` | number | 否 | `1.0` | 语速，范围 `0.5` 到 `2.0` |
| `format` | string | 否 | `wav` | 当前仅支持 `wav` |

成功响应：

| 状态码 | Content-Type | 说明 |
|---:|---|---|
| 200 | `audio/wav` | WAV 音频文件 |

错误响应示例：

```json
{
  "detail": "文本不能为空"
}
```

常见错误：

| 状态码 | 场景 |
|---:|---|
| 400 | 文本为空、文本过长、语速越界、音色不存在、模型资产缺失 |
| 503 | 推理请求过多，等待推理槽位超时 |

## 环境变量

所有配置均可选，不设置也可以运行。

| 环境变量 | 默认值 | 说明 |
|---|---:|---|
| `PORT` | `8080` | HTTP 监听端口 |
| `MODEL_DIR` | 自动推导 | 模型目录；本地默认 `models/`，Docker 默认 `/app/models`，可挂载宿主机目录覆盖 |
| `MODELS_AUTO_DOWNLOAD` | `1` | 容器启动时若 `MODEL_DIR` 缺模型是否自动下载（仅容器入口脚本使用）。设为 `0` 关闭，缺失时 `/health` 报告 degraded |
| `MODEL_FILE` | `kokoro-v1.1-zh.onnx` | 模型文件名 |
| `VOICES_FILE` | `voices-v1.1-zh.bin` | 音色文件名 |
| `VOCAB_CONFIG_FILE` | `config.json` | vocab 配置文件名 |
| `DEFAULT_VOICE` | `zf_001` | 默认音色 |
| `DEFAULT_SPEED` | `1.0` | 默认语速 |
| `MAX_TEXT_LEN` | `5000` | 单次请求最大文本长度 |
| `MAX_SEGMENT_CHARS` | `120` | TTS 分段最大字符数 |
| `SILENCE_MS_BETWEEN_SEGMENTS` | `120` | 分段拼接时插入的静音长度，单位毫秒 |
| `MAX_CONCURRENCY` | CPU 核数 | 同时进入推理区的最大请求数（默认取 `os.cpu_count()`，即逻辑核数；超线程机器上建议按物理核手动设小）|
| `QUEUE_TIMEOUT` | `30.0` | 等待推理槽位的超时时间，单位秒 |
| `ORT_THREADS` | CPU 核数 | 期望的推理线程数，会写入 `OMP_NUM_THREADS` / `ORT_NUM_THREADS` 等环境变量。注意：当前 `kokoro-onnx` 未暴露 ONNX Runtime `SessionOptions`，且默认 onnxruntime 为非 OpenMP 构建，该变量在多数环境下不会真正改变推理线程数，onnxruntime 仍按机器核数自动选择。此项目前主要作为预留与提示，详见“当前限制”。 |
| `SAMPLE_RATE` | `24000` | 输出采样率配置，当前模型实际输出为 24kHz |

示例：通过 `MAX_CONCURRENCY` 限制并发，这是控制 CPU 占用最直接有效的方式（线程数变量的局限见环境变量表与“当前限制”）。

```bash
docker run -d -p 8080:8080 \
  -e MAX_CONCURRENCY=2 \
  --name kokoro-zh-tts \
  kokoro-zh-tts
```

## 模型挂载与持久化

镜像在构建阶段已内置模型，默认 `docker run` 无需联网、无需挂载即可启动（这是首选的开箱即用方式）。

当你希望把模型放到宿主机管理——例如避免镜像重建后重复占用空间、多个容器共享同一份模型、或换用自定义模型——可以把模型目录挂载到容器的 `/app/models`：

```bash
# 先把模型下载到宿主机目录（也可跳过，留空目录让容器首次启动时自动下载）
./scripts/fetch_models.sh

docker run -d -p 8080:8080 \
  -v "$(pwd)/models:/app/models" \
  --name kokoro-zh-tts \
  xsdhy/kokoro-zh-tts:latest
```

挂载行为说明：

- 挂载目录**已包含模型** → 直接使用，零网络依赖。
- 挂载目录**为空** → 容器入口脚本 `docker-entrypoint.sh` 会自动下载一次模型到该目录（受 `MODELS_AUTO_DOWNLOAD` 控制，默认开启）。由于目录在宿主机上持久化，**之后重启或重建容器都会直接复用，不再重复下载**。
- 想强制完全离线、即使挂载空目录也不下载 → 设 `MODELS_AUTO_DOWNLOAD=0`，并自行保证目录内有模型文件。

> 提示：模型下载脚本 `scripts/fetch_models.sh` 使用默认文件名。若通过 `MODEL_FILE` 等变量改了文件名，自动下载不会匹配你的自定义名，此时请手动准备模型文件。

## 实现说明

### 后端启动流程

1. `backend.app.main` 创建 FastAPI 应用。
2. `lifespan` 在应用启动时调用 `engine.load()` 预加载模型。
3. 如果模型资产缺失，进程不会直接退出；`/health` 会返回 `model_loaded=false`，`/api/tts` 会返回明确错误。
4. 如果存在前端构建产物，后端挂载 `/assets` 并在 `/` 返回 `index.html`。
5. 所有非 API 路由走 SPA fallback，便于前端刷新页面。

### TTS 合成流程

```text
HTTP 请求
  ↓
Pydantic 校验 text / voice / speed / format
  ↓
等待 inference_gate 推理槽位
  ↓
文本归一化
  ↓
按标点和长度切分文本
  ↓
ZHG2P 把中文文本转音素，英文片段走 espeak-ng 回退
  ↓
Kokoro ONNX 分段推理
  ↓
numpy 转单声道 float32
  ↓
后置重采样实现 speed 语速
  ↓
分段之间插入短静音并拼接
  ↓
soundfile 编码为 PCM 16-bit WAV
  ↓
返回 audio/wav
```

### 为什么语速在后处理实现

Kokoro v1.1 中文模型的原生 `speed` 在小数和低速场景存在不稳定问题。当前实现统一用 `speed=1.0` 调模型，再用 `numpy.interp` 对音频样本做线性插值变速：

- `speed > 1.0`：缩短音频，听起来更快。
- `speed < 1.0`：拉长音频，听起来更慢。

这种方式不依赖 `ffmpeg` 或 `scipy`，能保持镜像更小，稳定性优先于复杂音频处理。

### 文本切分策略

`split_text()` 使用三层切分：

1. 优先按句末标点切分，例如 `。！？；：`。
2. 单句过长时按逗号、顿号、空白等软断点继续切分。
3. 仍然过长时按固定长度硬切，确保单段不超过 `MAX_SEGMENT_CHARS`。

切分后会合并过短片段，减少推理次数。分段拼接时会插入短静音，避免长文本连续拼接过于突兀。

### 并发控制

`/api/tts` 是 CPU 密集型接口。为了避免同时推理过多导致整体延迟失控，服务使用 `asyncio.Semaphore` 做推理闸门：

- 请求进入 `/api/tts` 后先等待推理槽位。
- 等待时间超过 `QUEUE_TIMEOUT` 返回 503。
- 拿到槽位后，实际同步推理通过 `asyncio.to_thread()` 放到线程池执行，避免阻塞 FastAPI 事件循环。

### 静态文件托管

后端会按顺序查找前端构建产物：

1. 本地开发布局：`frontend/dist`
2. Docker 运行时布局：`/app/static`
3. 兼容布局：`static`

找到 `index.html` 后：

- `/` 返回前端入口。
- `/assets/*` 返回 Vite 构建产物。
- 其他非 API 路径返回 `index.html`，支持 SPA 刷新。

## Docker 构建说明

Dockerfile 使用三阶段构建：

### 1. `frontend` 阶段

```text
node:20-slim
  ↓
npm ci
  ↓
npm run build
  ↓
生成 /fe/dist
```

该阶段只负责构建 React/Vite 前端，不进入最终运行时镜像。

### 2. `assets` 阶段

```text
python:3.11-slim
  ↓
安装 curl / ca-certificates
  ↓
运行 scripts/fetch_models.sh
  ↓
下载并校验模型文件
```

模型下载完成后放在 `/workspace/models`，最终只复制模型资产到运行时镜像。

### 3. 运行时阶段

```text
python:3.11-slim
  ↓
安装 espeak-ng / libsndfile1 / curl
  ↓
pip install backend/requirements.txt
  ↓
复制 backend/app 与 scripts
  ↓
复制模型资产到 /app/models（可被挂载卷覆盖）
  ↓
复制前端 dist 到 /app/static
  ↓
docker-entrypoint.sh（模型缺失则自动下载）→ uvicorn app.main:app
```

运行时镜像只保留必要依赖，并清理 apt 缓存。最近一次本地构建镜像大小约 `1.02GB`。

## 持续集成与镜像发布

仓库内置 GitHub Actions 工作流 `.github/workflows/docker-publish.yml`，在推送到 `main`/`master`、打 `v*` tag 或手动触发时，自动构建镜像并推送到 Docker Hub。

镜像名为 `<Docker Hub 用户名>/kokoro-zh-tts`，每次发布打两个 tag：

- `latest`：最新版本。
- `YYYYMMDD`：按构建当天日期生成的版本（如 `20260603`），便于回滚到指定日期的镜像。

使用前需在仓库 **Settings → Secrets and variables → Actions** 中配置以下 Secret：

| Secret | 说明 |
|---|---|
| `DOCKERHUB_USERNAME` | Docker Hub 用户名，同时用作镜像名前缀 |
| `DOCKERHUB_TOKEN` | Docker Hub 访问令牌（在 Docker Hub → Account Settings → Security 创建，建议用 Access Token 而非密码） |

手动触发：在 GitHub 仓库 **Actions** 页选择该工作流并点击 **Run workflow**。

## 验证脚本

### 冒烟测试

```bash
.venv/bin/python scripts/smoke_tts.py
```

用途：验证最小链路 `text -> G2P -> Kokoro -> WAV` 能跑通。

### 边界用例测试

```bash
.venv/bin/python scripts/check_edge_cases.py
```

覆盖：

- 超长文本
- 纯英文
- 中英混排
- 特殊符号
- 空输入

### 资源观察

```bash
.venv/bin/python scripts/observe_resources.py
```

最近一次本地观察结果：

| 项 | 结果 |
|---|---:|
| 模型加载耗时 | 3.84s |
| 短句合成耗时 | 1.38s |
| 短句音频时长 | 2.03s |
| 加载后最大常驻内存 | 877.5 MB |
| 合成后最大常驻内存 | 984.3 MB |

## 手动验证命令

构建并启动：

```bash
docker build -t kokoro-zh-tts:local .
docker run -d -p 8080:8080 --name kokoro-zh-tts-test kokoro-zh-tts:local
```

检查健康状态：

```bash
curl http://127.0.0.1:8080/health
docker inspect --format '{{.State.Health.Status}}' kokoro-zh-tts-test
```

生成音频：

```bash
curl -fsS -X POST http://127.0.0.1:8080/api/tts \
  -H 'Content-Type: application/json' \
  -d '{"text":"容器验证通过。","voice":"zf_001","speed":1.0}' \
  -o /tmp/docker_tts.wav

file /tmp/docker_tts.wav
```

查看镜像大小：

```bash
docker image ls kokoro-zh-tts:local
```

清理测试容器：

```bash
docker rm -f kokoro-zh-tts-test
```

## 常见问题

### `/health` 返回 `model_loaded=false`

通常是模型资产缺失或路径不正确。先检查：

```bash
ls -lh models/
```

本地开发可重新下载模型：

```bash
./scripts/fetch_models.sh
```

如果使用自定义模型目录，确认 `MODEL_DIR` 指向包含以下文件的目录：

- `kokoro-v1.1-zh.onnx`
- `voices-v1.1-zh.bin`
- `config.json`

### 纯英文或中英混排无法发音

确认系统安装了 `espeak-ng`。Docker 镜像内已包含该依赖；本地开发环境需要自行安装。

### 请求返回 503

表示请求等待推理槽位超时。可以：

- 降低客户端并发。
- 增大 `QUEUE_TIMEOUT`。
- 根据机器 CPU 和内存情况调整 `MAX_CONCURRENCY`。

### Docker 构建很慢

构建阶段会下载模型文件，其中中文 ONNX 模型较大。首次构建耗时主要取决于网络速度；后续构建通常可复用 Docker layer cache。

### 前端页面打不开，但 API 正常

本地开发时需要先构建前端：

```bash
cd frontend
npm run build
```

Docker 镜像中已经包含构建后的前端静态文件。

## 当前限制

- 当前只支持 WAV 输出。
- 当前没有流式 TTS，`/api/tts` 会在完整音频生成后一次性返回。
- 当前没有用户鉴权，适合本地或受控内网使用。
- 语速采用线性插值后处理，稳定但不是专业级时间拉伸算法。
- CPU 推理速度与机器性能、文本长度、并发数强相关。
- Web GUI 为最小演示界面，部分参数（如文本字数上限 `5000`）在前端写死，未与后端 `MAX_TEXT_LEN` 等配置联动；最终校验以后端为准。
- `ORT_THREADS` 等线程数变量受 `kokoro-onnx` / onnxruntime 实现限制，多数环境下不会真正改变推理线程数（见环境变量表）。若需严格控制 CPU 占用，建议优先用 `MAX_CONCURRENCY` 限制并发，并配合容器 CPU quota。
- 长文本分段推理时，若某个分段合成失败，当前会整体返回错误而非跳过该段。
- 多音字、数字、生僻字以及部分中英混排的读法可能不完全准确，受 G2P 能力限制。
- 模型未加载时 `/health` 返回 `status=degraded`，但 HTTP 状态码仍为 `200`；内置 HEALTHCHECK 不会据此判定容器不健康，编排侧如需感知模型状态，应解析响应体的 `model_loaded` 字段。
- 服务端错误（模型资产缺失、合成失败）目前以 `400` 返回（见上文错误码表），而非 `5xx`。

## 许可与商用

| 组成 | 许可证 | 商用 |
|---|---|---|
| `kokoro-onnx` 推理库 | MIT | 允许 |
| Kokoro-82M 模型权重 | Apache-2.0 | 允许 |

模型与推理库均为宽松许可，可用于商业场景；使用时请遵循各自许可证中的署名等要求。其余第三方依赖（FastAPI、misaki、espeak-ng 等）请以其各自仓库声明的许可证为准。

