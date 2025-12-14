"""
Streamlit Frontend for AI Voice Agent
Interactive web interface for the voice agent
"""

import streamlit as st
import requests
import json
import time
from datetime import datetime
from typing import Dict, Any

# Import audio services for direct interaction
from audio_service import VoiceAgentAudio
from llm_service import LLMService
from function_router import FunctionRouter
from loguru import logger

# Configure page
st.set_page_config(
    page_title="AI Voice Agent",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'messages' not in st.session_state:
    st.session_state.messages = []
if 'query_count' not in st.session_state:
    st.session_state.query_count = 0
if 'use_api' not in st.session_state:
    st.session_state.use_api = False


def init_services():
    """Initialize local services if not using API"""
    if 'llm_service' not in st.session_state:
        st.session_state.llm_service = LLMService()
    if 'function_router' not in st.session_state:
        st.session_state.function_router = FunctionRouter()
    if 'voice_agent' not in st.session_state:
        st.session_state.voice_agent = VoiceAgentAudio()


def query_api(text: str, api_url: str = "http://localhost:8000") -> Dict[str, Any]:
    """
    Query the FastAPI backend

    Args:
        text: User's query text
        api_url: Base URL of the API

    Returns:
        Response dictionary
    """
    try:
        response = requests.post(
            f"{api_url}/api/voice-query/",
            json={"text": text},
            timeout=60
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "response_text": f"Error connecting to API: {str(e)}"
        }


def query_local(text: str) -> Dict[str, Any]:
    """
    Query using local services (no API)

    Args:
        text: User's query text

    Returns:
        Response dictionary
    """
    try:
        start_time = time.time()

        # Get LLM response
        llm_output = st.session_state.llm_service.generate_response(text)

        # Route and execute
        routing_result = st.session_state.function_router.route_llm_output(llm_output)

        processing_time = time.time() - start_time

        return {
            "success": True,
            "query_text": text,
            "raw_llm_output": llm_output,
            "is_function_call": routing_result['is_function_call'],
            "function_name": routing_result['function_name'],
            "function_args": routing_result['function_args'],
            "response_text": routing_result['response'],
            "processing_time": processing_time
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "response_text": f"Error: {str(e)}"
        }


def format_response_details(response: Dict[str, Any]) -> str:
    """Format response details for display"""
    details = []

    if response.get('is_function_call'):
        details.append(f"**Function Called:** `{response.get('function_name')}`")
        details.append(f"**Arguments:** `{json.dumps(response.get('function_args'), indent=2)}`")

    details.append(f"**Processing Time:** {response.get('processing_time', 0):.2f}s")

    return "\n\n".join(details)


# Main UI
st.title("🤖 AI Voice Agent")
st.markdown("Ask me anything! I can search scientific papers and perform calculations.")

# Sidebar configuration
with st.sidebar:
    st.header("⚙️ Configuration")

    # Mode selection
    use_api = st.checkbox(
        "Use API Mode",
        value=st.session_state.use_api,
        help="Enable to use FastAPI backend, disable for direct local processing"
    )
    st.session_state.use_api = use_api

    if use_api:
        api_url = st.text_input("API URL", value="http://localhost:8000")
        # Test API connection
        if st.button("Test Connection"):
            try:
                response = requests.get(f"{api_url}/health", timeout=5)
                if response.ok:
                    st.success("✅ API is reachable")
                    data = response.json()
                    st.json(data)
                else:
                    st.error("❌ API returned an error")
            except Exception as e:
                st.error(f"❌ Cannot connect to API: {str(e)}")
    else:
        st.info("Using local services (no API)")
        init_services()

    st.divider()

    # Statistics
    st.header("📊 Statistics")
    st.metric("Total Queries", st.session_state.query_count)
    st.metric("Conversation Length", len(st.session_state.messages))

    st.divider()

    # Clear conversation
    if st.button("🗑️ Clear Conversation"):
        st.session_state.messages = []
        st.session_state.query_count = 0
        st.rerun()

    st.divider()

    # Example queries
    st.header("💡 Example Queries")
    st.markdown("""
    **Math Calculations:**
    - What is 25 multiplied by 4?
    - Calculate sqrt(144)
    - What is 1 divided by 0?

    **arXiv Search:**
    - What is quantum entanglement?
    - Search for papers on neural networks
    - Find research on climate change

    **General Chat:**
    - Hello, how are you?
    - Tell me about yourself
    """)

# Display conversation history
st.subheader("💬 Conversation")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

        # Show details for assistant messages
        if msg["role"] == "assistant" and "details" in msg:
            with st.expander("📋 Details"):
                st.markdown(msg["details"])

            # Show raw LLM output if available
            if "raw_llm_output" in msg:
                with st.expander("🔍 Raw LLM Output"):
                    st.code(msg["raw_llm_output"], language='json')

# Chat input
user_input = st.chat_input("Type your message here...")

if user_input:
    # Add user message to history
    st.session_state.messages.append({
        "role": "user",
        "content": user_input,
        "timestamp": datetime.now().isoformat()
    })

    # Display user message
    with st.chat_message("user"):
        st.markdown(user_input)

    # Process query
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            # Query based on mode
            if st.session_state.use_api:
                response = query_api(user_input, api_url)
            else:
                response = query_local(user_input)

            # Display response
            response_text = response.get('response_text', 'No response')
            st.markdown(response_text)

            # Show details
            if response.get('success'):
                details = format_response_details(response)

                # Show details expander
                with st.expander("📋 Details"):
                    st.markdown(details)

                # Show raw LLM output expander (separate, not nested)
                with st.expander("🔍 Raw LLM Output"):
                    st.code(response.get('raw_llm_output', ''), language='json')

    # Add assistant message to history
    st.session_state.messages.append({
        "role": "assistant",
        "content": response_text,
        "details": format_response_details(response) if response.get('success') else None,
        "raw_llm_output": response.get('raw_llm_output', ''),
        "timestamp": datetime.now().isoformat()
    })

    # Increment query count
    st.session_state.query_count += 1

    # Rerun to update UI
    st.rerun()

# Footer
st.divider()
st.markdown("""
<div style='text-align: center; color: gray;'>
    <p>AI Voice Agent | Built with Streamlit, FastAPI, Llama3.2, LangChain, and Whisper</p>
</div>
""", unsafe_allow_html=True)
