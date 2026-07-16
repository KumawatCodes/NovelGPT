import os
import uuid
import requests
import streamlit as st
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# Page Configuration
st.set_page_config(
    page_title="InkVerse AI - Cozy RAG Librarian",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Load Custom CSS
css_path = os.path.join(os.path.dirname(__file__), "styles", "custom.css")
if os.path.exists(css_path):
    with open(css_path, "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
else:
    st.markdown(
        """
        <style>
        .stApp { background-color: #FAF6EE; color: #2E1E12; }
        </style>
        """,
        unsafe_allow_html=True
    )

# Initialize Session States
if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "conversations" not in st.session_state:
    st.session_state.conversations = []
if "health_status" not in st.session_state:
    st.session_state.health_status = {"status": "unknown", "ollama_status": "unknown", "chroma_status": "unknown"}
if "input_value" not in st.session_state:
    st.session_state.input_value = ""

# Helper function to check health
def check_health():
    try:
        resp = requests.get(f"{BACKEND_URL}/health", timeout=3)
        if resp.status_code == 200:
            st.session_state.health_status = resp.json()
        else:
            st.session_state.health_status = {
                "status": "degraded", 
                "ollama_status": f"HTTP {resp.status_code}", 
                "chroma_status": "unknown"
            }
    except Exception as e:
        st.session_state.health_status = {
            "status": "offline", 
            "ollama_status": "unreachable", 
            "chroma_status": "unreachable"
        }

# Helper to fetch history
def refresh_conversations():
    try:
        resp = requests.get(f"{BACKEND_URL}/history", timeout=3)
        if resp.status_code == 200:
            st.session_state.conversations = resp.json()
    except Exception:
        st.session_state.conversations = []

# Helper to ingest novels
def trigger_ingest():
    with st.spinner("📚 Sorting shelves and indexing books... This might take a moment."):
        try:
            resp = requests.post(f"{BACKEND_URL}/ingest", timeout=60)
            if resp.status_code == 200:
                st.success("📚 Library indexed successfully! All novel metadata is ready.")
                check_health()
                refresh_conversations()
            else:
                st.error(f"Failed to ingest library: {resp.text}")
        except Exception as e:
            st.error(f"Error during ingestion: {str(e)}")

# Helper to load conversation messages
def load_conversation(conv_id):
    try:
        resp = requests.get(f"{BACKEND_URL}/history/{conv_id}", timeout=3)
        if resp.status_code == 200:
            st.session_state.conversation_id = conv_id
            st.session_state.messages = resp.json()
        else:
            st.error("Failed to load conversation history.")
    except Exception as e:
        st.error(f"Error loading conversation: {str(e)}")

# Helper to delete conversation
def delete_conversation(conv_id):
    try:
        resp = requests.delete(f"{BACKEND_URL}/history/{conv_id}", timeout=3)
        if resp.status_code == 200:
            if st.session_state.conversation_id == conv_id:
                st.session_state.conversation_id = None
                st.session_state.messages = []
            refresh_conversations()
            st.rerun()
    except Exception as e:
        st.error(f"Error deleting conversation: {str(e)}")

# Perform initial checks
if not st.session_state.conversations:
    refresh_conversations()
check_health()

# SIDEBAR: Cozy Old Library Interface
with st.sidebar:
    st.markdown("<h1 style='text-align: center; margin-bottom: 0px;'>InkVerse AI</h1>", unsafe_allow_html=True)
    st.markdown("<p style='text-align: center; font-style: italic; color: #DFD2BC; margin-top: 0px; font-size: 0.9rem;'>\"Every story finds its reader.\"</p>", unsafe_allow_html=True)
    st.markdown("<hr style='margin-top: 10px; margin-bottom: 20px; border-color: #362215;'>", unsafe_allow_html=True)
    
    # Ingestion Status / Action
    h_status = st.session_state.health_status
    if "initialized" not in h_status.get("chroma_status", ""):
        st.warning("⚠️ Library database is empty or not initialized.")
        if st.button("📚 Ingest Sample Novels"):
            trigger_ingest()
            st.rerun()
    else:
        st.markdown(f"<p style='font-size: 0.85rem; color: #DFD2BC; margin-bottom: 15px;'>📖 Library: {h_status.get('chroma_status')}</p>", unsafe_allow_html=True)
        
    # New Chat Button
    if st.button("➕ Start New Conversation"):
        st.session_state.conversation_id = None
        st.session_state.messages = []
        st.session_state.input_value = ""
        st.rerun()
        
    st.markdown("<h3 style='margin-top: 25px; margin-bottom: 10px;'>History</h3>", unsafe_allow_html=True)
    
    # Conversations list
    if not st.session_state.conversations:
        st.markdown("<p style='font-style: italic; color: #8E7A6B; font-size: 0.9rem;'>No past conversations</p>", unsafe_allow_html=True)
    else:
        for conv in st.session_state.conversations:
            conv_id = conv["id"]
            title = conv["title"]
            
            # Active class
            is_active = (st.session_state.conversation_id == conv_id)
            active_style = "background-color: #D97706; color: #FAF6EE;" if is_active else ""
            
            # Use columns for list item & delete button
            col_item, col_del = st.columns([0.85, 0.15])
            with col_item:
                if st.button(f"📖 {title}", key=f"btn_{conv_id}", use_container_width=True):
                    load_conversation(conv_id)
                    st.rerun()
            with col_del:
                if st.button("🗑️", key=f"del_{conv_id}", help="Delete history"):
                    delete_conversation(conv_id)
                    
    # Bottom Actions
    st.markdown("<div style='position: fixed; bottom: 20px; width: 220px;'>", unsafe_allow_html=True)
    st.markdown("<hr style='border-color: #362215; margin-bottom: 10px;'>", unsafe_allow_html=True)
    if st.button("🔄 Refresh System Connection"):
        check_health()
        refresh_conversations()
        st.success("System status refreshed!")
    if st.button("🧹 Clear All Saved History"):
        for conv in st.session_state.conversations:
            try:
                requests.delete(f"{BACKEND_URL}/history/{conv['id']}", timeout=2)
            except Exception:
                pass
        st.session_state.conversation_id = None
        st.session_state.messages = []
        refresh_conversations()
        st.success("All history cleared!")
        st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

# MAIN AREA: Chat or Suggestions
st.markdown("<h2>InkVerse AI - Local Novel Librarian 🕯️</h2>", unsafe_allow_html=True)

# Display offline alert if backend is unreachable
if st.session_state.health_status.get("status") in ["offline", "unreachable"]:
    st.error("❌ InkVerse AI Backend Service is offline or unreachable. Please run the backend FastAPI server first!")
    st.info("💡 Run the backend: `.venv/bin/uvicorn backend.main:app --reload`")

# Render suggestion clicks helper
def run_prompt(prompt_text):
    st.session_state.input_value = prompt_text

# If there is no active chat history, show Welcome Screen with Example suggestions
if not st.session_state.messages:
    # Cozy greeting card
    st.markdown(
        """
        <div style="background-color: #F1EAD8; border: 1px solid #DFD2BC; border-radius: 12px; padding: 24px; margin-bottom: 30px; border-left: 5px solid #D97706;">
            <h3 style="margin-top: 0px; color: #4A2E1B;">Welcome to the InkVerse Library</h3>
            <p style="font-size: 1.05rem; line-height: 1.6; color: #2E1E12;">
                I am your cozy AI-powered Librarian. I have access to a database of rich metadata on curated novels. 
                Ask me to recommend novels by <strong>genre, mood, writing style, themes,</strong> or find books similar to your favorites. 
                I will only recommend books from my local registry and will not make up details.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )
    
    st.markdown("<h3>Curated Prompts for Inspiration</h3>", unsafe_allow_html=True)
    
    # 2x3 Grid of Suggestion Cards
    suggestions = [
        {"title": "Dark Fantasy", "desc": "Recommend me dark fantasy novels with political intrigue.", "text": "Recommend me dark fantasy novels with political intrigue."},
        {"title": "Harry Potter Next", "desc": "I loved Harry Potter or whimsical worlds. What should I read next?", "text": "I loved Harry Potter. What whimsical fantasy adventure should I read next?"},
        {"title": "Emotional & Heartwarming", "desc": "Give me emotional, slice-of-life romance or drama novels.", "text": "Give me emotional romance or slice of life novels that are heartwarming."},
        {"title": "Sci-Fi / Space", "desc": "Suggest science fiction books with themes of survival and space exploration.", "text": "Recommend novels similar to Interstellar, with space survival themes."},
        {"title": "Strong Protagonists", "desc": "Suggest books with strong, independent female protagonists.", "text": "Suggest books with strong female protagonists."},
        {"title": "Mystery Thrillers", "desc": "Recommend fast-paced mystery and psychological thrillers.", "text": "Recommend fast-paced mystery or psychological thrillers."}
    ]
    
    col1, col2 = st.columns(2)
    for i, sug in enumerate(suggestions):
        target_col = col1 if i % 2 == 0 else col2
        with target_col:
            st.markdown(
                f"""
                <div class="suggestion-card">
                    <div class="suggestion-title">✨ {sug['title']}</div>
                    <div class="suggestion-body">{sug['desc']}</div>
                </div>
                """,
                unsafe_allow_html=True
            )
            # Create a simple streamlit button underneath styled minimally to act as click handler
            if st.button("Ask this prompt", key=f"sug_btn_{i}", use_container_width=True):
                st.session_state.messages.append({"role": "user", "content": sug['text']})
                st.session_state.input_value = sug['text']
                st.rerun()

else:
    # Render messages using cozy custom bubbles
    for i, msg in enumerate(st.session_state.messages):
        role = msg["role"]
        content = msg["content"]
        
        # Meta block
        role_label = "📖 InkVerse Librarian" if role == "assistant" else "👤 Reader"
        bubble_class = "message-bubble-assistant" if role == "assistant" else "message-bubble-user"
        
        # Escape single quotes and HTML in content for JS copy button
        escaped_content = content.replace("'", "\\'").replace('"', '&quot;').replace('\n', '\\n')
        
        # Render HTML
        st.markdown(
            f"""
            <div style="width: 100%; display: flow-root;">
                <div class="message-meta" style="float: {'left' if role == 'assistant' else 'right'};">
                    {role_label}
                </div>
                <div class="{bubble_class}">
                    {content}
                    {f'<div style="text-align: right; margin-top: 8px;"><button class="icon-btn" onclick="navigator.clipboard.writeText(\'{escaped_content}\')">📋 Copy Response</button></div>' if role == 'assistant' else ''}
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

# Chat input at bottom
user_input = st.chat_input("Ask the AI Librarian (e.g., 'Recommend books like Dune')...")

# If user submits prompt (either via input box or suggestion button session click trigger)
if user_input or st.session_state.input_value:
    # Use session trigger value or manual input
    prompt_text = user_input or st.session_state.input_value
    st.session_state.input_value = "" # Reset trigger
    
    # If user submitted manual text (suggestion click already appended user message)
    if not st.session_state.messages or st.session_state.messages[-1]["content"] != prompt_text:
        st.session_state.messages.append({"role": "user", "content": prompt_text})
        st.rerun()
        
    # Setup request body
    chat_payload = {
        "query": prompt_text,
        "conversation_id": st.session_state.conversation_id
    }
    
    # Display user's new message bubble right away
    st.markdown(
        f"""
        <div style="width: 100%; display: flow-root;">
            <div class="message-meta" style="float: right;">👤 Reader</div>
            <div class="message-bubble-user">{prompt_text}</div>
        </div>
        """,
        unsafe_allow_html=True
    )
    
    # Setup assistant bubble for streaming
    st.markdown(
        """
        <div style="width: 100%; display: flow-root;">
            <div class="message-meta" style="float: left;">📖 InkVerse Librarian</div>
        </div>
        """,
        unsafe_allow_html=True
    )
    
    # Stream container
    assistant_placeholder = st.empty()
    full_response = ""
    
    with st.spinner("🕯️ The Librarian is reading the scrolls..."):
        try:
            # POST Request with Stream
            resp = requests.post(f"{BACKEND_URL}/chat", json=chat_payload, stream=True, timeout=30)
            
            if resp.status_code == 200:
                # Capture conversation ID from header if starting new conversation
                new_conv_id = resp.headers.get("x-conversation-id")
                if new_conv_id:
                    st.session_state.conversation_id = new_conv_id
                
                # Iterate and stream response
                for chunk in resp.iter_content(chunk_size=None, decode_unicode=True):
                    if chunk:
                        full_response += chunk
                        assistant_placeholder.markdown(
                            f"""
                            <div class="message-bubble-assistant">
                                {full_response}
                            </div>
                            """,
                            unsafe_allow_html=True
                        )
                
                # Save assistant message into session state history to survive reruns
                st.session_state.messages.append({"role": "assistant", "content": full_response})
                refresh_conversations()
                st.rerun()
            else:
                st.error(f"Librarian API Error: HTTP {resp.status_code} - {resp.text}")
        except Exception as e:
            st.error(f"Librarian Connection Error: {str(e)}")
