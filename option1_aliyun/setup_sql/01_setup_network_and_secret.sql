-- ========================================
-- 阿里云 DashScope API 集成设置
-- 创建网络规则、外部访问集成、Secret
-- ========================================

USE ROLE ACCOUNTADMIN;

-- 创建数据库和 Schema（如已存在则跳过）
CREATE DATABASE IF NOT EXISTS SPCS_CHINA;
CREATE SCHEMA IF NOT EXISTS SPCS_CHINA.ALIYUN_LLM;
USE DATABASE SPCS_CHINA;
USE SCHEMA ALIYUN_LLM;

-- 1. 创建网络规则：允许访问阿里云 DashScope API
CREATE OR REPLACE NETWORK RULE dashscope_network_rule
    MODE = EGRESS
    TYPE = HOST_PORT
    VALUE_LIST = ('dashscope.aliyuncs.com:443')
    COMMENT = 'Allow outbound access to Aliyun DashScope API';

-- 2. 创建外部访问集成
-- ⚠️ 必须包含 ALLOWED_AUTHENTICATION_SECRETS，否则 UDF 无法读取 Secret
CREATE OR REPLACE EXTERNAL ACCESS INTEGRATION dashscope_access_integration
    ALLOWED_NETWORK_RULES = (SPCS_CHINA.ALIYUN_LLM.dashscope_network_rule)
    ALLOWED_AUTHENTICATION_SECRETS = (SPCS_CHINA.ALIYUN_LLM.dashscope_api_secret)
    ENABLED = TRUE
    COMMENT = 'External access integration for DashScope Qwen API';

-- 3. 创建 Secret 存储 DashScope API Key
-- ⚠️ 将 <your_dashscope_api_key> 替换为你的实际 API Key
-- 申请地址：https://bailian.console.aliyun.com/
CREATE OR REPLACE SECRET SPCS_CHINA.ALIYUN_LLM.dashscope_api_secret
    TYPE = GENERIC_STRING
    SECRET_STRING = '<your_dashscope_api_key>';

-- 验证
SHOW NETWORK RULES IN SCHEMA SPCS_CHINA.ALIYUN_LLM;
SHOW SECRETS IN SCHEMA SPCS_CHINA.ALIYUN_LLM;
