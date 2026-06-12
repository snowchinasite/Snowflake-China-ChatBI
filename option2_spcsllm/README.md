# 方案二：SPCS 本地 LLM 部署

> 基于 Snowflake Container Services (SPCS) 的私有化 LLM 解决方案。在 Snowflake 平台内部署和运行开源大语言模型，确保数据不出数据平台，满足企业数据合规要求。

---

## 🎯 支持的模型

| 模型 | 大小 | 说明 | 部署脚本 |
|-----|------|------|---------|
| **Qwen/Qwen2.5-1.5B-Instruct** | ~3GB | 阿里通义千问，中英文通用 | `deploy.sh` |
| **deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B** | ~3GB | DeepSeek-R1 蒸馏版，支持推理链 | `deploy_deepseek.sh` |
| deepseek-ai/deepseek-coder-1.3b-instruct | ~2.5GB | DeepSeek 代码生成优化 | `deploy_deepseek.sh` |

---

## 📌 背景

### 方案价值

本方案基于 **Snowflake Container Services (SPCS)** 为中国区客户提供强大的 AI 能力：

- ✅ **数据合规**：模型完全运行在 Snowflake 平台内，数据不出数据平台，满足合规要求
- ✅ **开箱即用**：通过 UDF 提供与 Cortex LLM 类似的调用体验，无需改变现有工作流
- ✅ **灵活定制**：可自由选择和部署开源模型，满足不同业务场景需求
- ✅ **成本可控**：GPU 按需使用，支持自动暂停，有效控制成本

### 解决思路

我们设计了一个基于 **Snowflake Container Services (SPCS)** 的自托管 LLM 方案：

1. **使用开源模型**：支持 Qwen、DeepSeek 等多种开源模型
2. **本地化部署**：模型完全运行在 Snowflake 平台内，数据不出数据平台
3. **无缝集成**：通过 UDF 提供与 Cortex LLM 类似的调用体验
4. **GPU 加速**：利用 SPCS 的 GPU 计算池实现高效推理
5. **服务管理**：支持通过 Streamlit 应用管理服务（启动/暂停）

---

## 🏗️ 架构设计

### 架构图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         Snowflake China Region                               │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        User Applications                             │    │
│  │  ┌─────────────┐  ┌─────────────────┐  ┌──────────────────────────┐ │    │
│  │  │ Streamlit   │  │  SQL Worksheet  │  │  BI Tools (Tableau etc.) │ │    │
│  │  └──────┬──────┘  └────────┬────────┘  └────────────┬─────────────┘ │    │
│  └─────────┼──────────────────┼────────────────────────┼───────────────┘    │
│            │                  │                        │                     │
│            ▼                  ▼                        ▼                     │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                     QWEN_COMPLETE() UDF                              │    │
│  │          Service Function → SPCS Service Endpoint                    │    │
│  └─────────────────────────────────┬───────────────────────────────────┘    │
│                                    │                                         │
│  ┌─────────────────────────────────▼───────────────────────────────────┐    │
│  │              Snowflake Container Services (SPCS)                     │    │
│  │  ┌───────────────────────────────────────────────────────────────┐  │    │
│  │  │                   GPU Compute Pool (GPU_NV_S)                  │  │    │
│  │  │                    NVIDIA T4 / A10 GPU                         │  │    │
│  │  │  ┌─────────────────────────────────────────────────────────┐  │  │    │
│  │  │  │              QWEN_MODEL_SERVICE Container                │  │  │    │
│  │  │  │  ┌─────────────────┐    ┌─────────────────────────────┐ │  │  │    │
│  │  │  │  │  Snowflake      │    │    vLLM / Transformers      │ │  │  │    │
│  │  │  │  │  Proxy (:8001)  │───▶│    Inference (:8000)        │ │  │  │    │
│  │  │  │  │                 │    │                             │ │  │  │    │
│  │  │  │  │  - 格式转换      │    │  - Qwen2.5-1.5B-Instruct   │ │  │  │    │
│  │  │  │  │  - 健康检查      │    │  - GPU 推理                 │ │  │  │    │
│  │  │  │  └─────────────────┘    └─────────────────────────────┘ │  │  │    │
│  │  │  └─────────────────────────────────────────────────────────┘  │  │    │
│  │  └───────────────────────────────────────────────────────────────┘  │    │
│  │                                    │                                 │    │
│  │                                    │ External Access Integration     │    │
│  │                                    ▼                                 │    │
│  │  ┌───────────────────────────────────────────────────────────────┐  │    │
│  │  │              Model Download (首次启动)                         │  │    │
│  │  │    ┌─────────────────┐    ┌────────────────────────────────┐  │  │    │
│  │  │    │  HF-Mirror      │    │   ModelScope                   │  │  │    │
│  │  │    │  (hf-mirror.com)│    │   (modelscope.cn)              │  │  │    │
│  │  │    │  ✓ 推荐          │    │   ✓ 备用                        │  │  │    │
│  │  │    └─────────────────┘    └────────────────────────────────┘  │  │    │
│  │  └───────────────────────────────────────────────────────────────┘  │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 架构说明

