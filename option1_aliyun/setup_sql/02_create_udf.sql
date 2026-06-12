-- ========================================
-- 创建调用阿里云 Qwen 的 UDF
-- 通过 External Access 直接在 Snowflake 中调用 DashScope API
-- 无需 SPCS、无需 Docker、无需 GPU
--
-- ⚠️ 前置条件：必须先执行 01_setup_network_and_secret.sql
--    确保 Integration 中包含 ALLOWED_AUTHENTICATION_SECRETS
-- ========================================

USE ROLE ACCOUNTADMIN;
USE DATABASE SPCS_CHINA;
USE SCHEMA ALIYUN_LLM;

-- 创建 Python UDF 调用 DashScope API
CREATE OR REPLACE FUNCTION QWEN_COMPLETE(input_json VARCHAR)
RETURNS VARCHAR
LANGUAGE PYTHON
RUNTIME_VERSION = '3.11'
PACKAGES = ('requests', 'snowflake-snowpark-python')
HANDLER = 'qwen_complete'
EXTERNAL_ACCESS_INTEGRATIONS = (dashscope_access_integration)
SECRETS = ('dashscope_key' = SPCS_CHINA.ALIYUN_LLM.dashscope_api_secret)
AS
$$
import json
import requests
import _snowflake

def qwen_complete(input_json: str) -> str:
    api_key = _snowflake.get_generic_secret_string('dashscope_key')
    
    try:
        payload = json.loads(input_json)
    except json.JSONDecodeError as e:
        return f"Error: Invalid JSON input - {str(e)}"
    
    model = payload.get("model", "qwen-max")
    messages = payload.get("messages", [])
    temperature = payload.get("temperature", 0.7)
    max_tokens = payload.get("max_tokens", 2048)
    
    if not messages:
        return "Error: messages field is required"
    
    request_body = {
        "model": model,
        "input": {
            "messages": messages
        },
        "parameters": {
            "temperature": temperature,
            "max_tokens": max_tokens,
            "result_format": "message"
        }
    }
    
    try:
        resp = requests.post(
            "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json=request_body,
            timeout=120
        )
        
        if resp.status_code != 200:
            return f"Error: DashScope API returned {resp.status_code} - {resp.text}"
        
        result = resp.json()
        
        if "output" in result and "choices" in result["output"]:
            return result["output"]["choices"][0]["message"]["content"]
        elif "output" in result and "text" in result["output"]:
            return result["output"]["text"]
        else:
            return json.dumps(result, ensure_ascii=False)
            
    except requests.exceptions.Timeout:
        return "Error: DashScope API request timeout (120s)"
    except Exception as e:
        return f"Error: {str(e)}"
$$;

-- 授权给其他角色（按需调整）
GRANT USAGE ON FUNCTION QWEN_COMPLETE(VARCHAR) TO ROLE PUBLIC;

-- ========================================
-- 测试调用
-- ========================================

-- 简单问答
SELECT SPCS_CHINA.ALIYUN_LLM.QWEN_COMPLETE(
    '{"model":"qwen-max","messages":[{"role":"user","content":"你好，请介绍一下 Snowflake"}]}'
) AS response;

-- 带系统提示词
SELECT SPCS_CHINA.ALIYUN_LLM.QWEN_COMPLETE(
    '{"model":"qwen-max","messages":[
        {"role":"system","content":"你是一个数据分析专家，请简洁回答"},
        {"role":"user","content":"什么是数据仓库？"}
    ]}'
) AS response;

-- 使用更便宜的模型
SELECT SPCS_CHINA.ALIYUN_LLM.QWEN_COMPLETE(
    '{"model":"qwen-turbo","messages":[{"role":"user","content":"1+1=?"}]}'
) AS response;
