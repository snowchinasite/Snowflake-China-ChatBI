# Snowflake China ChatBI

> 在 Snowflake 中国区实现 ChatBI（对话式商业智能）能力。提供两种 LLM 接入方案，通过统一的 UDF 接口和 Streamlit 应用，让用户在 Snowflake 中以自然语言与数据交互。

---

## 🔀 方案选择

| | 方案一：阿里云 Qwen API（轻量版） | 方案二：SPCS 本地部署（完整版） |
|--|----------------------------------|-------------------------------|
| **目录** | [`option1_aliyun/`](./option1_aliyun/) | [`option2_spcsllm/`](./option2_spcsllm/) |
| **适用场景** | 快速 POC 验证、非敏感数据 | 生产环境、数据合规要求高 |
| **部署时间** | ~10 分钟 | ~30-60 分钟 |
| **前置条件** | 阿里云 DashScope API Key | Docker + GPU 配额 |
| **数据安全** | 问题会发送到阿里云 | 数据完全不出 Snowflake |
| **模型能力** | qwen-max（强） | Qwen2.5-1.5B（较弱） |
| **需要 Docker** | ❌ | ✅ |
| **需要 GPU** | ❌ | ✅ |
| **运行成本** | 按 token 付费 | GPU 按时计费 |

👉 **快速验证选方案一**：[option1_aliyun/README.md](./option1_aliyun/README.md)

👉 **生产部署选方案二**：[option2_spcsllm/README.md](./option2_spcsllm/README.md)

---

## 📁 项目结构

```
Snowflake-China-ChatBI/
├── README.md                    # 项目总览（本文件）
├── streamlit_app.py             # 统一 Streamlit 应用（两种方案共用）
│
├── option1_aliyun/              # 方案一：阿里云 DashScope API
│   ├── README.md                # 方案一完整部署文档
│   └── setup_sql/
│       ├── 01_setup_network_and_secret.sql
│       └── 02_create_udf.sql
│
└── option2_spcsllm/             # 方案二：SPCS 本地部署
    ├── README.md                # 方案二完整部署文档
    ├── deploy.sh                # 一键部署脚本
    ├── check_status.sh          # 服务状态检查
    ├── model_service/           # 模型服务核心代码
    │   ├── Dockerfile
    │   ├── entrypoint.sh
    │   ├── proxy.py
    │   └── ...
    └── setup_sql/
        ├── 01_create_compute_pool.sql
        ├── 02_create_external_access.sql
        ├── 03_create_image_repo.sql
        ├── 04_create_service.sql
        └── 05_create_udf.sql
```

---

## 🏗️ 整体架构

两种方案共用同一个 UDF 调用接口，用户层代码（Streamlit / SQL）无需修改即可切换后端：

```
┌─────────────────────────────────────────────────────────────────────┐
│                      用户层 (User Applications)                       │
│   Streamlit in Snowflake  /  SQL Worksheet  /  BI Tools              │
└────────────────────────────────┬────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   QWEN_COMPLETE() UDF                                 │
│                   统一接口，JSON 输入/输出                              │
└────────────┬───────────────────────────────────────┬────────────────┘
             │                                       │
    ┌────────▼────────┐                    ┌────────▼────────────┐
    │  方案一           │                    │  方案二              │
    │  Python UDF      │                    │  Service Function   │
    │  + External      │                    │  → SPCS Container   │
    │    Access        │                    │  → vLLM + GPU       │
    │                  │                    │                     │
    │  ┌────────────┐  │                    │  ┌───────────────┐  │
    │  │ DashScope  │  │                    │  │ Qwen2.5-1.5B  │  │
    │  │ API (阿里云)│  │                    │  │ 本地推理       │  │
    │  └────────────┘  │                    │  └───────────────┘  │
    └──────────────────┘                    └─────────────────────┘
```

---

## 📊 Streamlit 统一应用

`streamlit_app.py` 是两种方案共用的前端，在侧边栏选择后端即可切换：

- ☁️ **阿里云 API** — 调用 DashScope，无需 GPU
- 🖥️ **SPCS 本地模型** — Qwen / DeepSeek，数据不出平台

功能包含：
- 💬 交互式对话界面
- 📝 批量文本处理
- 🔧 SQL 调用示例
- ⚙️ 可配置参数（Temperature、Max Tokens、系统提示词）
- 🎛️ SPCS 服务管理（启动/暂停/状态查看）

**部署方式：**

1. 在 Snowflake UI 中创建 Streamlit 应用
2. 将 `streamlit_app.py` 内容粘贴到编辑器
3. 在应用设置中添加对应的 External Access Integration
4. 运行应用

> ⚠️ **中国区 SiS 兼容性：** 中国区 Streamlit in Snowflake 版本为 **1.22.0**，不支持 `st.chat_input` / `st.chat_message` / `st.rerun()`。本项目已做兼容适配，使用 `st.text_area` + `st.experimental_rerun()` 替代。

---

## 📌 背景

### 中国区 Snowflake Cortex 能力现状

| 能力 | 中国区可用 | 本项目方案 |
|------|:---:|------|
| Cortex Search（embedding + 检索） | ✅ | 可直接使用 |
| Cortex LLM（CORTEX.COMPLETE） | ❌ | 方案一：阿里云 API / 方案二：SPCS 本地模型 |

本项目解决中国区无法使用 Cortex LLM 的问题，提供两条路径让客户获得 LLM 能力。

### 后续演进

当 Snowflake Cortex LLM 在中国区正式上线后：
1. 逐步迁移到官方 Cortex LLM 服务
2. 保留 SPCS 方案用于定制模型场景
3. 保留阿里云方案用于更强模型需求（qwen-max）

---

## 📄 License

MIT License

---

*本项目由 Snowflake 中国团队整理，如有问题请联系技术支持。*
