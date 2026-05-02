"""
Audio Support Pipeline
======================
Orchestrates: STT → LLM Agent (RAG + Groq) → TTS

Design notes:
- process_audio_with_transcript() is the primary method used by the API layer.
- TTS failure returns a silent WAV placeholder so the audio endpoint always
  responds — the transcript still carries the text answer.
- All errors are logged and re-raised (or wrapped) so callers can decide
  how to respond rather than silently dropping failures.
"""

from __future__ import annotations

import asyncio
import io
import logging
import struct
import time
import wave
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from src.stt.base_stt import BaseSTT, STTService
from src.llm.agent import BaseAgent, CustomerSupportAgent
from src.tts.base_tts import BaseTTS, TTSService


logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Configuration dataclass
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class PipelineConfig:
    stt_config: Dict[str, Any]
    llm_config: Dict[str, Any]
    tts_config: Dict[str, Any]
    enable_logging: bool = True


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────

def _silent_wav(duration_seconds: float = 1.0) -> bytes:
    """Generate a silent WAV file as a bytes object (used when TTS fails)."""
    sample_rate = 16_000
    n_frames = int(sample_rate * duration_seconds)
    buf = io.BytesIO()
    with wave.open(buf, "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{n_frames}h", *([0] * n_frames)))
    buf.seek(0)
    return buf.read()


# ──────────────────────────────────────────────────────────────────────────────
# Pipeline
# ──────────────────────────────────────────────────────────────────────────────