#### 1. 用户层 (User Applications)

- **Streamlit in Snowflake**: 构建交互式 AI 应用
- **SQL Worksheet**: 直接在 SQL 中调用 LLM
- **BI Tools**: 与 Tableau、Power BI 等工具集成

#### 2. 服务接口层 (UDF)

```sql
-- 用户调用方式
SELECT SPCS_CHINA.MODEL_SERVICE.QWEN_COMPLETE(
  '{"model":"Qwen/Qwen2.5-1.5B-Instruct","messages":[{"role":"user","content":"你好"}]}'
);
```

- 使用 **Service Function** 将 UDF 请求路由到 SPCS 服务
- 自动处理 Snowflake 的批量请求格式 (`{"data": [[row_id, payload], ...]}`)

#### 3. SPCS 服务层 (Container Services)

**GPU 计算池**：
- 实例类型：`GPU_NV_S` (NVIDIA T4 16GB / A10 24GB)
- 自动扩缩：MIN_NODES=1, MAX_NODES=2
- 自动暂停：600 秒无请求后自动暂停

**容器架构**：
- **Snowflake Proxy (Port 8001)**: 处理 Snowflake Service Function 的特殊请求格式
- **vLLM / Transformers (Port 8000)**: 高性能 LLM 推理引擎

#### 4. 模型下载层 (External Access)

由于网络限制，我们配置了两个模型下载源：

| 下载源 | 域名 | 优先级 | 说明 |
|-------|------|--------|------|
| HF-Mirror | hf-mirror.com | ✅ 推荐 | HuggingFace 国内镜像，速度快 |
| ModelScope | modelscope.cn | 备用 | 阿里云模型库 |

---

## 📋 实施先决条件

### ✅ 部署前检查清单

在开始部署前，请逐一确认以下条件。**任何一项不满足都会导致部署失败：**

```
□ 1. Snowflake 账户为中国区 (*.snowflakecomputing.cn)
□ 2. 当前用户拥有 ACCOUNTADMIN 角色
□ 3. 账户已启用 SPCS 功能（执行 SHOW COMPUTE POOLS 不报错即可）
□ 4. 账户有 GPU 计算池配额（联系 Snowflake 客户经理确认）
□ 5. 本地已安装 Docker Desktop 并切换到 Linux 容器模式
□ 6. 本地已安装 Snowflake CLI (snow) 并配置了连接
□ 7. 本地网络可以访问 Docker Hub 或 DaoCloud 镜像源
□ 8. 本地磁盘剩余空间 > 20GB（vLLM 基础镜像约 15GB）
```

**如何确认 SPCS 和 GPU 配额：**

```sql
-- 确认 SPCS 功能可用
SHOW COMPUTE POOLS;

-- 尝试创建计算池（如果报 quota 错误说明需要申请配额）
-- 联系 Snowflake 中国区客户经理或 SE 申请 GPU_NV_S 配额
```

**如何安装 Snowflake CLI：**

```bash
# macOS
brew install snowflake-cli

# pip 安装
pip install snowflake-cli

# 配置连接
snow connection add
# 按提示输入 account, user, password 等信息

# 验证连接
snow connection test -c <connection_name>
```

### Snowflake 环境要求

| 要求 | 说明 | 如何确认 |
|-----|------|---------|
| **Snowflake 账户** | 中国区账户 (*.snowflakecomputing.cn) | 登录 URL 以 `.cn` 结尾 |
| **角色权限** | ACCOUNTADMIN | `SELECT CURRENT_ROLE()` |
| **SPCS 功能** | 已启用 Container Services | `SHOW COMPUTE POOLS` 不报错 |
| **GPU 配额** | 需提前联系 Snowflake 预留 GPU quota | 联系客户经理/SE |

