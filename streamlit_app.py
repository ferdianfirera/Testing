import streamlit as st
import pandas as pd
from dotenv import load_dotenv
import uuid
from datetime import datetime

# Import local modules
from rag_pipeline import answer_question
from sql_agent import sql_agent_query
from router import route_query
from chat_memory import ChatMemory

# Load environment variables
load_dotenv()

# ----------------------------
# Streamlit UI Configuration
# ----------------------------
st.set_page_config(
    page_title="Olist AI Assistant",
    layout="wide",
    page_icon="🤖"
)

st.title("🤖 Olist AI Assistant")

# ----------------------------
# Session State Initialization
# ----------------------------
# Initialize chat memory
chat_memory = ChatMemory()

# Initialize or load session
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.session_created = datetime.now()

if "messages" not in st.session_state:
    # Try to load from database
    loaded_messages = chat_memory.load_session(st.session_state.session_id)
    st.session_state.messages = loaded_messages if loaded_messages else []

if "token_usage" not in st.session_state:
    st.session_state.token_usage = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0
    }

if "last_agent" not in st.session_state:
    st.session_state.last_agent = "None"

# ----------------------------
# Sidebar Controls
# ----------------------------
with st.sidebar:
    st.header("⚙️ Dashboard")
    
    # Session Info
    st.subheader("💾 Session Info")
    st.caption(f"Session ID: {st.session_state.session_id[:8]}...")
    st.caption(f"Messages: {len(st.session_state.messages)}")
    
    st.metric(label="Last Used Agent", value=st.session_state.last_agent)
    
    st.subheader("📊 Total Token Usage")
    col1, col2 = st.columns(2)
    col1.metric("Prompt", st.session_state.token_usage["prompt_tokens"])
    col2.metric("Completion", st.session_state.token_usage["completion_tokens"])
    st.metric("Total", st.session_state.token_usage["total_tokens"])

    st.markdown("---")
    
    # Session Management Buttons
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("🆕 New Chat", use_container_width=True):
            # Create new session
            st.session_state.session_id = str(uuid.uuid4())
            st.session_state.messages = []
            st.session_state.last_agent = "None"
            st.session_state.token_usage = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            }
            st.rerun()
    
    with col_b:
        if st.button("🗑️ Clear", use_container_width=True):
            # Clear current session from memory
            chat_memory.delete_session(st.session_state.session_id)
            st.session_state.messages = []
            st.session_state.last_agent = "None"
            st.rerun()
    
    # Show recent sessions
    st.markdown("---")
    st.subheader("📜 Recent Sessions")
    recent_sessions = chat_memory.get_recent_sessions(limit=5)
    
    if recent_sessions:
        for session in recent_sessions:
            is_current = session["session_id"] == st.session_state.session_id
            prefix = "▶️ " if is_current else "📝 "
            
            with st.expander(f"{prefix}{session['preview'] if session['preview'] else 'Empty session'}", expanded=False):
                st.caption(f"Messages: {session['message_count']}")
                st.caption(f"Last updated: {session['last_updated']}")
                
                if not is_current:
                    if st.button(f"Load", key=f"load_{session['session_id']}"):
                        st.session_state.session_id = session["session_id"]
                        st.session_state.messages = chat_memory.load_session(session["session_id"])
                        st.rerun()
    else:
        st.caption("No previous sessions")

# ----------------------------
# Chat Display
# ----------------------------
def display_chart(dataframe, viz_config):
    if not viz_config or not isinstance(dataframe, pd.DataFrame) or dataframe.empty:
        return
    
    chart_type = viz_config.get("type")
    x_col = viz_config.get("x")
    y_col = viz_config.get("y")
    
    if chart_type == "bar":
        if x_col in dataframe.columns and y_col in dataframe.columns:
            st.bar_chart(dataframe, x=x_col, y=y_col)
        else:
            st.warning(f"Chart data error: Columns {x_col} or {y_col} not found in data.")
    elif chart_type == "line":
        if x_col in dataframe.columns and y_col in dataframe.columns:
            st.line_chart(dataframe, x=x_col, y=y_col)
        else:
            st.warning(f"Chart data error: Columns {x_col} or {y_col} not found in data.")
    elif chart_type == "area":
        if x_col in dataframe.columns and y_col in dataframe.columns:
            st.area_chart(dataframe, x=x_col, y=y_col)
        else:
            st.warning(f"Chart data error: Columns {x_col} or {y_col} not found in data.")
    elif chart_type == "scatter":
        if x_col in dataframe.columns and y_col in dataframe.columns:
            st.scatter_chart(dataframe, x=x_col, y=y_col)
        else:
            st.warning(f"Chart data error: Columns {x_col} or {y_col} not found in data.")
    
    if viz_config.get("description"):
        st.caption(viz_config.get("description"))


