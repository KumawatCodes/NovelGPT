import os
import shutil
from typing import List, Dict, Any, Generator
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_community.llms import Ollama
from backend.config import settings

def get_embeddings():
    return HuggingFaceEmbeddings(model_name=settings.embedding_model)

def get_vector_store():
    embeddings = get_embeddings()
    return Chroma(
        persist_directory=settings.chroma_db_path,
        embedding_function=embeddings,
        collection_name="novel_metadata"
    )

def parse_metadata(content: str) -> Dict[str, str]:
    metadata = {}
    lines = content.split('\n')
    for line in lines:
        if line.startswith('Title:'):
            metadata['title'] = line.replace('Title:', '').strip()
        elif line.startswith('Author:'):
            metadata['author'] = line.replace('Author:', '').strip()
    
    if 'title' not in metadata:
        metadata['title'] = "Unknown Title"
    if 'author' not in metadata:
        metadata['author'] = "Unknown Author"
    return metadata

def ingest_documents() -> Dict[str, Any]:
    novels_dir = "data/novels"
    if not os.path.exists(novels_dir):
        return {"status": "error", "message": f"Novels directory '{novels_dir}' not found."}
    
    # 1. Clear existing Chroma DB records in the collection to prevent duplicates
    db = get_vector_store()
    try:
        existing = db.get()
        if existing and 'ids' in existing and existing['ids']:
            db.delete(ids=existing['ids'])
    except Exception as e:
        # Pass if collection is not yet created or empty
        pass
            
    embeddings = get_embeddings()
    documents = []
    
    # 2. Read each novel file and split it into chunks
    for filename in os.listdir(novels_dir):
        if not filename.endswith('.md'):
            continue
        filepath = os.path.join(novels_dir, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            
        # Parse Title and Author to attach context to each chunk
        metadata = parse_metadata(content)
        title = metadata['title']
        author = metadata['author']
        
        # Split document using RecursiveCharacterTextSplitter
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap
        )
        
        chunks = text_splitter.split_text(content)
        
        # Prepend the book identity to each chunk to avoid loss of context during retrieval
        for i, chunk in enumerate(chunks):
            chunk_text = f"Book: {title} by {author}\n\n{chunk}"
            doc = Document(
                page_content=chunk_text,
                metadata={
                    "title": title,
                    "author": author,
                    "source": filename,
                    "chunk_id": i
                }
            )
            documents.append(doc)
            
    if not documents:
        return {"status": "warning", "message": "No documents found to ingest."}
        
    # 3. Add chunks to local Chroma DB
    db.add_documents(documents=documents)
    
    return {
        "status": "success", 
        "message": f"Successfully ingested {len(documents)} chunks from {len(os.listdir(novels_dir))} novels."
    }

def query_rag_stream(query: str, history: List[Dict[str, str]]) -> Generator[str, None, None]:
    # 1. Retrieve relevant chunks
    db = get_vector_store()
    retrieved_docs = db.similarity_search(query, k=5)
    
    context_str = ""
    for doc in retrieved_docs:
        context_str += f"---\n{doc.page_content}\n"
    context_str += "---\n"
    
    # 2. Format history
    history_str = ""
    for msg in history[-6:]:  # Keep last 3 turns
        role = "User" if msg['role'] == 'user' else "Librarian"
        history_str += f"{role}: {msg['content']}\n"
        
    # 3. Create prompt
    prompt = f"""You are InkVerse AI Librarian, a warm, knowledgeable, and helpful AI assistant designed to recommend books. You answer the user's questions based ONLY on the retrieved novel metadata context provided below.

Rules:
- Recommend books naturally using details from the context (genres, themes, mood, synopsis, why read, similar books).
- Compare books if asked.
- Suggest books based on the user's mood, preferred genres, writing style, or themes found in the context.
- Be cozy, elegant, and polite. Feel free to use a few bookish emojis (e.g. 📚, 📖, 🕯️, ✍️) naturally, but keep it professional.
- If the user's request cannot be answered using the provided context, say politely that you do not have information on that book or topic in your library yet, and offer to help with other queries.
- DO NOT hallucinate. Never invent facts, ratings, or summaries outside the retrieved context.

Retrieved Context (Books in Library):
{context_str}

Conversation History:
{history_str}

User Query:
{query}

Librarian:"""

    # 4. Invoke Ollama using streaming
    llm = Ollama(base_url=settings.ollama_base_url, model=settings.ollama_model)
    
    # Return generator for streaming response
    for chunk in llm.stream(prompt):
        yield chunk
