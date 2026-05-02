"""
FastAPI Server — Audio Customer Support Agent
=============================================
Endpoints:
  GET  /           → API info
  GET  /health     → component status
  POST /chat/text  → text query  → {response_text, transcript, processing_time_ms}
  POST /chat/audio → audio file  → {success, audio_response, transcript, processing_time_ms}
  POST /debug/stt  → audio file  → {transcription}
"""

from __future__ import annotations

import base64
import logging
import os
import time
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

load_dotenv()

from src.pipeline import AudioSupportPipeline, PipelineConfig, create_pipeline

# ──────────────────────────────────────────────────────────────────────────────
# Logging
# ──────────────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Pydantic models
# ──────────────────────────────────────────────────────────────────────────────

class TextRequest(BaseModel):
    text: str
    parameters: Optional[Dict[str, Any]] = {}


class HealthResponse(BaseModel):
    status: str
    components: Dict[str, bool]
    message: str


class TextResponse(BaseModel):
    response_text: str
    transcript: Dict[str, Optional[str]]   # {user_input, agent_response}
    processing_time_ms: int


class AudioResponse(BaseModel):
    success: bool
    audio_response: Optional[str]          # base64-encoded MP3
    transcript: Dict[str, Optional[str]]   # {user_input, agent_response}
    processing_time_ms: int


# ──────────────────────────────────────────────────────────────────────────────
# App factory
# ──────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Audio Customer Support Agent API",
    description=(
        "Production-ready REST API for the STT → RAG → Groq LLM → TTS pipeline. "
        "Groq is always used; responses are grounded in the knowledge base."
    ),
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global pipeline — initialised at startup
pipeline: Optional[AudioSupportPipeline] = None


# ──────────────────────────────────────────────────────────────────────────────
# Lifecycle
# ──────────────────────────────────────────────────────────────────────────────

@app.on_event("startup")
async def startup_event() -> None:
    global pipeline

    logger.info("Starting Audio Support Agent API v2.0 ...")

    # Validate critical env vars early
    groq_key = os.getenv("GROQ_API_KEY", "")
    if not groq_key:
        logger.error(
            "GROQ_API_KEY is not set. "
            "The pipeline will fail to initialise. "
            "Add it to your .env file."
        )

    stt_config = {
        "model": os.getenv("STT_MODEL", "base"),
    }

    llm_config = {
        "groq_api_key": groq_key,
        "model": os.getenv("GROQ_MODEL", "llama3-8b-8192"),
        "temperature": float(os.getenv("GROQ_TEMPERATURE", "0.2")),
    }

    tts_config = {
        "voice": os.getenv("TTS_VOICE", "en-US-AriaNeural"),
    }

    try:
        pipeline = await create_pipeline(stt_config, llm_config, tts_config)
        logger.info("Pipeline initialised successfully.")
    except Exception as exc:
        # Log but don't crash — server still starts; /health will show the problem
        logger.error("Pipeline initialisation failed: %s", exc)


@app.on_event("shutdown")
async def shutdown_event() -> None:
    global pipeline
    if pipeline:
        logger.info("Shutting down pipeline ...")
        await pipeline.cleanup()
        pipeline = None


# ──────────────────────────────────────────────────────────────────────────────
# Helper
# ──────────────────────────────────────────────────────────────────────────────

def _require_pipeline() -> AudioSupportPipeline:
    if pipeline is None or not pipeline.is_initialized:
        raise HTTPException(
            status_code=503,
            detail="Pipeline is not ready. Check /health for component status.",
        )
    return pipeline


# ──────────────────────────────────────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────────────────────────────────────

@app.get("/", response_model=Dict[str, str])
async def root() -> Dict[str, str]:
    """API information."""
    return {
        "message": "Audio Customer Support Agent API",
        "version": "2.0.0",
        "docs": "/docs",
        "health": "/health",
        "architecture": "STT → RAG → Groq LLM → TTS",
    }


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health status of all pipeline components."""
    if pipeline is None:
        return HealthResponse(
            status="unhealthy",
            components={
                "pipeline_initialized": False,
                "stt_ready": False,
                "llm_ready": False,
                "tts_ready": False,
            },
            message="Pipeline not initialised. Check server logs.",
        )

    try:
        components = await pipeline.health_check()
        all_healthy = all(components.values())
        return HealthResponse(
            status="healthy" if all_healthy else "degraded",
            components=components,
            message="All components ready." if all_healthy else "One or more components are not ready.",
        )
    except Exception as exc:
        logger.exception("Health check raised an exception: %s", exc)
        return HealthResponse(
            status="error",
            components={},
            message=f"Health check failed: {exc}",
        )


@app.post("/chat/text", response_model=TextResponse)
async def chat_text(request: TextRequest) -> JSONResponse:
    """
    Process a text query through RAG → Groq LLM.

    Returns response_text, a transcript dict, and processing_time_ms.
    """
    p = _require_pipeline()

    if not request.text.strip():
        raise HTTPException(status_code=422, detail="'text' field cannot be empty.")

    start = time.time()

    try:
        response_text, _ = await p.process_text(
            request.text.strip(), **(request.parameters or {})
        )
    except Exception as exc:
        logger.exception("Text chat processing error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    return JSONResponse(
        status_code=200,
        content={
            "response_text": response_text,
            "transcript": {
                "user_input": request.text.strip(),
                "agent_response": response_text,
            },
            "processing_time_ms": int((time.time() - start) * 1000),
        },
    )


@app.post("/chat/audio", response_model=AudioResponse)
async def chat_audio(audio: UploadFile = File(...)) -> JSONResponse:
    """
    Full audio pipeline: STT → RAG → Groq LLM → TTS.

    Returns base64-encoded MP3 audio, transcript, and timing.
    """
    p = _require_pipeline()

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=422, detail="Uploaded audio file is empty.")

    result = await p.process_audio_with_transcript(audio_bytes)

    if not result.get("success"):
        # Pipeline returned a structured error
        error_detail = result.get("error", "Unknown pipeline error.")
        logger.error("Audio pipeline failed: %s", error_detail)
        raise HTTPException(status_code=500, detail=error_detail)

    audio_b64 = base64.b64encode(result["audio_bytes"]).decode("utf-8")

    return JSONResponse(
        status_code=200,
        content={
            "success": True,
            "audio_response": audio_b64,
            "transcript": result["transcript"],
            "processing_time_ms": result["processing_time_ms"],
        },
    )


@app.post("/debug/stt")
async def debug_stt(audio: UploadFile = File(...)) -> JSONResponse:
    """
    Debug endpoint: transcribe audio without LLM or TTS.

    Useful for verifying Whisper is working correctly.
    """
    p = _require_pipeline()

    audio_bytes = await audio.read()
    if not audio_bytes:
        raise HTTPException(status_code=422, detail="Uploaded audio file is empty.")

    if not p.stt:
        raise HTTPException(status_code=503, detail="STT component is not available.")

    try:
        transcription = await p.stt.transcribe(audio_bytes)
        return JSONResponse(
            status_code=200,
            content={"transcription": transcription},
        )
    except Exception as exc:
        logger.exception("STT debug error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


# ──────────────────────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.api.server:app",
        host="0.0.0.0",
        port=8000,
        reload=False,   # Set True during development
        log_level="info",
    )