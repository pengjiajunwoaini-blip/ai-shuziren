# AI数字人实时交互系统

<p align="center">
  <img src="frontend/public/favicon.svg" alt="Logo" width="80" height="80">
</p>

<p align="center">
  商用级别的AI数字人实时语音交互平台
</p>

<p align="center">
  <a href="#功能特性">功能特性</a> •
  <a href="#系统架构">系统架构</a> •
  <a href="#快速开始">快速开始</a> •
  <a href="#api文档">API文档</a> •
  <a href="#部署指南">部署指南</a>
</p>

---

## 功能特性

### 核心功能

- **实时语音交互** - 支持WebRTC低延迟语音传输，端到端延迟<500ms
- **智能VAD检测** - 实时语音活动检测，自动过滤静音片段
- **流式ASR识别** - 基于Faster Whisper的流式语音识别，支持实时转写
- **流式LLM响应** - 对接OpenAI/Anthropic等大语言模型，支持上下文对话
- **流式TTS合成** - 高质量语音合成，支持多种音色和情感
- **唇形同步驱动** - 实时音频唇形数据提取，精准同步数字人口型
- **语音打断支持** - 用户随时语音打断，即时清空当前AI链路

### 技术亮点

- 全链路流式处理，最大化降低交互延迟
- 微服务架构设计，支持弹性伸缩
- 完善的会话管理和上下文维护
- 企业级安全防护和数据隐私保护
- 全面的监控和日志系统

## 系统架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           用户端 (Web/Mobile)                            │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  WebRTC音视频采集  │  数字人渲染引擎  │  交互UI界面              │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                                    │ WebRTC
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                         SRS流媒体服务器                                  │
│  ┌──────────────────┐  ┌──────────────────┐  ┌────────────────────┐   │
│  │  上行流(用户音频) │  │  下行流(AI输出)  │  │  流鉴权/状态监控   │   │
│  └──────────────────┘  └──────────────────┘  └────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                           AI处理服务器                                   │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────────┐  │
│  │  会话管理   │  │  ASR服务   │  │  LLM服务   │  │   TTS服务      │  │
│  │            │  │            │  │            │  │                │  │
│  │ • 会话创建  │  │ • VAD检测  │  │ • 上下文   │  │ • 流式合成     │  │
│  │ • 上下文   │  │ • 流式识别 │  │ • 流式生成 │  │ • 多音色支持   │  │
│  │ • 生命周期 │  │ • 多语言   │  │ • 多模型   │  │                │  │
│  └────────────┘  └────────────┘  └────────────┘  └────────────────┘  │
│                                                                         │
│  ┌────────────────────────┐  ┌──────────────────────────────────────┐ │
│  │      唇形驱动服务       │  │           交互管道编排                │ │
│  │                        │  │                                      │ │
│  │ • 音素提取             │  │ Audio → ASR → LLM → TTS → LipSync   │ │
│  │ • 唇形数据生成          │  │          ↓                          │ │
│  │ • 平滑动画             │  │   全链路超时/异常容错                 │ │
│  └────────────────────────┘  └──────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┼───────────────┐
                    ▼               ▼               ▼
            ┌────────────┐  ┌────────────┐  ┌────────────┐
            │   Redis    │  │  MongoDB   │  │ Prometheus │
            │   缓存     │  │   存储     │  │   监控     │
            └────────────┘  └────────────┘  └────────────┘
```

## 交互流程

### 完整交互时序

```
1. 用户点击「开启语音」
   └─> 系统分配唯一用户会话ID
   └─> 端侧WebRTC采集语音(含降噪/回声消除/VAD检测)
   └─> 携带用户ID推送到SRS专属上行流
   └─> SRS完成流鉴权与状态记录

2. AI服务器按用户ID从SRS拉取专属语音流
   └─> 经VAD过滤无效静音
   └─> 流式ASR实时转文字并逐句/逐字输出
   └─> 对接流式LLM(携带会话上下文)逐字生成回复
   └─> 文本流式缓冲优化后送入流式TTS合成连续语音
   └─> 自研唇形驱动提取音频对应唇形数据
   └─> 全链路设置超时与异常容错机制

3. 合成后的连续语音流 + 实时唇形控制数据
   └─> 传输至数字人渲染端
   └─> 渲染端同步驱动数字人唇形、动作与语音播放
   └─> 支持用户语音实时打断，触发时立即清空当前AI链路

4. 数字人渲染端将实时合成的音视频流
   └─> 携带用户ID推送到SRS专属下行流
   └─> SRS完成流同步与状态监控

5. SRS通过WebRTC将用户专属数字人流
   └─> 低延迟分发至对应用户端
   └─> 端侧自适应网络状态播放，同步展示交互状态提示

6. 用户正常回应/主动语音打断/关闭语音对话
   └─> 系统维护会话上下文与生命周期
   └─> 循环执行交互流程
```

## 快速开始

### 环境要求

- Docker 20.10+
- Docker Compose 2.0+
- Node.js 18+ (开发环境)
- Python 3.11+ (开发环境)
- CUDA 11.8+ (GPU加速，可选)

### 使用Docker部署

```bash
# 克隆项目
git clone https://github.com/your-repo/ai-digital-human.git
cd ai-digital-human

# 配置环境变量
cp .env.example .env
# 编辑.env文件，填入必要的API密钥

# 启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 访问系统
# 前端: http://localhost:3000
# API文档: http://localhost:8000/docs
```

### 开发环境

#### 后端

```bash
cd backend

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或 venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 启动开发服务器
python main.py
```

#### 前端

```bash
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

## 配置说明

### 环境变量

