# 阿里云 Qwen API 方案（轻量版）

**无需 Docker · 无需 GPU · 无需 SPCS · 10 分钟部署**

> 通过 Snowflake External Access 直接调用阿里云 DashScope API，在 Snowflake 中获得 LLM 能力。适合快速验证 POC、没有 GPU 配额、或希望最快速度跑通 ChatBI 流程的场景。

---

## 架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                   Snowflake China Region                         │
│                                                                 │
│  ┌──────────────┐     ┌───────────────────────────────────┐    │
│  │  Streamlit   │────▶│  QWEN_COMPLETE() UDF              │    │
│  │  in Snowflake│     │  (Python UDF + External Access)   │    │
│  └──────────────┘     └──────────────┬────────────────────┘    │
│                                      │                          │
│  ┌──────────────┐                    │  HTTPS                   │
│  │ SQL / BI Tool│────────────────────┘                          │
│  └──────────────┘                                               │
└──────────────────────────────────────┼──────────────────────────┘
                                       │
                                       ▼
                         ┌──────────────────────────┐
                         │   阿里云 DashScope API    │
                         │                          │
                         │  • qwen-max   (最强)     │
                         │  • qwen-plus  (均衡)     │
                         │  • qwen-turbo (最快)     │
                         └──────────────────────────┘
```

**与 SPCS 本地部署方案的区别：**

| 对比项 | 本方案（阿里云 API） | SPCS 本地部署 |
|--------|---------------------|--------------|
| 部署复杂度 | ⭐ 极简（仅执行 SQL） | ⭐⭐⭐ 需要 Docker + GPU |
| 部署时间 | ~10 分钟 | ~30-60 分钟 |
| 前置条件 | DashScope API Key | GPU 配额 + Docker |
| 数据安全 | 提示词/问题会发送到阿里云 | 数据完全不出 Snowflake |
| 模型能力 | qwen-max (强) | Qwen2.5-1.5B (较弱) |
| 运行成本 | 按 token 付费 | GPU 按时计费 |
| 适用场景 | POC 验证、非敏感数据 | 生产环境、数据合规要求高 |

---

## 前置条件

| 要求 | 说明 |
|------|------|
| Snowflake 账户 | 中国区 (*.snowflakecomputing.cn) |
| 角色权限 | ACCOUNTADMIN |
| 阿里云 DashScope API Key | 见下方申请步骤 |
| SiS 版本 | Streamlit 1.22.0+（中国区默认） |

> ⚠️ **不需要** Docker、GPU 配额、SPCS。

---

## 申请阿里云 DashScope API Key

1. 访问阿里云百炼控制台：**https://bailian.console.aliyun.com/**
2. 用阿里云账号登录（没有账号需先注册）
3. 进入控制台后，点击左上角 **「API-KEY」**
4. 点击 **「创建 API Key」**，复制生成的 Key
5. 新用户有免费额度，可直接测试

> 💡 DashScope 提供多个模型，推荐：
> - **qwen-max**：能力最强，适合复杂分析任务
> - **qwen-plus**：性价比最高，日常使用推荐
> - **qwen-turbo**：速度最快、成本最低，简单任务
>
> 定价详情：https://help.aliyun.com/zh/model-studio/billing-overview

---

## 部署步骤

整个部署只需执行两个 SQL 文件，约 10 分钟完成。

### Step 1: 创建网络规则和 Secret

打开 `setup_sql/01_setup_network_and_secret.sql`，将 `<your_dashscope_api_key>` 替换为你的实际 API Key，然后在 Snowflake 中执行。

```sql
-- 核心操作：
-- 1. 创建网络规则（允许访问 dashscope.aliyuncs.com）
-- 2. 创建 External Access Integration
-- 3. 创建 Secret 存储 API Key
```

### Step 2: 创建 UDF

执行 `setup_sql/02_create_udf.sql`，创建 `QWEN_COMPLETE` 函数。

### Step 3: 测试

```sql
-- 测试调用
SELECT SPCS_CHINA.ALIYUN_LLM.QWEN_COMPLETE(
    '{"model":"qwen-max","messages":[{"role":"user","content":"你好，请用一句话介绍 Snowflake"}]}'
) AS response;
```

如果返回了正常的中文回答，说明部署成功。

### Step 4: 部署 Streamlit 应用（可选）

1. 在 Snowflake UI 中创建 Streamlit 应用
2. 将根目录的 `streamlit_app.py` 内容粘贴到编辑器
3. 在应用设置中添加 External Access Integration：对应你创建的 integration 名称（如 `CHATBI_DASHSCOPE_INTEGRATION`）
4. 运行应用，在侧边栏选择 "☁️ 阿里云 API" 后端

> ⚠️ **注意事项：**
> - 中国区 SiS 环境 Streamlit 版本为 1.22.0，不支持 `st.chat_input`/`st.chat_message`/`st.rerun()`
> - 本项目的 `streamlit_app.py` 已适配该版本，使用 `st.text_area` + `st.experimental_rerun()` 替代
> - 如果你自行修改 Streamlit 代码，请避免使用 1.26+ 才有的 API

---

## 项目结构

```
option1_aliyun/
├── README.md                              # 本文档
└── setup_sql/
    ├── 01_setup_network_and_secret.sql    # 网络规则 + Secret
    └── 02_create_udf.sql                  # Python UDF

