"""
Snowflake China ChatBI - Streamlit 应用
兼容 Streamlit 1.22.0 (Snowflake SiS 中国区)
"""

import streamlit as st
import json
from snowflake.snowpark.context import get_active_session


def _rerun():
    if hasattr(st, 'rerun'):
        st.rerun()
    else:
        st.experimental_rerun()


BACKENDS = {
    "阿里云 API": {
        "description": "调用阿里云 DashScope API，无需 GPU，即开即用",
        "udf_path": "SPCS_CHINA.ALIYUN_LLM.QWEN_COMPLETE",
        "models": {
            "qwen-max": "通义千问 Max（最强，复杂任务）",
            "qwen-plus": "通义千问 Plus（均衡，推荐日常）",
            "qwen-turbo": "通义千问 Turbo（最快，简单任务）",
        },
        "default_model": "qwen-max",
        "icon": "☁️",
    },
    "SPCS 本地模型": {
        "description": "SPCS 部署的开源模型，数据不出 Snowflake",
        "udf_path": "SPCS_CHINA.MODEL_SERVICE.QWEN_COMPLETE",
        "models": {
            "Qwen/Qwen2.5-1.5B-Instruct": "Qwen 2.5 (1.5B) 中英文通用",
        },
        "default_model": "Qwen/Qwen2.5-1.5B-Instruct",
        "icon": "🖥️",
        "service_name": "SPCS_CHINA.MODEL_SERVICE.QWEN_MODEL_SERVICE",
    },
    "SPCS DeepSeek": {
        "description": "SPCS 部署的 DeepSeek 模型，支持推理链",
        "udf_path": "SPCS_CHINA.MODEL_SERVICE.DEEPSEEK_COMPLETE",
        "models": {
            "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B": "DeepSeek-R1 蒸馏版 (1.5B)",
        },
        "default_model": "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B",
        "icon": "🧠",
        "service_name": "SPCS_CHINA.MODEL_SERVICE.DEEPSEEK_MODEL_SERVICE",
    },
}


def call_llm(session, backend_key, prompt, model,
             system_prompt=None, temperature=0.7, max_tokens=2048):
    backend = BACKENDS[backend_key]
    udf_path = backend["udf_path"]

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    payload_str = json.dumps(payload, ensure_ascii=False).replace("\\", "\\\\").replace("'", "''").replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    query = f"SELECT {udf_path}('{payload_str}')"

    try:
        result = session.sql(query).collect()
        if result and len(result) > 0:
            response = result[0][0]
            if response and "</think>" in response:
                parts = response.split("</think>")
                if len(parts) > 1:
                    return parts[-1].strip()
            return response
        return "没有收到响应"
    except Exception as e:
        return f"错误: {str(e)}"


def get_service_status(session, service_name):
    try:
        result = session.sql(
            f"SELECT SYSTEM$GET_SERVICE_STATUS('{service_name}')"
        ).collect()
        if result and result[0][0]:
            status_list = json.loads(result[0][0])
            if isinstance(status_list, list) and len(status_list) > 0:
                return status_list[0].get("status", "UNKNOWN")
        return "UNKNOWN"
    except Exception:
        return "UNAVAILABLE"


