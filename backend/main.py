import uuid
import requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional

from backend.config import settings
from backend import database, rag

app = FastAPI(
    title="InkVerse AI API",
    description="Backend API for local RAG-based novel recommendations",
    version="1.0.0"
)

# Configure CORS to allow interactions from Streamlit
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["x-conversation-id"]
)

# Initialize database on startup
@app.on_event("startup")
def startup_event():
    database.init_db()

class ChatRequest(BaseModel):
    query: str
    conversation_id: Optional[str] = None
    title: Optional[str] = None

class HealthResponse(BaseModel):
    status: str
    ollama_status: str
    chroma_status: str

@app.get("/health", response_model=HealthResponse)
def health():
    # 1. Check Ollama reachability
    ollama_status = "unreachable"
    try:
        resp = requests.get(f"{settings.ollama_base_url}/api/tags", timeout=2)
        if resp.status_code == 200:
            # Check if our model is downloaded
            models_info = resp.json().get("models", [])
            models_list = [m.get("name") for m in models_info]
            if settings.ollama_model in models_list or any(settings.ollama_model in name for name in models_list):
                ollama_status = "healthy"
            else:
                ollama_status = f"warning: model '{settings.ollama_model}' not found in local models list"
    except Exception as e:
        ollama_status = f"unreachable: {str(e)}"
        
    # 2. Check Chroma DB status
    chroma_status = "uninitialized"
    try:
        db = rag.get_vector_store()
        doc_count = len(db.get().get('documents', []))
        chroma_status = f"initialized ({doc_count} chunks)"
    except Exception as e:
        chroma_status = f"error: {str(e)}"
        
    # 3. Overall status
    is_ollama_ok = "healthy" in ollama_status
    is_chroma_ok = "initialized" in chroma_status
    status = "healthy" if (is_ollama_ok and is_chroma_ok) else "degraded"
    
    return HealthResponse(
        status=status,
        ollama_status=ollama_status,
        chroma_status=chroma_status
    )

@app.post("/ingest")
def ingest():
    try:
        res = rag.ingest_documents()
        if res.get("status") == "error":
            raise HTTPException(status_code=500, detail=res.get("message"))
        return res
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {str(e)}")

@app.get("/history")
def get_history():
    try:
        return database.get_conversations()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/history/{conversation_id}")
def get_conversation_messages(conversation_id: str):
    try:
        return database.get_messages(conversation_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/history/{conversation_id}")
def delete_history(conversation_id: str):
    try:
        success = database.delete_conversation(conversation_id)
        if not success:
            raise HTTPException(status_code=404, detail="Conversation not found")
        return {"status": "success", "message": "Conversation deleted"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chat")
def chat(request: ChatRequest):
    conv_id = request.conversation_id
    is_new = False
    
    # Create new conversation if not provided
    if not conv_id:
        conv_id = str(uuid.uuid4())
        title = request.title or request.query[:30] + ("..." if len(request.query) > 30 else "")
        database.create_conversation(conv_id, title)
        is_new = True
        
    try:
        # Get history prior to user's new message
        history_before = database.get_messages(conv_id)
        
        # Save user message to database
        user_msg_id = str(uuid.uuid4())
        database.save_message(user_msg_id, conv_id, "user", request.query)
        
        # Define generator for streaming responses
        def stream_generator():
            full_response = []
            try:
                # Retrieve from RAG pipeline and stream back
                for chunk in rag.query_rag_stream(request.query, history_before):
                    full_response.append(chunk)
                    yield chunk
            except Exception as e:
                err_text = f"\n\n[System Error: {str(e)}. Please check if Ollama is running and model '{settings.ollama_model}' is pulled.]"
                yield err_text
                full_response.append(err_text)
            finally:
                # Save complete assistant reply to database
                assistant_reply = "".join(full_response)
                if assistant_reply.strip():
                    assistant_msg_id = str(uuid.uuid4())
                    database.save_message(assistant_msg_id, conv_id, "assistant", assistant_reply)
        
        return StreamingResponse(
            stream_generator(),
            media_type="text/plain",
            headers={"x-conversation-id": conv_id}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to initiate chat stream: {str(e)}")