### 本地开发环境

| 工具 | 版本要求 | 用途 | 安装方式 |
|-----|---------|------|---------|
| **Docker Desktop** | 20.10+ | 构建容器镜像 | [下载](https://www.docker.com/products/docker-desktop/) |
| **Snowflake CLI (snow)** | 3.0+ | 执行 SQL、推送镜像 | `pip install snowflake-cli` |
| **Python** | 3.9+ | （可选）本地测试 | - |

> ⚠️ **Mac Apple Silicon (M1/M2/M3) 用户注意：** SPCS 运行在 Linux/amd64 平台，构建镜像时**必须**指定 `--platform linux/amd64`，否则容器无法启动。详见下方构建步骤。

### 网络要求

确保 SPCS 服务可以访问以下域名：

```
# HF-Mirror (推荐)
hf-mirror.com:443
cdn-lfs.hf-mirror.com:443

# ModelScope (备用)
modelscope.cn:443
www.modelscope.cn:443
cdn-lfs-cn-1.modelscope.cn:443
cdn-lfs-cn-2.modelscope.cn:443
```

---

## 🚀 快速开始

### 一键部署 Qwen 模型

```bash
# 前置要求：已安装 snow CLI 并配置好连接
# 验证: snow connection test -c <connection_name>

# 设置环境变量
export SNOWFLAKE_ACCOUNT="your_account"
export SNOWFLAKE_USER="your_user"

# 运行一键部署
./deploy.sh deploy

# 或者分步执行
./deploy.sh build    # 仅构建镜像
./deploy.sh push     # 构建并推送
./deploy.sh sql      # 仅执行 SQL
```

### 一键部署 DeepSeek 模型

```bash
# 使用 china_dev 连接部署 DeepSeek
./deploy_deepseek.sh deploy

# 其他命令
./deploy_deepseek.sh status   # 查看状态
./deploy_deepseek.sh logs     # 查看日志
./deploy_deepseek.sh test     # 测试服务
./deploy_deepseek.sh cleanup  # 清理资源
```

> 详细 DeepSeek 部署说明请参考 [DEPLOY_DEEPSEEK.md](./DEPLOY_DEEPSEEK.md)

### 手动部署步骤

详细步骤请参考下方的 [实施过程](#-实施过程) 章节。

---

## 🔧 实施过程

### 步骤概览

```
┌────────────────────────────────────────────────────────────────────┐
│                         部署流程                                    │
│                                                                     │
│   Step 1          Step 2          Step 3          Step 4           │
│  ┌─────────┐    ┌─────────────┐  ┌───────────┐  ┌─────────────┐   │
│  │ 创建     │    │ 配置        │  │ 构建并    │  │ 创建服务    │   │
│  │ 计算池   │───▶│ 网络访问    │─▶│ 推送镜像  │─▶│ 和 UDF     │   │
│  └─────────┘    └─────────────┘  └───────────┘  └─────────────┘   │
│                                                                     │
└────────────────────────────────────────────────────────────────────┘
```

### Step 1: 创建数据库和计算池

```sql
-- 使用 ACCOUNTADMIN 角色
USE ROLE ACCOUNTADMIN;

-- 创建数据库和 Schema
CREATE DATABASE IF NOT EXISTS SPCS_CHINA;
CREATE SCHEMA IF NOT EXISTS SPCS_CHINA.MODEL_SERVICE;

-- 创建 GPU 计算池
CREATE COMPUTE POOL IF NOT EXISTS GPU_NV_S_POOL
    MIN_NODES = 1
    MAX_NODES = 2
    INSTANCE_FAMILY = GPU_NV_S
    AUTO_RESUME = TRUE
    AUTO_SUSPEND_SECS = 600
    COMMENT = 'GPU compute pool for LLM inference service (China Region)';

-- 验证计算池创建成功
SHOW COMPUTE POOLS;
DESC COMPUTE POOL GPU_NV_S_POOL;
```

### Step 2: 配置外部网络访问

```sql
USE DATABASE SPCS_CHINA;
USE SCHEMA MODEL_SERVICE;

-- 创建网络规则：允许访问模型下载源
CREATE OR REPLACE NETWORK RULE modelscope_network_rule
    MODE = EGRESS
    TYPE = HOST_PORT
    VALUE_LIST = (
        -- HF-Mirror (推荐)
        'hf-mirror.com:443',
        'cdn-lfs.hf-mirror.com:443',
        -- ModelScope (备用)
        'www.modelscope.cn:443',
        'modelscope.cn:443',
        'cdn-lfs-cn-1.modelscope.cn:443',
        'cdn-lfs-cn-2.modelscope.cn:443'
    )
    COMMENT = 'Network rule for model download';

-- 创建外部访问集成
CREATE OR REPLACE EXTERNAL ACCESS INTEGRATION modelscope_access_integration
    ALLOWED_NETWORK_RULES = (modelscope_network_rule)
    ENABLED = TRUE
    COMMENT = 'External access for model download';
```

### Step 3: 创建镜像仓库并推送 Docker 镜像

```sql
-- 创建镜像仓库
CREATE IMAGE REPOSITORY IF NOT EXISTS MODEL_SERVICE_REPO
    COMMENT = 'Image repository for SPCS model service';

-- 获取仓库 URL
SHOW IMAGE REPOSITORIES LIKE 'MODEL_SERVICE_REPO';
-- 从结果中的 repository_url 列复制完整 URL
-- 示例输出: <org>-<account>.registry.snowflakecomputing.cn/spcs_china/model_service/model_service_repo
```

#### 登录镜像仓库（使用 PAT Token）

由于很多企业账户禁用了用户名/密码登录，推荐使用 **Programmatic Access Token (PAT)** 登录镜像仓库。

**Step 1: 创建 PAT Token**

在 Snowflake 中执行以下 SQL 创建 PAT：

```sql
-- 创建一个有效期 7 天的 PAT Token（可根据需要调整天数）
ALTER USER ADD PROGRAMMATIC ACCESS TOKEN docker_registry_token
    DAYS_TO_EXPIRY = 7
    COMMENT = 'Token for Docker registry login';
```

执行成功后，结果中会显示 `token_name` 和 `token_secret` 两列，**直接从 `token_secret` 列复制 Token 值**。

> **重要提示：**
> - `token_secret` 只在创建时显示一次，请立即复制并安全保存
> - 如需删除 Token：`ALTER USER REMOVE PROGRAMMATIC ACCESS TOKEN docker_registry_token;`
> - 更多信息请参考 [Snowflake PAT 文档](https://docs.snowflake.com/en/user-guide/programmatic-access-tokens)

**Step 2: 查询 Image Repository URL**

```bash
# 使用 Snowflake CLI 查询
snow sql -c <your_connection> -q "SHOW IMAGE REPOSITORIES;"

# 或在 Snowflake Worksheet 中执行
# SHOW IMAGE REPOSITORIES LIKE 'MODEL_SERVICE_REPO';
```

从结果中复制 `repository_url` 列的值，例如：`xxx-xxx.registry.snowflakecomputing.cn/spcs_china/model_service/model_service_repo`

**Step 3: 使用 PAT Token 登录 Docker Registry**

```bash
# 将 <PAT_TOKEN> 替换为 Step 1 中获取的 Token
# 将 <REGISTRY_HOST> 替换为 repository_url 的域名部分
# 将 <YOUR_USERNAME> 替换为您的 Snowflake 用户名

echo "<PAT_TOKEN>" | docker login <REGISTRY_HOST> -u <YOUR_USERNAME> --password-stdin
```

**示例：**

```bash
echo "eyJraWQiOiIz..." | docker login xxx-xxx.registry.snowflakecomputing.cn -u MY_USER --password-stdin
```

> **说明：**
> - 用户名是您的 **Snowflake 用户名**（创建 PAT 的用户）
> - 密码是 **PAT Token**（不是 Snowflake 登录密码）
> - 该用户/角色需要对仓库有 `READ, WRITE ON IMAGE REPOSITORY` 权限

#### 构建与推送镜像

完成 `docker login` 后，执行以下步骤：

```bash
# 设置环境变量（从 SHOW IMAGE REPOSITORIES 结果中复制 repository_url）
export REGISTRY_URL="<org>-<account>.registry.snowflakecomputing.cn/spcs_china/model_service/model_service_repo"

# 1. 构建 Docker 镜像
# ⚠️ 重要：必须指定 --platform linux/amd64（尤其是 Mac M 芯片用户）
cd spcs_china/model_service
docker build --platform linux/amd64 -t qwen-service:latest .

# 注意：首次构建会下载 vLLM 基础镜像 (~15GB)，请确保：
#   - 磁盘空间 > 20GB
#   - 网络稳定（建议使用有线网络）
#   - 构建时间约 10-30 分钟

# 2. 标记并推送镜像
docker tag qwen-service:latest ${REGISTRY_URL}/qwen-service:latest
docker push ${REGISTRY_URL}/qwen-service:latest

# ⚠️ push 可能需要 10-30 分钟（镜像约 15GB）
# 如果超时失败，重新执行 push 命令即可（Docker 支持断点续传）
# 如果反复失败，检查：
#   1. docker login 是否过期（PAT Token 有效期）
#   2. 网络是否稳定
#   3. 尝试在非高峰时段推送

# 3. 验证上传
snow sql -c <your_connection> -q "SHOW IMAGES IN IMAGE REPOSITORY SPCS_CHINA.MODEL_SERVICE.MODEL_SERVICE_REPO;"
```

> 💡 **构建加速技巧：**
> - 如果 DaoCloud 镜像源不可用，可修改 Dockerfile 中 `FROM` 为 `vllm/vllm-openai:v0.7.0`（需要能访问 Docker Hub）
> - 构建后建议 `docker images` 确认镜像存在且大小约 15-18GB

### Step 4: 创建 SPCS 服务

```sql
USE DATABASE SPCS_CHINA;
USE SCHEMA MODEL_SERVICE;

-- 创建服务
CREATE SERVICE IF NOT EXISTS QWEN_MODEL_SERVICE
    IN COMPUTE POOL GPU_NV_S_POOL
    MIN_INSTANCES = 1
    MAX_INSTANCES = 1
    EXTERNAL_ACCESS_INTEGRATIONS = (modelscope_access_integration)
    FROM SPECIFICATION $$
spec:
  containers:
    - name: qwen-service
      image: /spcs_china/model_service/model_service_repo/qwen-service:latest
      env:
        MODEL_NAME: "Qwen/Qwen2.5-1.5B-Instruct"
        HF_ENDPOINT: "https://hf-mirror.com"
      resources:
        requests:
          memory: 8Gi
          cpu: 2
          nvidia.com/gpu: 1
        limits:
          memory: 14Gi
          cpu: 4
          nvidia.com/gpu: 1
      readinessProbe:
        port: 8001
        path: /health
  endpoints:
    - name: qwen-api
      port: 8001
      public: false
$$;

-- 查看服务状态
SELECT SYSTEM$GET_SERVICE_STATUS('QWEN_MODEL_SERVICE');

-- 查看服务日志（监控模型下载进度）
SELECT SYSTEM$GET_SERVICE_LOGS('QWEN_MODEL_SERVICE', 0, 'qwen-service', 50);
```

### Step 5: 创建 UDF 并测试

```sql
-- 创建 Service Function UDF
CREATE OR REPLACE FUNCTION QWEN_COMPLETE(prompt VARCHAR)
RETURNS VARCHAR
SERVICE = QWEN_MODEL_SERVICE
ENDPOINT = 'qwen-api'
MAX_BATCH_ROWS = 1
AS '/v1/chat/completions';

-- 授权给其他角色
GRANT USAGE ON FUNCTION QWEN_COMPLETE(VARCHAR) TO ROLE PUBLIC;

-- 测试调用
SELECT SPCS_CHINA.MODEL_SERVICE.QWEN_COMPLETE(
  '{"model":"Qwen/Qwen2.5-1.5B-Instruct","messages":[{"role":"user","content":"介绍一下 Snowflake 数据云"}]}'
) AS response;
```

---

## 📊 使用示例

### Qwen 模型调用

```sql
-- 简单问答
SELECT SPCS_CHINA.MODEL_SERVICE.QWEN_COMPLETE(
  '{"model":"Qwen/Qwen2.5-1.5B-Instruct","messages":[{"role":"user","content":"什么是数据仓库？"}]}'
);

-- 带系统提示词
SELECT SPCS_CHINA.MODEL_SERVICE.QWEN_COMPLETE(
  '{"model":"Qwen/Qwen2.5-1.5B-Instruct","messages":[
    {"role":"system","content":"你是一个数据分析专家"},
    {"role":"user","content":"如何优化 SQL 查询性能？"}
  ]}'
);
```

### DeepSeek 模型调用

```sql
-- DeepSeek-R1 问答 (带推理链)
SELECT SPCS_CHINA.MODEL_SERVICE.DEEPSEEK_COMPLETE(
  '{"model":"deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B","messages":[{"role":"user","content":"解释什么是机器学习"}]}'
);

-- DeepSeek 代码生成
SELECT SPCS_CHINA.MODEL_SERVICE.DEEPSEEK_COMPLETE(
  '{"model":"deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B","messages":[
    {"role":"system","content":"你是一个编程专家"},
    {"role":"user","content":"用 Python 写一个快速排序算法"}
  ]}'
);
```

### 批量处理

```sql
-- 批量生成产品描述
SELECT 
    product_id,
    product_name,
    QWEN_COMPLETE(
      '{"model":"Qwen/Qwen2.5-1.5B-Instruct","messages":[
        {"role":"system","content":"为以下产品生成简短的营销描述"},
        {"role":"user","content":"' || product_name || '"}
      ]}'
    ) AS ai_description
FROM products
LIMIT 10;
```

### 在 Streamlit 中使用

部署完成后，使用项目根目录的 `streamlit_app.py`，在侧边栏选择 "🖥️ SPCS 本地模型" 即可。

详细说明见 [项目根 README](../README.md#-streamlit-统一应用)。

---

## 💰 成本与性能

### 成本估算

| 组件 | 规格 | 估算成本 (参考) |
|-----|------|---------------|
| GPU 计算池 | GPU_NV_S (T4 16GB) | ~$2-3/小时 |
| 存储 | 镜像 + Stage | < $1/月 |
| 网络 | 内部通信 | 包含 |

**成本优化建议**：
- 设置 `AUTO_SUSPEND_SECS = 600` 自动暂停
- 非工作时间手动暂停服务：`ALTER SERVICE QWEN_MODEL_SERVICE SUSPEND;`

### 性能参考

| 指标 | Qwen2.5-1.5B | 说明 |
|-----|--------------|------|
| 首次启动 | 3-5 分钟 | 包含模型下载 |
| 冷启动 | 60-90 秒 | 模型已缓存 |
| 推理延迟 | 1-3 秒 | 100 tokens 输出 |
| 吞吐量 | ~50 tokens/s | 单请求 |

---

## 🔧 运维管理

### 服务监控

```sql
-- 查看服务状态
SELECT SYSTEM$GET_SERVICE_STATUS('QWEN_MODEL_SERVICE');

-- 查看服务日志
SELECT SYSTEM$GET_SERVICE_LOGS('QWEN_MODEL_SERVICE', 0, 'qwen-service', 100);

-- 查看计算池状态
DESC COMPUTE POOL GPU_NV_S_POOL;
```

### 常用管理命令

```sql
-- 暂停服务（节省成本）
ALTER SERVICE QWEN_MODEL_SERVICE SUSPEND;

-- 恢复服务
ALTER SERVICE QWEN_MODEL_SERVICE RESUME;

-- 重启服务
ALTER SERVICE QWEN_MODEL_SERVICE RESTART;

-- 更新镜像后重新部署
ALTER SERVICE QWEN_MODEL_SERVICE 
    FROM SPECIFICATION $$ ... $$;
```

### 故障排除

| 问题 | 可能原因 | 解决方案 |
|-----|---------|---------|
| 服务启动超时 | 模型下载慢 | 检查网络规则，确认 HF-Mirror 可访问 |
| GPU 不可用 | 计算池配额不足 | 联系 Snowflake 支持增加配额 |
| 推理错误 | 内存不足 | 增加容器内存限制或使用更小模型 |

---

## ❓ 常见问题 FAQ

### 部署阶段

**Q: Docker build 报错 `no matching manifest for linux/arm64`**

A: 你在 Mac M 芯片上构建但没指定平台。必须加 `--platform linux/amd64`：
```bash
docker build --platform linux/amd64 -t qwen-service:latest .
```

**Q: Docker push 一直超时或中断**

A: 镜像约 15GB，推送需要稳定网络。解决方法：
1. 重新执行 `docker push` 命令（支持断点续传）
2. 检查 PAT Token 是否过期：`docker login` 重新登录
3. 如果公司网络限制上传带宽，尝试非工作时间推送
4. 确认 Docker Desktop 的网络代理设置不会干扰推送

**Q: `CREATE COMPUTE POOL` 报错 quota 不足**

A: GPU 配额需要联系 Snowflake 申请：
1. 联系你的客户经理或 SE，说明需要 `GPU_NV_S` 配额
2. 或提交 Support Case

**Q: `CREATE EXTERNAL ACCESS INTEGRATION` 报权限错误**

A: 该操作需要 ACCOUNTADMIN 角色：
```sql
USE ROLE ACCOUNTADMIN;
-- 然后重新执行创建语句
```

**Q: `docker login` 报 `unauthorized` 或 `authentication required`**

A: 常见原因：
1. PAT Token 已过期 — 重新创建：`ALTER USER ADD PROGRAMMATIC ACCESS TOKEN ...`
2. 用户名错误 — 必须用 Snowflake 用户名（大写），不是邮箱
3. Registry 地址错误 — 确认是 `*.registry.snowflakecomputing.cn` 格式
4. 角色权限不足 — 确保有 IMAGE REPOSITORY 的 READ/WRITE 权限

### 服务运行阶段

**Q: 服务状态一直是 PENDING，不变成 READY**

A: 按以下步骤排查：
```sql
-- 1. 查看详细状态
SELECT SYSTEM$GET_SERVICE_STATUS('QWEN_MODEL_SERVICE');

-- 2. 查看容器日志
SELECT SYSTEM$GET_SERVICE_LOGS('QWEN_MODEL_SERVICE', 0, 'qwen-service', 100);
```

常见原因：
- **模型下载中** — 日志显示 "Downloading..." 说明正在下载模型（首次约 3-5 分钟），等待即可
- **hf-mirror 不可达** — 检查 External Access Integration 的网络规则是否正确创建
- **GPU 资源等待** — 计算池节点正在启动，通常 2-3 分钟
- **OOM (内存不足)** — 日志中出现 "Killed" 或 "OOMKilled"，需要增加内存配置

**Q: 服务 READY 但调用 UDF 报错 "Service not ready"**

A: readiness probe 可能刚通过但 vLLM 还在加载模型。等待 30-60 秒后重试。

**Q: UDF 调用返回 `Error: Connection refused` 或 `Error: timeout`**

A: 
1. 确认服务状态是 READY：`SELECT SYSTEM$GET_SERVICE_STATUS('QWEN_MODEL_SERVICE');`
2. 如果服务是 SUSPENDED，需要先恢复：`ALTER SERVICE QWEN_MODEL_SERVICE RESUME;`
3. 恢复后等待 1-2 分钟再调用

**Q: 调用报错 `Error: Invalid JSON`**

A: SQL 中的 JSON 字符串需要注意转义。确保：
- 外层用单引号 `'...'`
- JSON 内部用双引号 `"..."`
- 如果内容包含单引号，需要用 `''` 转义

```sql
-- ✅ 正确
SELECT QWEN_COMPLETE('{"model":"Qwen/Qwen2.5-1.5B-Instruct","messages":[{"role":"user","content":"你好"}]}');

-- ❌ 错误（内部用了单引号）
SELECT QWEN_COMPLETE("{'model':'Qwen/Qwen2.5-1.5B-Instruct',...}");
```

**Q: 每次冷启动都要下载模型，能不能加速？**

A: 可以将模型预烘焙到 Docker 镜像中，避免每次启动下载。见下方 [模型预烘焙方案](#-模型预烘焙方案可选)。

**Q: 计算池一直显示 IDLE 但无法删除**

A: 需要先停止或删除关联的服务：
```sql
ALTER SERVICE QWEN_MODEL_SERVICE SUSPEND;
-- 或
DROP SERVICE QWEN_MODEL_SERVICE;
-- 然后
DROP COMPUTE POOL GPU_NV_S_POOL;
```

### Streamlit 应用

**Q: Streamlit 应用报错 "无法获取 Snowflake session"**

A: 此应用必须在 Streamlit in Snowflake 中运行，不能在本地运行。在 Snowflake UI 中创建 Streamlit 应用并粘贴代码。

**Q: 点击"发送"后无响应或一直 loading**

A: 
1. 检查对应的 SPCS 服务是否 READY
2. 在 SQL Worksheet 中先测试 UDF 是否正常工作
3. 确认当前 Session 有可用的 Warehouse

---

## 🚀 模型预烘焙方案（可选）

默认部署方案中，模型在容器首次启动时从 hf-mirror.com 下载（约 3GB，需 3-5 分钟）。如果希望**消除冷启动下载时间**，可以将模型直接打包进镜像。

### 修改方式

创建一个新的 Dockerfile（如 `Dockerfile.prebaked`）：

```dockerfile
# 第一阶段：下载模型
FROM docker.m.daocloud.io/python:3.10-slim AS downloader

RUN pip install -i https://pypi.tuna.tsinghua.edu.cn/simple huggingface_hub

ENV HF_ENDPOINT=https://hf-mirror.com
RUN huggingface-cli download --resume-download Qwen/Qwen2.5-1.5B-Instruct --local-dir /models/

# 第二阶段：运行镜像
FROM docker.m.daocloud.io/vllm/vllm-openai:v0.7.0

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    MODEL_NAME=Qwen/Qwen2.5-1.5B-Instruct

RUN pip install -i https://pypi.tuna.tsinghua.edu.cn/simple --upgrade pip && \
    pip install -i https://pypi.tuna.tsinghua.edu.cn/simple httpx

# 将预下载的模型复制进来
COPY --from=downloader /models/ /models/

COPY entrypoint_prebaked.sh /app/entrypoint.sh
COPY proxy.py /app/proxy.py
RUN chmod +x /app/entrypoint.sh

EXPOSE 8000 8001

ENTRYPOINT ["/app/entrypoint.sh"]
```

对应的 `entrypoint_prebaked.sh`（无需下载步骤）：

```bash
#!/bin/bash
set -e

MODEL=${MODEL_NAME:-"Qwen/Qwen2.5-1.5B-Instruct"}

echo "======================================"
echo "Starting SPCS Qwen Model Service (Pre-baked)"
echo "Model: $MODEL"
echo "======================================"

# 直接启动 vLLM（模型已在镜像中）
echo "Starting vLLM server on port 8000..."
python3 -m vllm.entrypoints.openai.api_server \
  --model /models \
  --served-model-name $MODEL \
  --trust-remote-code \
  --enforce-eager \
  --host 0.0.0.0 \
  --port 8000 \
  --gpu-memory-utilization 0.9 \
  --max-model-len 4096 &

VLLM_PID=$!

# 等待 vLLM 启动
echo "Waiting for vLLM to be ready..."
for i in {1..60}; do
  if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "vLLM is ready!"
    break
  fi
  echo "Waiting... ($i/60)"
  sleep 5
done

# 启动 Snowflake 代理
echo "Starting Snowflake proxy on port 8001..."
export VLLM_URL=http://localhost:8000
export PROXY_PORT=8001
python3 /app/proxy.py
```

### 构建预烘焙镜像

```bash
# 注意：镜像会更大 (~18GB)，但冷启动时间从 3-5 分钟降至 60-90 秒
docker build --platform linux/amd64 -f Dockerfile.prebaked -t qwen-service:prebaked .
docker tag qwen-service:prebaked ${REGISTRY_URL}/qwen-service:prebaked
docker push ${REGISTRY_URL}/qwen-service:prebaked
```

> 💡 **权衡：** 预烘焙方案镜像更大（push 时间更长），但运行时不依赖外部网络，适合生产环境。如果只是测试，用默认的运行时下载方案即可。

---

## 🔍 部署验证步骤

部署完成后，按以下顺序验证每一层是否正常工作：

```sql
-- Step 1: 确认计算池状态
DESC COMPUTE POOL GPU_NV_S_POOL;
-- 预期: state = ACTIVE 或 IDLE

-- Step 2: 确认服务状态
SELECT SYSTEM$GET_SERVICE_STATUS('QWEN_MODEL_SERVICE');
-- 预期: status = READY

-- Step 3: 确认 UDF 可用
SHOW FUNCTIONS LIKE 'QWEN_COMPLETE' IN SCHEMA SPCS_CHINA.MODEL_SERVICE;
-- 预期: 返回一行

-- Step 4: 测试调用
SELECT SPCS_CHINA.MODEL_SERVICE.QWEN_COMPLETE(
  '{"model":"Qwen/Qwen2.5-1.5B-Instruct","messages":[{"role":"user","content":"你好，请回复OK"}]}'
) AS response;
-- 预期: 返回包含 "OK" 的中文响应

-- Step 5: 如果 Step 4 失败，查看日志排查
SELECT SYSTEM$GET_SERVICE_LOGS('QWEN_MODEL_SERVICE', 0, 'qwen-service', 100);
```

---

## 📄 License

MIT License
