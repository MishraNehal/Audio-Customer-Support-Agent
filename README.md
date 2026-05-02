# Audio Customer Support Agent

An audio-based customer support assistant that turns speech into a grounded spoken reply.

Pipeline:

Audio input → Whisper STT → ChromaDB RAG → Groq LLM → Edge-TTS → audio response

## Features

- Speech-to-text with local Whisper inference
- Retrieval over a persistent ChromaDB knowledge base
- Groq-backed answer generation with grounded prompts
- Text-to-speech with Edge-TTS
- FastAPI backend with JSON APIs
- Streamlit UI for text chat, audio upload, and microphone recording
- Base64 audio responses for easy frontend integration

## Stack

- Backend: FastAPI, Uvicorn
- STT: OpenAI Whisper
- Retrieval: ChromaDB, sentence-transformers
- LLM: Groq API
- TTS: Edge-TTS
- UI: Streamlit
- Python: 3.9+

## Project Structure

- `src/api/server.py` - FastAPI app and endpoints
- `src/pipeline.py` - STT → LLM → TTS orchestration
- `src/llm/agent.py` - Retrieval, prompt building, Groq calls
- `src/llm/knowledge_base.py` - Support articles and metadata
- `src/stt/base_stt.py` - Whisper wrapper and ffmpeg setup
- `src/tts/base_tts.py` - Edge-TTS wrapper
- `streamlit_app.py` - UI for text and audio testing
- `src/utils/kb_test.py` - Knowledge base test helper
- `tests/test_stt.py` - STT test scaffold

## Setup

1. Create and activate a virtual environment.

```bash
python -m venv .venv
.venv\Scripts\activate
```

2. Install dependencies.

```bash
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and fill in your Groq key.

```env
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=groq-1.5-mini
GROQ_TEMPERATURE=0.7
STT_MODEL=base
TTS_VOICE=en-US-AriaNeural
FASTAPI_HOST=0.0.0.0
FASTAPI_PORT=8000
```

The repository includes `.gitignore` so `.env`, `.venv`, and generated data are not committed.

## Run the App

Start the API server:

```bash
python -m src.api.server
```

Open API docs:

- `http://localhost:8000/docs`
- `http://localhost:8000/redoc`

Start the Streamlit UI:

```bash
streamlit run streamlit_app.py
```

Open the UI at:

- `http://localhost:8501`

## API Endpoints

### Health

```http
GET /health
```

### Text chat

```http
POST /chat/text
Content-Type: application/json

{
  "text": "What is your return policy?",
  "parameters": {}
}
```

### Audio chat

```http
POST /chat/audio
Content-Type: multipart/form-data

audio=@user_question.wav
```

Returns base64 audio plus the transcript and processing time.

### STT debug

```http
POST /debug/stt
Content-Type: multipart/form-data

audio=@user_question.wav
```

## Knowledge Base

The knowledge base lives in `src/llm/knowledge_base.py` and is loaded into ChromaDB at startup. If you edit the KB file and restart the server, the agent will reingest documents as needed.

You can inspect the KB with:

```bash
python src/utils/kb_test.py
```

## GitHub Upload

This repo is ready to publish. Use these commands from the project root:

```bash
git init
git add .
git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/MishraNehal/Audio-Customer-Support-Agent.git
git push -u origin main
```

If the remote already exists:

```bash
git remote set-url origin https://github.com/MishraNehal/Audio-Customer-Support-Agent.git
git push -u origin main
```