def main():
    st.set_page_config(page_title="Snowflake China ChatBI", page_icon="🤖", layout="wide")
    st.title("🤖 Snowflake China ChatBI")
    st.caption("Snowflake 中国区 AI 能力 · 支持阿里云 API / SPCS 本地模型")

    try:
        session = get_active_session()
    except Exception as e:
        st.error(f"无法获取 Snowflake session: {e}")
        return

    # 侧边栏
    with st.sidebar:
        st.header("⚙️ 配置")

        backend_key = st.selectbox(
            "选择后端",
            list(BACKENDS.keys()),
            format_func=lambda x: f"{BACKENDS[x]['icon']} {x}"
        )
        backend = BACKENDS[backend_key]
        st.caption(backend["description"])

        selected_model = st.selectbox(
            "选择模型",
            list(backend["models"].keys()),
            format_func=lambda x: backend["models"][x]
        )

        st.markdown("---")
        temperature = st.slider("Temperature", 0.0, 1.0, 0.7, 0.1)
        max_tokens = st.slider("Max Tokens", 256, 8192, 2048, 256)

        system_prompt = st.text_area(
            "系统提示词 (可选)",
            placeholder="例如: 你是一个专业的数据分析师..."
        )

        st.markdown("---")

        if "service_name" in backend:
            st.markdown("**服务状态**")
            if st.button("🔄 刷新状态"):
                st.session_state["service_status"] = get_service_status(session, backend["service_name"])

            if "service_status" not in st.session_state:
                st.session_state["service_status"] = get_service_status(session, backend["service_name"])

            status = st.session_state["service_status"]
            if status == "READY":
                st.success(f"🟢 {status}")
            elif status == "SUSPENDED":
                st.warning(f"🟡 {status}")
            else:
                st.info(f"⚪ {status}")

            c1, c2 = st.columns(2)
            with c1:
                if st.button("▶️ 启动"):
                    session.sql(f"ALTER SERVICE {backend['service_name']} RESUME").collect()
                    st.session_state["service_status"] = "STARTING"
                    _rerun()
            with c2:
                if st.button("⏸️ 暂停"):
                    session.sql(f"ALTER SERVICE {backend['service_name']} SUSPEND").collect()
                    st.session_state["service_status"] = "SUSPENDED"
                    _rerun()
        else:
            st.markdown("**后端状态**")
            st.success("☁️ 阿里云 API（始终可用）")

    # 主界面
    tab1, tab2, tab3 = st.tabs(["💬 对话", "📝 批量处理", "🔧 SQL 示例"])

    with tab1:
        if "messages" not in st.session_state:
            st.session_state["messages"] = []

        for msg in st.session_state["messages"]:
            role_label = "🧑 **用户:**" if msg["role"] == "user" else "🤖 **助手:**"
            st.markdown(f"{role_label} {msg['content']}")
            st.markdown("---")

        user_input = st.text_area("请输入您的问题:", height=100, key="user_input_area")

        c1, c2 = st.columns([1, 5])
        with c1:
            send_btn = st.button("🚀 发送")
        with c2:
            if st.button("🗑️ 清除历史"):
                st.session_state["messages"] = []
                _rerun()

        if send_btn and user_input:
            st.session_state["messages"].append({"role": "user", "content": user_input})
            with st.spinner("思考中..."):
                response = call_llm(
                    session=session,
                    backend_key=backend_key,
                    prompt=user_input,
                    model=selected_model,
                    system_prompt=system_prompt if system_prompt else None,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
            st.session_state["messages"].append({"role": "assistant", "content": response})
            _rerun()

    with tab2:
        st.subheader("批量文本处理")
        batch_input = st.text_area("输入文本 (每行一个)", height=200, placeholder="第一个问题\n第二个问题")
        batch_prompt = st.text_input("处理指令", value="请用一句话回答: ")

        if st.button("🚀 开始批量处理"):
            if batch_input:
                lines = [l.strip() for l in batch_input.split("\n") if l.strip()]
                progress = st.progress(0)
                results = []
                for i, line in enumerate(lines):
                    resp = call_llm(session, backend_key, f"{batch_prompt}{line}", selected_model)
                    results.append({"输入": line, "输出": resp})
                    progress.progress((i + 1) / len(lines))
                st.success(f"处理完成，共 {len(results)} 条")
                for r in results:
                    with st.expander(f"📄 {r['输入'][:50]}"):
                        st.write("**输出:**", r["输出"])
            else:
                st.warning("请输入要处理的文本")

    with tab3:
        st.subheader("SQL 调用示例")
        udf_path = backend["udf_path"]
        model_id = selected_model

        st.code(f"""-- 简单问答
SELECT {udf_path}(
  '{{"model":"{model_id}","messages":[{{"role":"user","content":"什么是 Snowflake?"}}]}}'
);

-- 带系统提示词
SELECT {udf_path}(
  '{{"model":"{model_id}","messages":[
    {{"role":"system","content":"你是一个数据分析专家"}},
    {{"role":"user","content":"如何优化 SQL 查询?"}}
  ]}}'
);""", language="sql")

        st.markdown("### 自定义 SQL")
        custom_sql = st.text_area(
            "输入 SQL",
            value=f"SELECT {udf_path}('{{\"model\":\"{model_id}\",\"messages\":[{{\"role\":\"user\",\"content\":\"你好\"}}]}}') AS response",
            height=80,
            key="custom_sql"
        )
        if st.button("▶️ 执行"):
            with st.spinner("执行中..."):
                try:
                    result = session.sql(custom_sql).collect()
                    st.success("执行成功!")
                    st.write(result)
                except Exception as e:
                    st.error(f"执行失败: {e}")


if __name__ == "__main__":
    main()
