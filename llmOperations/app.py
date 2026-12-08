import json
import os
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

from tools import AVAILABLE_TOOLS, TOOLS_SCHEMA
from config.memory import get_user_memories, memory, save_interaction

load_dotenv()

st.set_page_config(page_title="AI Agent with Mem0", page_icon="🧠", layout="centered")
st.title("🧠 AI Assistant with Tools & Mem0")

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
MODEL = "openai/gpt-oss-120b"

@st.cache_resource
def load_memory():
    return memory

mem = load_memory()

# Inside your sidebar:
with st.sidebar:
    st.header("🧠 Mem0 Long-Term Memory")
    user_id = st.text_input("User ID", value="pranav")
    if st.button("Refresh Memories"):
        st.rerun()

    # Pass filters={"user_id": user_id} instead of user_id=user_id
    stored = mem.get_all(filters={"user_id": user_id}).get("results", [])
    if stored:
        for item in stored:
            st.info(item["memory"])
    else:
        st.caption("No memories stored yet. Tell me your favorite genre or order ID!")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    if isinstance(msg, dict) and msg.get("role") in ("user", "assistant") and msg.get("content"):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

if prompt := st.chat_input("Ask me anything (e.g., 'I love sci-fi movies' or 'Check ORD101')..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # 1. Retrieve relevant memories from Mem0
    recalled_memories = get_user_memories(query=prompt, user_id=user_id)
    system_prompt = (
        "You are a helpful AI assistant with access to get_movie_info, tavily_search, and get_order_status. "
        "Personalize your answers using the user's stored memories below if relevant.\n\n"
        f"User Memories:\n{recalled_memories or 'None'}"
    )

    api_messages = [{"role": "system", "content": system_prompt}] + st.session_state.messages

    with st.chat_message("assistant"):
        tool_status = st.status("Thinking & checking memory/tools...", expanded=True)
        if recalled_memories:
            tool_status.write(f"🧠 **Recalled Memories:**\n{recalled_memories}")

        # 2. Agentic tool-calling loop
        for _ in range(5):
            response = client.chat.completions.create(
                model=MODEL,
                messages=api_messages,
                tools=TOOLS_SCHEMA,
                tool_choice="auto",
            )

            response_message = response.choices[0].message
            api_messages.append(response_message)

            if not response_message.tool_calls:
                final_answer = response_message.content
                st.session_state.messages.append({"role": "assistant", "content": final_answer})
                tool_status.update(label="Done!", state="complete", expanded=False)
                st.markdown(final_answer)

                # 3. Save new facts from this turn into Mem0
                save_interaction(user_msg=prompt, assistant_msg=final_answer, user_id=user_id)
                break

            for tool_call in response_message.tool_calls:
                func_name = tool_call.function.name
                args = json.loads(tool_call.function.arguments)
                tool_status.write(f"🔧 Calling **`{func_name}`** with `{args}`")

                func = AVAILABLE_TOOLS.get(func_name)
                result = func(**args) if func else {"error": f"Unknown tool: {func_name}"}

                api_messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": func_name,
                    "content": json.dumps(result),
                })
