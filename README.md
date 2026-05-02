# Audio Customer Support Agent

A **production-ready** audio-based customer support agent that processes queries through a complete **STT → RAG → TTS** pipeline.

**Full end-to-end workflow**: Audio Input → Speech Recognition → Knowledge Base Retrieval → Clean Answer Generation → Audio Synthesis → Response

### Key Features
- ✅ Speech-to-Text (OpenAI Whisper, local inference)
- ✅ Retrieval-Augmented Generation (ChromaDB, Semantic Search)
- ✅ Text-to-Speech (Edge-TTS, natural audio)
- ✅ REST API (FastAPI with JSON responses)
- ✅ Web UI (Streamlit for testing)
- ✅ Base64 audio responses (easy frontend integration)
- ✅ Production-ready logging and error handling

## Tech Stack

- **Backend**: FastAPI + Uvicorn
- **STT**: OpenAI Whisper (local, CPU-friendly)
- **RAG**: ChromaDB + Sentence Transformers
- **TTS**: Edge-TTS (free, no API key needed)
- **Frontend**: Streamlit
- **Database**: ChromaDB (persistent)
- **Python**: 3.9+

## Setup & Installation

### 1. Prerequisites
- Python 3.9+
- Git
- FFmpeg (auto-managed via `imageio-ffmpeg`)

### 2. Clone & Install

```bash
git clone <repo-url>
cd audio_support_agent

# Create virtual environment
python -m venv .venv

# Activate
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration

Create `.env` file:

```bash
# Optional: For external LLM calls (leave empty for RAG-only)
GROQ_API_KEY=your_api_key_here

# Model settings
STT_MODEL=base                          # tiny, base, small, medium, large
GROQ_MODEL=llama-3.3-70b-versatile
GROQ_TEMPERATURE=0.2
TTS_VOICE=en-US-AriaNeural
```

**Note**: The system works perfectly with RAG-only mode (no external LLM needed). Leave `GROQ_API_KEY` empty to use local responses.

## Running the Application

### Backend Server

```bash
cd audio_support_agent
python -m src.api.server
```

Server starts at: `http://localhost:8000`
- API Docs (Swagger): `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Frontend UI (Streamlit)

```bash
streamlit run streamlit_app.py
```

UI starts at: `http://localhost:8501`

### What to Expect on Startup

1. **STT**: Whisper model downloads (~140MB on first run)
2. **Knowledge Base**: 16 documents ingested into ChromaDB
3. **Embeddings**: Sentence Transformers model loaded
4. **Server Ready**: Full pipeline initialized

Startup time: ~2-3 minutes first run, ~30 seconds thereafter

## API Reference

### 1. Health Check
```bash
GET /health
```

**Response:**
```json
{
  "status": "healthy",
  "components": {
    "pipeline_initialized": true,
    "stt_ready": true,
    "llm_ready": true,
    "tts_ready": true
  },
  "message": "All components ready"
}
```

### 2. Text Chat
```bash
POST /chat/text
Content-Type: application/json

{
  "text": "What is your return policy?",
  "parameters": {}
}
```

**Response:**
```json
{
  "response_text": "We offer a 30-day return policy. Items must be unused and in original packaging.",
  "audio_available": true,
  "processing_time_ms": 245
}
```

### 3. Audio Chat (Complete Pipeline)
```bash
POST /chat/audio
Content-Type: multipart/form-data

audio=@user_question.wav
```

**Response:**
```json
{
  "success": true,
  "audio_response": "//NExAAiVAP8...(base64 MP3)...",
  "transcript": {
    "user_input": "What is your return policy?",
    "agent_response": "We offer a 30-day return policy. Items must be unused and in original packaging."
  },
  "processing_time_ms": 1234
}
```

### 4. STT Debug
```bash
POST /debug/stt
Content-Type: multipart/form-data

audio=@user_question.wav
```

**Response:**
```json
{
  "transcription": "What is your return policy?"
}
```