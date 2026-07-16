# InkVerse AI 📚🕯️

> **Tagline**: *"Every story finds its reader."*

InkVerse AI is a beautiful, cozy, local AI-powered Novel Recommendation Assistant. Unlike normal chatbots, it utilizes Retrieval-Augmented Generation (RAG) to query structured information about novels from a local knowledge base (a set of markdown files) and generates personalized book recommendations.

Everything runs **completely locally** using Ollama and local vector storage, ensuring total privacy and independence from cloud APIs.

---

## 🏛️ System Architecture & RAG Flow

The application is split into a **FastAPI backend** (which manages ChromaDB, SQLite history, and Ollama integration) and a **Streamlit frontend** styled with custom CSS to resemble a cozy reading room or an antique library card catalog.

### RAG Flowchart

```
 Reader Query (Frontend)
         ↓
    POST /chat (Backend)
         ↓
  Embed Query (sentence-transformers/all-MiniLM-L6-v2)
         ↓
 Query ChromaDB (Local Vector Database)
         ↓
 Concatenate Context (Top-K Chunks + Metadata)
         ↓
 Construct Prompt (Expert Librarian Persona + Context + Chat History)
         ↓
 Stream Ollama (llama3.2:3b local inference)
         ↓
 Save Messages (SQLite database)
         ↓
 Render Stream (Frontend Markdown Bubbles)
```

---

## 📂 Project Structure

```text
backend/
    __init__.py
    main.py         # FastAPI routes, startup/shutdown logic, CORS
    config.py       # Pydantic Settings configuration loader
    database.py     # SQLite conversation history storage manager
    rag.py          # Document parser, text splitter, ChromaDB interactions, LLM stream generator
data/
    novels/         # Curated local novel database (25 structured markdown files)
    chroma_db/      # Persisted ChromaDB collection binaries
    history.db      # SQLite chat history database
streamlit_app/
    app.py          # Streamlit UI page logic, chat UI, state management
    styles/
        custom.css  # Elegant CSS theme (warm parchment, dark wood, gold/amber accents)
.env                # Local configuration file (created from template)
.env.example        # Environment variable template
requirements.txt    # Python library requirements list
README.md           # This documentation guide
```

---

## 🛠️ Setup and Installation

### 1. Prerequisites
Ensure you have **Python 3.12+** and **Pip** (or **uv**) installed on your machine.

### 2. Download and Run Ollama
1. Download Ollama from [ollama.com](https://ollama.com) and install it for your OS.
2. Start the Ollama daemon on your machine:
   - On Linux/macOS, it typically runs as a system service. If not, start it manually with:
     ```bash
     ollama serve
     ```
3. Pull the required model (`llama3.2:3b`):
   ```bash
   ollama pull llama3.2:3b
   ```

### 3. Clone and Setup Environment
1. Navigate to the project root directory.
2. Create and activate a virtual environment:
   ```bash
   uv venv
   source .venv/bin/activate
   # Or using standard python:
   # python3 -m venv .venv
   # source .venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy the environment template:
   ```bash
   cp .env.example .env
   ```

---

## 🚀 Running the Application

For a fully working setup, you need to run both the Backend and Frontend servers.

### 1. Start the FastAPI Backend
From the root directory, run:
```bash
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```
The API will start running at `http://127.0.0.1:8000`. You can view the automated OpenAPI documentation at `http://127.0.0.1:8000/docs`.

### 2. Start the Streamlit Frontend
In a new terminal window (with the virtual environment activated), run:
```bash
.venv/bin/streamlit run streamlit_app/app.py
```
This will start the web application on `http://127.0.0.1:8501`. 

---

## 📖 Using InkVerse AI

### Initial Ingestion
When you open the web application for the first time, your local ChromaDB collection will be empty.
1. Click the **📚 Ingest Sample Novels** button in the sidebar.
2. The backend will parse the 25 sample novels inside `data/novels/`, split them using `RecursiveCharacterTextSplitter` (chunk size 500, overlap 100), generate vector embeddings via `all-MiniLM-L6-v2`, and save them to `data/chroma_db/`.
3. Once completed, your system status will update to **initialized (75 chunks)**.

### Adding New Novels
To grow your library's knowledge:
1. Create a new `.md` file inside `data/novels/` (e.g. `data/novels/new_book.md`).
2. Format the file using the standard metadata template:
   ```markdown
   Title: Book Title
   Author: Author Name
   Genres:
   Genre 1
   Genre 2
   Themes:
   Theme 1
   Mood:
   Cozy/Mysterious
   Synopsis:
   Spoiler-free summary here...
   Why Read:
   Why people love this book...
   Tags:
   Tag1
   Tag2
   ```
3. Click **📚 Ingest Sample Novels** (or refresh library) on the frontend to re-index the database. The system automatically performs an idempotent refresh without creating duplicate entries.

---

## 🔌 API Endpoints

The FastAPI server exposes the following endpoints:

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Verifies Ollama connectivity and ChromaDB collection status. |
| `POST` | `/ingest` | Triggers document ingestion and rebuilds the vector database. |
| `GET` | `/history` | Retrieves a list of all active conversations. |
| `GET` | `/history/{id}` | Retrieves the complete message list for a specific conversation. |
| `DELETE` | `/history/{id}` | Deletes a conversation and its associated message database rows. |
| `POST` | `/chat` | Handles query submissions, retrieves relevant context, and streams the LLM response. |

---

## 🔧 Troubleshooting

### 1. Ingestion failed: "attempt to write a readonly database"
This happens if file permissions are locked or if uvicorn holds active handles. Our codebase handles this by performing in-place document deletion rather than folder recreation (`shutil.rmtree`). If you still encounter this:
- Stop both servers.
- Manually delete `data/chroma_db/` folder.
- Restart the backend and run ingestion again.

### 2. Backend fails to connect to Ollama
- Ensure `ollama serve` is running.
- Verify you pulled the correct model name: `ollama run llama3.2:3b`.
- Check if your firewall blocks port `11434`.

### 3. Frontend shows "API offline or unreachable"
- Verify that uvicorn is running on port `8000`.
- Verify `.env` file lists `BACKEND_URL=http://localhost:8000` or the correct custom API URL.