# Streamlit 应用在根目录共用：../streamlit_app.py
```

---

## 使用示例

### SQL 直接调用

```sql
-- 简单问答
SELECT SPCS_CHINA.ALIYUN_LLM.QWEN_COMPLETE(
    '{"model":"qwen-max","messages":[{"role":"user","content":"什么是数据湖？"}]}'
);

-- 数据分析场景
SELECT SPCS_CHINA.ALIYUN_LLM.QWEN_COMPLETE(
    '{"model":"qwen-plus","messages":[
        {"role":"system","content":"你是 SQL 专家，请生成 Snowflake SQL"},
        {"role":"user","content":"查询过去7天每天的销售额"}
    ]}'
);

-- 批量处理
SELECT
    customer_name,
    SPCS_CHINA.ALIYUN_LLM.QWEN_COMPLETE(
        '{"model":"qwen-turbo","messages":[
            {"role":"system","content":"用一句话总结客户反馈的情感倾向"},
            {"role":"user","content":"' || feedback_text || '"}
        ]}'
    ) AS sentiment
FROM customer_feedback
LIMIT 20;
```

---

## 成本参考

| 模型 | 输入价格 | 输出价格 | 说明 |
|------|---------|---------|------|
| qwen-max | ¥0.02/千tokens | ¥0.06/千tokens | 最强，复杂任务 |
| qwen-plus | ¥0.004/千tokens | ¥0.012/千tokens | 推荐日常使用 |
| qwen-turbo | ¥0.002/千tokens | ¥0.006/千tokens | 最便宜 |

> 新用户通常有免费额度。具体以阿里云官网为准：https://help.aliyun.com/zh/model-studio/billing-overview

---

## FAQ

**Q: 调用 UDF 报错 "External access integration not found"**

A: 确认以 ACCOUNTADMIN 执行了 `01_setup_network_and_secret.sql` 中的所有语句。

**Q: 返回 "Error: DashScope API returned 401"**

A: API Key 无效。检查：
1. Secret 中的 Key 是否正确粘贴（无多余空格）
2. Key 是否已被删除或过期
3. 重新创建 Secret：
```sql
CREATE OR REPLACE SECRET SPCS_CHINA.ALIYUN_LLM.dashscope_api_secret
    TYPE = GENERIC_STRING
    SECRET_STRING = '<new_api_key>';
```

**Q: 返回 "Error: Invalid JSON input - Invalid control character"**

A: 用户输入中包含换行符等控制字符。本项目的 `streamlit_app.py` 已处理该问题（对 `\n`/`\r`/`\t` 做了转义）。如果你自己写 SQL 拼接调用，确保对输入做转义：
```python
payload_str = json.dumps(payload, ensure_ascii=False).replace("\\", "\\\\").replace("'", "''").replace("\n", "\\n").replace("\r", "\\r")
```

**Q: 返回 "Error: DashScope API returned 429"**

A: 请求频率超限。DashScope 有并发限制，批量处理时建议：
- 使用 `qwen-turbo`（并发限制更高）
- 减小批量大小（LIMIT 控制）
- 等待几秒后重试

**Q: 响应速度慢（>10秒）**

A: 
- 切换到 `qwen-turbo` 模型（最快）
- 减少 `max_tokens` 参数
- 缩短输入 prompt 长度

**Q: Streamlit 应用中调用报错**

A: 确保在 Streamlit 应用设置中添加了 External Access Integration。在 Snowflake UI 创建/编辑 Streamlit 应用时，找到 "External Access Integrations" 配置项，添加对应的 integration。

**Q: Streamlit 报错 `module 'streamlit' has no attribute 'chat_input'` 或 `has no attribute 'rerun'`**

A: 中国区 SiS 环境 Streamlit 版本为 1.22.0，不支持这些 API。请使用本项目根目录的 `streamlit_app.py`，已做兼容适配。

**Q: `ALLOWED_AUTHENTICATION_SECRETS` 相关报错 / Secret 无法在 UDF 中使用**

A: 创建 External Access Integration 时需要显式指定允许的 Secret：
```sql
CREATE OR REPLACE EXTERNAL ACCESS INTEGRATION CHATBI_DASHSCOPE_INTEGRATION
    ALLOWED_NETWORK_RULES = (SPCS_CHINA.ALIYUN_LLM.DASHSCOPE_NETWORK_RULE)
    ALLOWED_AUTHENTICATION_SECRETS = (SPCS_CHINA.ALIYUN_LLM.DASHSCOPE_API_SECRET)
    ENABLED = TRUE;
```
如果 Secret 和 UDF 不在同一 schema，或 integration 没有声明 `ALLOWED_AUTHENTICATION_SECRETS`，UDF 会报权限错误。

---

## 后续演进

当验证完成后，可根据需求选择：

1. **数据合规要求高** → 切换到 [SPCS 本地部署方案](../README.md)，数据不出 Snowflake
2. **需要更强模型** → 本方案直接切换 model 参数为 `qwen-max` 即可
3. **等待 Cortex LLM 中国区上线** → 届时可无缝迁移到官方服务