| 变量名 | 描述 | 默认值 |
|--------|------|--------|
| `LLM__PROVIDER` | LLM提供商 (openai/anthropic) | openai |
| `LLM__API_KEY` | LLM API密钥 | - |
| `LLM__MODEL_NAME` | 模型名称 | gpt-4-turbo-preview |
| `TTS__PROVIDER` | TTS提供商 (edge/azure) | edge |
| `TTS__VOICE` | 语音名称 | zh-CN-XiaoxiaoNeural |
| `ASR__MODEL_NAME` | ASR模型 | large-v3 |
| `ASR__DEVICE` | 计算设备 (cuda/cpu) | cuda |
| `REDIS__HOST` | Redis地址 | localhost |
| `MONGODB__URI` | MongoDB连接URI | mongodb://localhost:27017 |

### 可用语音

| 语音ID | 名称 | 性别 |
|--------|------|------|
| zh-CN-XiaoxiaoNeural | 晓晓 | 女 |
| zh-CN-YunxiNeural | 云希 | 男 |
| zh-CN-YunjianNeural | 云健 | 男 |
| zh-CN-XiaoyiNeural | 晓伊 | 女 |

## API文档

### REST API

#### 创建会话

```http
POST /api/v1/sessions
Content-Type: application/json

{
  "user_id": "optional-user-id",
  "device_info": {},
  "metadata": {}
}
```

#### 开始会话

```http
POST /api/v1/sessions/{session_id}/start
```

#### 打断会话

```http
POST /api/v1/sessions/{session_id}/interrupt
```

#### 文本对话

```http
POST /api/v1/sessions/{session_id}/chat
Content-Type: application/json

{
  "text": "你好，请介绍一下你自己"
}
```

### WebSocket API

连接地址: `ws://host/api/v1/ws/{session_id}`

#### 客户端消息

```json
// 开始音频
{"type": "audio_start"}

// 发送音频数据
{"type": "audio", "data": "base64_audio_data", "sample_rate": 16000}

// 结束音频
{"type": "audio_end"}

// 发送文本
{"type": "text", "data": "你好"}

// 打断
{"type": "interrupt"}
```

#### 服务端消息

```json
// ASR部分结果
{"type": "asr_partial", "text": "你好", "timestamp": 1234567890}

// ASR最终结果
{"type": "asr_final", "text": "你好，请问有什么可以帮助你的？", "timestamp": 1234567890}

// LLM令牌
{"type": "llm_token", "token": "你", "timestamp": 1234567890}

// 唇形数据
{"type": "lipsync", "frame": {"timestamp": 0.1, "viseme": "aa", "mouth_open": 0.8}}

// 状态更新
{"type": "status", "state": "listening"}
```

## 部署指南

### 生产环境部署

```bash
# 使用生产配置启动
docker-compose --profile production up -d

# 配置SSL证书
# 将证书放入 nginx/ssl/ 目录
```

### Kubernetes部署

```bash
# 应用Kubernetes配置
kubectl apply -f k8s/

# 查看部署状态
kubectl get pods -n digital-human
```

### 性能优化

1. **GPU加速**：启用CUDA加速ASR和TTS
2. **负载均衡**：使用Nginx负载均衡多个后端实例
3. **缓存优化**：合理配置Redis缓存策略
4. **流媒体优化**：调整SRS配置以适应网络环境

## 监控

启用监控功能：

```bash
docker-compose --profile monitoring up -d
```

访问地址：
- Prometheus: http://localhost:9090
- Grafana: http://localhost:3001 (admin/admin)

## 项目结构

```
ai-digital-human/
├── backend/                 # 后端服务
│   ├── api/                # API路由
│   ├── config/             # 配置管理
│   ├── models/             # 数据模型
│   ├── services/           # 核心服务
│   │   ├── asr_service.py      # ASR服务
│   │   ├── llm_service.py      # LLM服务
│   │   ├── tts_service.py      # TTS服务
│   │   ├── lipsync_service.py  # 唇形服务
│   │   ├── session_manager.py  # 会话管理
│   │   ├── webrtc_service.py   # WebRTC服务
│   │   ├── stream_service.py   # 流服务
│   │   └── pipeline.py         # 交互管道
│   ├── main.py             # 主入口
│   ├── requirements.txt    # Python依赖
│   └── Dockerfile
├── frontend/               # 前端应用
│   ├── src/
│   │   ├── components/     # React组件
│   │   ├── pages/          # 页面
│   │   ├── services/       # API服务
│   │   ├── store/          # 状态管理
│   │   └── types/          # TypeScript类型
│   ├── package.json
│   └── Dockerfile
├── srs/                    # SRS配置
│   └── conf/
├── nginx/                  # Nginx配置
├── monitoring/             # 监控配置
├── scripts/                # 脚本
├── docker-compose.yml      # Docker编排
├── .env.example           # 环境变量模板
└── README.md
```

## 技术栈

### 后端
- **框架**: FastAPI
- **ASR**: Faster Whisper
- **LLM**: OpenAI / Anthropic API
- **TTS**: Edge TTS / Azure TTS
- **WebRTC**: aiortc
- **数据库**: MongoDB, Redis
- **流媒体**: SRS

### 前端
- **框架**: React 18 + TypeScript
- **状态管理**: Zustand
- **UI**: Tailwind CSS + Framer Motion
- **WebRTC**: 原生 WebRTC API
- **3D渲染**: Three.js (可扩展)

## 许可证

MIT License

## 贡献指南

欢迎提交Issue和Pull Request！

1. Fork本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建Pull Request

## 联系方式

如有问题或建议，请提交Issue或联系维护者。