for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        
        # SQL Agent Extra Details
        if message.get("agent") == "SQL":
            if "sql" in message:
                 with st.expander("Show SQL Query"):
                     st.code(message["sql"], language="sql")
            
            if "plan" in message:
                with st.expander("Show Query Plan"):
                    st.code(message["plan"], language="text")
            
            if "dataframe" in message:
                with st.expander("Show Data"):
                    st.dataframe(message["dataframe"])
            
            if "viz_config" in message and "dataframe" in message:
                display_chart(message["dataframe"], message["viz_config"])


# ----------------------------
# Chat Logic
# ----------------------------
if prompt := st.chat_input("Ask a question about Olist data (SQL) or general info (RAG)..."):
    # 1. Add user message to history
    user_msg = {"role": "user", "content": prompt}
    st.session_state.messages.append(user_msg)
    
    # Save user message to database
    chat_memory.save_message(st.session_state.session_id, user_msg)
    
    with st.chat_message("user"):
        st.markdown(prompt)

    # 2. Route the query
    with st.spinner("Routing query..."):
        # Exclude the current user message from history
        agent_type = route_query(prompt, st.session_state.messages[:-1])
        st.session_state.last_agent = agent_type

    # 3. Process with selected agent
    response_content = ""
    sql_query = None
    query_plan = None
    df_result = None
    viz_config = None
    
    with st.spinner(f"Processing with {agent_type} Agent..."):
        try:
            if agent_type == "SQL":
                # Exclude the current user message from history
                result = sql_agent_query(prompt, st.session_state.messages[:-1])
                response_content = result.get("answer", "No answer generated.")
                sql_query = result.get("sql")
                query_plan = result.get("plan")
                viz_config = result.get("visualization")
                
                # Check for data rows to display
                if result.get("result") and not result["result"].get("error"):
                    rows = result["result"].get("rows", [])
                    cols = result["result"].get("columns", [])
                    if rows:
                        df_result = pd.DataFrame(rows, columns=cols)

                # Update usage
                usage = result.get("token_usage", {})
                st.session_state.token_usage["prompt_tokens"] += usage.get("prompt_tokens", 0)
                st.session_state.token_usage["completion_tokens"] += usage.get("completion_tokens", 0)
                st.session_state.token_usage["total_tokens"] += usage.get("total_tokens", 0)

            else: # RAG
                history_for_rag = st.session_state.messages[:-1] 
                result = answer_question(prompt, chat_history=history_for_rag)
                response_content = result.get("answer", "No answer found.")
                
                # Update usage
                usage = result.get("token_usage", {})
                st.session_state.token_usage["prompt_tokens"] += usage.get("prompt_tokens", 0)
                st.session_state.token_usage["completion_tokens"] += usage.get("completion_tokens", 0)
                st.session_state.token_usage["total_tokens"] += usage.get("total_tokens", 0)

        except Exception as e:
            response_content = f"⚠️ An error occurred: {str(e)}"
            import traceback
            traceback.print_exc()

    # 4. Display Assistant Response
    with st.chat_message("assistant"):
        st.markdown(response_content)
        
        if agent_type == "SQL":
            if sql_query:
                with st.expander("Show SQL Query"):
                    st.code(sql_query, language="sql")
            
            if query_plan:
                with st.expander("Show Query Plan"):
                    st.code(query_plan, language="text")

            if df_result is not None:
                with st.expander("Show Data"):
                    st.dataframe(df_result)
            
            if viz_config and df_result is not None:
                display_chart(df_result, viz_config)

    # 5. Append assistant message to history
    assistant_msg = {
        "role": "assistant", 
        "content": response_content,
        "agent": agent_type
    }
    if sql_query:
        assistant_msg["sql"] = sql_query
    if query_plan:
        assistant_msg["plan"] = query_plan
    if df_result is not None:
        assistant_msg["dataframe"] = df_result
    if viz_config:
        assistant_msg["viz_config"] = viz_config
    
    st.session_state.messages.append(assistant_msg)
    
    # Save assistant message to database
    chat_memory.save_message(st.session_state.session_id, assistant_msg)