class AudioSupportPipeline:
    """
    Main pipeline: STT → LLM Agent → TTS.

    Lifecycle:
        pipeline = AudioSupportPipeline(config)
        await pipeline.initialize()
        result = await pipeline.process_audio_with_transcript(audio_bytes)
        await pipeline.cleanup()
    """

    def __init__(self, config: PipelineConfig) -> None:
        self.config = config
        self.stt: Optional[BaseSTT] = None
        self.llm_agent: Optional[BaseAgent] = None
        self.tts: Optional[BaseTTS] = None
        self.is_initialized: bool = False
        self.logger = logging.getLogger(__name__)

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def initialize(self) -> None:
        """
        Initialise all three pipeline components sequentially.
        Raises immediately if any component fails — no partial init.
        """
        self.logger.info("Initialising Audio Support Pipeline ...")

        try:
            self.logger.info("  [1/3] Initialising STT (Whisper) ...")
            self.stt = STTService(self.config.stt_config)
            await self.stt.initialize()
            self.logger.info("       STT ready.")

            self.logger.info("  [2/3] Initialising LLM Agent (Groq + ChromaDB) ...")
            self.llm_agent = CustomerSupportAgent(self.config.llm_config)
            await self.llm_agent.initialize()
            self.logger.info("       LLM Agent ready.")

            self.logger.info("  [3/3] Initialising TTS (Edge-TTS) ...")
            self.tts = TTSService(self.config.tts_config)
            await self.tts.initialize()
            self.logger.info("       TTS ready.")

            if not all([self.stt.is_ready(), self.llm_agent.is_initialized, self.tts.is_ready()]):
                raise RuntimeError(
                    "One or more pipeline components failed their readiness check."
                )

            self.is_initialized = True
            self.logger.info("Pipeline fully initialised and ready.")

        except Exception:
            self.logger.exception("Pipeline initialisation failed — cleaning up.")
            await self.cleanup()
            raise

    async def cleanup(self) -> None:
        """Release all component resources."""
        self.logger.info("Cleaning up pipeline resources ...")
        for component in (self.stt, self.llm_agent, self.tts):
            if component is not None:
                try:
                    await component.cleanup()
                except Exception as exc:
                    self.logger.warning("Cleanup error for %s: %s", component, exc)
        self.stt = None
        self.llm_agent = None
        self.tts = None
        self.is_initialized = False
        self.logger.info("Pipeline cleanup complete.")

    # ── Health ────────────────────────────────────────────────────────────────

    async def health_check(self) -> Dict[str, bool]:
        return {
            "pipeline_initialized": self.is_initialized,
            "stt_ready": self.stt.is_ready() if self.stt else False,
            "llm_ready": self.llm_agent.is_initialized if self.llm_agent else False,
            "tts_ready": self.tts.is_ready() if self.tts else False,
        }

    # ── Core processing methods ───────────────────────────────────────────────

    async def process_text(self, text_input: str, **kwargs) -> Tuple[str, bytes]:
        """
        Process a text query and return (response_text, response_audio_bytes).

        Used by the /chat/text endpoint.
        """
        if not self.is_initialized:
            raise RuntimeError("Pipeline is not initialised.")

        self.logger.info("process_text | input='%s'", text_input[:100])

        agent_response = await self.llm_agent.process_query(text_input, **kwargs)
        self.logger.info("process_text | llm_response='%s'", agent_response[:120])

        try:
            response_audio = await self.tts.synthesize(agent_response, **kwargs)
        except Exception as exc:
            self.logger.warning("TTS synthesis failed (process_text): %s", exc)
            response_audio = _silent_wav()

        return agent_response, response_audio

    async def process_audio_with_transcript(
        self, audio_bytes: bytes, **kwargs
    ) -> Dict[str, Any]:
        """
        Full pipeline: STT → LLM → TTS.

        Returns a dict consumed directly by the /chat/audio endpoint:
        {
            "success": bool,
            "transcript": {"user_input": str, "agent_response": str},
            "audio_bytes": bytes,
            "processing_time_ms": int,
            "error": str   (only when success=False)
        }
        """
        if not self.is_initialized:
            return {
                "success": False,
                "error": "Pipeline is not initialised.",
                "processing_time_ms": 0,
            }

        start = time.time()

        # ── Step 1: STT ──────────────────────────────────────────────────────
        try:
            self.logger.info("STT: transcribing audio (%d bytes) ...", len(audio_bytes))
            user_input = await self.stt.transcribe(audio_bytes, **kwargs)
            self.logger.info("STT: '%s'", user_input[:120])
        except Exception as exc:
            self.logger.exception("STT failed: %s", exc)
            return {
                "success": False,
                "error": f"Speech-to-text failed: {exc}",
                "processing_time_ms": int((time.time() - start) * 1000),
            }

        if not user_input.strip():
            return {
                "success": False,
                "error": "Could not transcribe speech. Please speak clearly and try again.",
                "processing_time_ms": int((time.time() - start) * 1000),
            }

        # ── Step 2: LLM ──────────────────────────────────────────────────────
        try:
            self.logger.info("LLM: generating response ...")
            agent_response = await self.llm_agent.process_query(user_input, **kwargs)
            self.logger.info("LLM: '%s'", agent_response[:120])
        except Exception as exc:
            self.logger.exception("LLM failed: %s", exc)
            return {
                "success": False,
                "error": f"Language model error: {exc}",
                "processing_time_ms": int((time.time() - start) * 1000),
            }

        # ── Step 3: TTS ──────────────────────────────────────────────────────
        try:
            self.logger.info("TTS: synthesising speech ...")
            response_audio = await self.tts.synthesize(agent_response, **kwargs)
            self.logger.info("TTS: generated %d audio bytes.", len(response_audio))
        except Exception as exc:
            self.logger.warning(
                "TTS synthesis failed — returning silent WAV so transcript is still usable: %s", exc
            )
            response_audio = _silent_wav()

        processing_ms = int((time.time() - start) * 1000)
        self.logger.info("Pipeline complete in %dms.", processing_ms)

        return {
            "success": True,
            "transcript": {
                "user_input": user_input,
                "agent_response": agent_response,
            },
            "audio_bytes": response_audio,
            "processing_time_ms": processing_ms,
        }


# ──────────────────────────────────────────────────────────────────────────────
# Factory
# ──────────────────────────────────────────────────────────────────────────────

async def create_pipeline(
    stt_config: Dict[str, Any],
    llm_config: Dict[str, Any],
    tts_config: Dict[str, Any],
    enable_logging: bool = True,
) -> AudioSupportPipeline:
    """Convenience factory — creates and initialises the pipeline in one call."""
    config = PipelineConfig(
        stt_config=stt_config,
        llm_config=llm_config,
        tts_config=tts_config,
        enable_logging=enable_logging,
    )
    p = AudioSupportPipeline(config)
    await p.initialize()
    return p