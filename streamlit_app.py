"""
Zangoh Audio Support Agent — Streamlit UI v2.1
================================================
Fixes:
 - Audio upload result now persists correctly in UI
 - New-file guard prevents file_uploader rerun from wiping audio_result
 - Audio preview format auto-detected from filename
 - No unnecessary rerun after audio processing
 - Sidebar toggle NOT added
"""

import base64
import io
import wave
from datetime import datetime
from typing import Any, Dict, Optional

import numpy as np
import requests
import streamlit as st


# ──────────────────────────────────────────────────────────────────────────────
# Optional: microphone recording
# ──────────────────────────────────────────────────────────────────────────────
try:
    import sounddevice as sd
    AUDIO_RECORDING_AVAILABLE = True
except ImportError:
    AUDIO_RECORDING_AVAILABLE = False


# ──────────────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────────────
DEFAULT_SERVER_URL = "http://localhost:8000"
AUDIO_SAMPLE_RATE  = 16_000
AUDIO_CHANNELS     = 1
RECORD_SECONDS     = 8

QUICK_QUESTIONS = [
    "What is your return policy?",
    "How long does shipping take?",
    "Do you ship internationally?",
    "What payment methods do you accept?",
    "How do I track my order?",
    "Can I cancel my order?",
    "What warranty do you offer?",
    "How do loyalty points work?",
]


# ──────────────────────────────────────────────────────────────────────────────
# Page config (must be first Streamlit call)
# ──────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Zangoh Support Agent",
    page_icon="🎧",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ──────────────────────────────────────────────────────────────────────────────
# Custom CSS
# ──────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* ── Chat bubbles ── */
.bubble-user {
    background: #2563eb;
    color: #ffffff;
    padding: 10px 16px;
    border-radius: 18px 18px 4px 18px;
    margin: 4px 0 4px 20%;
    text-align: right;
    font-size: 0.95rem;
    line-height: 1.5;
}
.bubble-agent {
    background: #1e293b;
    color: #e2e8f0;
    padding: 10px 16px;
    border-radius: 18px 18px 18px 4px;
    margin: 4px 20% 4px 0;
    font-size: 0.95rem;
    line-height: 1.5;
    border-left: 3px solid #2563eb;
}
.msg-meta {
    font-size: 0.72rem;
    color: #64748b;
    margin: 2px 4px 8px 4px;
}

/* ── Status badges ── */
.badge-ok   { background:#16a34a; color:#fff; padding:2px 10px; border-radius:12px; font-size:0.8rem; }
.badge-fail { background:#dc2626; color:#fff; padding:2px 10px; border-radius:12px; font-size:0.8rem; }
.badge-warn { background:#d97706; color:#fff; padding:2px 10px; border-radius:12px; font-size:0.8rem; }

/* ── Stat cards ── */
.stat-card {
    background:#1e293b;
    border-radius:10px;
    padding:14px 18px;
    text-align:center;
    border:1px solid #334155;
}
.stat-value { font-size:1.6rem; font-weight:700; color:#60a5fa; }
.stat-label { font-size:0.78rem; color:#94a3b8; margin-top:2px; }

/* ── KB table ── */
.kb-row {
    background:#1e293b;
    border-radius:8px;
    padding:10px 14px;
    margin-bottom:6px;
    border-left:3px solid #2563eb;
}
.kb-title { font-weight:600; color:#e2e8f0; }
.kb-cat   { font-size:0.75rem; color:#60a5fa; text-transform:uppercase; letter-spacing:.05em; }
.kb-preview { font-size:0.82rem; color:#94a3b8; margin-top:4px; }

/* ── Hide Streamlit chrome ── */
#MainMenu, footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────────────────────────────────────
# Session state initialisation
# ──────────────────────────────────────────────────────────────────────────────
def _init_state():
    defaults = {
        "server_url":       DEFAULT_SERVER_URL,
        "chat_history":     [],
        "audio_bytes":      None,
        "audio_result":     None,
        "health_cache":     None,
        "last_upload_name": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()


# ──────────────────────────────────────────────────────────────────────────────
# API helpers
# ──────────────────────────────────────────────────────────────────────────────
def _server() -> str:
    return st.session_state.server_url.rstrip("/")


def api_health() -> Dict[str, Any]:
    try:
        r = requests.get(f"{_server()}/health", timeout=5)
        if r.ok:
            return {"online": True, **r.json()}
        return {"online": False, "error": f"HTTP {r.status_code}"}
    except Exception as e:
        return {"online": False, "error": str(e)}


def api_text(text: str) -> Dict[str, Any]:
    try:
        r = requests.post(
            f"{_server()}/chat/text",
            json={"text": text, "parameters": {}},
            timeout=40,
        )
        if r.ok:
            return {"success": True, "data": r.json()}
        return {"success": False, "error": f"HTTP {r.status_code}: {r.text[:200]}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def api_audio(audio_bytes: bytes) -> Dict[str, Any]:
    try:
        r = requests.post(
            f"{_server()}/chat/audio",
            files={"audio": ("audio.wav", audio_bytes, "audio/wav")},
            timeout=90,
        )
        if r.ok:
            return {"success": True, "data": r.json()}
        return {"success": False, "error": f"HTTP {r.status_code}: {r.text[:200]}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def record_mic() -> Optional[bytes]:
    if not AUDIO_RECORDING_AVAILABLE:
        return None
    audio_np = sd.rec(
        int(RECORD_SECONDS * AUDIO_SAMPLE_RATE),
        samplerate=AUDIO_SAMPLE_RATE,
        channels=AUDIO_CHANNELS,
        dtype=np.float32,
    )
    sd.wait()
    pcm = (audio_np * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(AUDIO_CHANNELS)
        wf.setsampwidth(2)
        wf.setframerate(AUDIO_SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def _ts() -> str:
    return datetime.now().strftime("%H:%M")


def _push_message(role: str, text: str, ms: int = 0):
    st.session_state.chat_history.append(
        {"role": role, "text": text, "ts": _ts(), "ms": ms}
    )


def _render_chat():
    if not st.session_state.chat_history:
        st.markdown(
            "<p style='color:#475569; text-align:center; padding:30px 0;'>"
            "👋 Ask a question below to get started.</p>",
            unsafe_allow_html=True,
        )
        return

    for msg in st.session_state.chat_history:
        if msg["role"] == "user":
            st.markdown(
                f"<div class='bubble-user'>{msg['text']}</div>"
                f"<div class='msg-meta' style='text-align:right'>You · {msg['ts']}</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"<div class='bubble-agent'>{msg['text']}</div>"
                f"<div class='msg-meta'>🤖 Agent · {msg['ts']}"
                + (f" · {msg['ms']} ms" if msg["ms"] else "") + "</div>",
                unsafe_allow_html=True,
            )


# ──────────────────────────────────────────────────────────────────────────────
# Sidebar
# ──────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🎧 Zangoh Support")
    st.markdown("---")

    st.markdown("### ⚙️ Server")
    new_url = st.text_input("API URL", value=st.session_state.server_url, label_visibility="collapsed")
    if new_url != st.session_state.server_url:
        st.session_state.server_url = new_url
        st.session_state.health_cache = None

    if st.button("🔄 Check Status", use_container_width=True):
        st.session_state.health_cache = api_health()

    if st.session_state.health_cache:
        h = st.session_state.health_cache
        if h.get("online") and h.get("status") == "healthy":
            st.markdown("<span class='badge-ok'>● Online</span>", unsafe_allow_html=True)
        elif h.get("online"):
            st.markdown("<span class='badge-warn'>● Degraded</span>", unsafe_allow_html=True)
        else:
            st.markdown(
                f"<span class='badge-fail'>● Offline</span> <br/>"
                f"<small style='color:#94a3b8'>{h.get('error','')[:60]}</small>",
                unsafe_allow_html=True,
            )

    st.markdown("---")

    st.markdown("### ⚡ Quick Questions")
    for q in QUICK_QUESTIONS:
        if st.button(q, use_container_width=True, key=f"quick_{q[:20]}"):
            _push_message("user", q)
            with st.spinner("Thinking..."):
                result = api_text(q)
            if result["success"]:
                d = result["data"]
                _push_message("agent", d["response_text"], ms=d.get("processing_time_ms", 0))
            else:
                _push_message("agent", f"⚠️ Error: {result['error']}")
            st.rerun()

    st.markdown("---")

    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.chat_history = []
        st.session_state.audio_result = None
        st.session_state.audio_bytes = None
        st.session_state.last_upload_name = None
        st.rerun()


# ──────────────────────────────────────────────────────────────────────────────
# Main content — tabs
# ──────────────────────────────────────────────────────────────────────────────
tab_chat, tab_audio, tab_health, tab_kb = st.tabs([
    "💬 Text Chat", "🎤 Audio Chat", "🩺 Health Monitor", "📚 Knowledge Base"
])


# ╔══════════════════════════════════════════════════════════════════════════════
# TAB 1 — TEXT CHAT
# ╚══════════════════════════════════════════════════════════════════════════════
with tab_chat:
    st.markdown("### 💬 Chat with the Support Agent")
    st.caption("Powered by Whisper STT → ChromaDB RAG → Groq LLM → Edge-TTS")

    chat_container = st.container(height=440)
    with chat_container:
        _render_chat()

    user_input = st.chat_input("Type your question here…")

    if user_input and user_input.strip():
        _push_message("user", user_input.strip())
        with st.spinner("Generating response…"):
            result = api_text(user_input.strip())
        if result["success"]:
            d = result["data"]
            _push_message("agent", d["response_text"], ms=d.get("processing_time_ms", 0))
        else:
            _push_message("agent", f"⚠️ Error: {result['error']}")
        st.rerun()


# ╔══════════════════════════════════════════════════════════════════════════════
# TAB 2 — AUDIO CHAT
# ╚══════════════════════════════════════════════════════════════════════════════
with tab_audio:
    st.markdown("### 🎤 Audio Pipeline")
    st.caption("Record or upload audio → Whisper STT → RAG → Groq → Edge-TTS response")

    col_left, col_right = st.columns([1, 1], gap="large")

    with col_left:
        st.markdown("#### 1️⃣ Provide Audio Input")

        if AUDIO_RECORDING_AVAILABLE:
            if st.button("🔴 Record Microphone", type="primary", use_container_width=True):
                with st.spinner(f"Recording {RECORD_SECONDS} seconds… speak now!"):
                    st.session_state.audio_bytes = record_mic()
                    st.session_state.audio_result = None
                    st.session_state.last_upload_name = None
                if st.session_state.audio_bytes:
                    st.success("✅ Recording captured!")
        else:
            st.info("Install `sounddevice` to enable microphone recording.")

        st.markdown("**— or upload a file —**")
        uploaded = st.file_uploader(
            "Audio file",
            type=["wav", "mp3", "ogg", "flac"],
            label_visibility="collapsed",
        )

        if uploaded is not None:
            if uploaded.name != st.session_state.last_upload_name:
                st.session_state.audio_bytes = uploaded.read()
                st.session_state.audio_result = None
                st.session_state.last_upload_name = uploaded.name
            st.success(f"✅ Loaded: {uploaded.name}")

        if st.session_state.audio_bytes:
            st.markdown("**Preview:**")
            _name = st.session_state.last_upload_name or "recording.wav"
            _ext = _name.rsplit(".", 1)[-1].lower()
            _fmt = {
                "wav": "audio/wav",
                "mp3": "audio/mp3",
                "ogg": "audio/ogg",
                "flac": "audio/flac",
            }.get(_ext, "audio/wav")
            st.audio(st.session_state.audio_bytes, format=_fmt)

            st.markdown("#### 2️⃣ Send to Agent")
            if st.button("🚀 Process Audio", type="primary", use_container_width=True):
                with st.spinner("Processing: STT → RAG → LLM → TTS…"):
                    result = api_audio(st.session_state.audio_bytes)

                st.session_state.audio_result = result

                if result["success"]:
                    transcript = result["data"].get("transcript", {})
                    user_q = transcript.get("user_input", "").strip()
                    agent_a = transcript.get("agent_response", "").strip()
                    ms = result["data"].get("processing_time_ms", 0)

                    if user_q:
                        _push_message("user", f"🎤 {user_q}")
                    if agent_a:
                        _push_message("agent", agent_a, ms=ms)
        else:
            st.markdown(
                "<p style='color:#64748b; margin-top:12px;'>☝️ Record or upload audio first.</p>",
                unsafe_allow_html=True,
            )

    with col_right:
        st.markdown("#### 📋 Results")

        res = st.session_state.audio_result
        if res is None:
            st.markdown(
                "<p style='color:#64748b;'>Results will appear here after processing.</p>",
                unsafe_allow_html=True,
            )
        elif not res["success"]:
            st.error(f"Pipeline failed: {res['error']}")
        else:
            data = res["data"]
            transcript = data.get("transcript", {})
            ms = data.get("processing_time_ms", 0)

            st.markdown("**🎙️ You said:**")
            st.markdown(
                f"<div class='bubble-user'>{transcript.get('user_input', '—')}</div>",
                unsafe_allow_html=True,
            )

            st.markdown("**🤖 Agent replied:**")
            st.markdown(
                f"<div class='bubble-agent'>{transcript.get('agent_response', '—')}</div>",
                unsafe_allow_html=True,
            )

            audio_b64 = data.get("audio_response")
            if audio_b64:
                st.markdown("**🔊 Audio Response:**")
                audio_bytes_resp = base64.b64decode(audio_b64)
                st.audio(audio_bytes_resp, format="audio/mp3")
                st.download_button(
                    "⬇️ Download Response Audio",
                    data=audio_bytes_resp,
                    file_name=f"response_{datetime.now().strftime('%H%M%S')}.mp3",
                    mime="audio/mpeg",
                    use_container_width=True,
                )

            st.markdown(
                f"<div class='msg-meta'>⏱️ Total pipeline time: {ms} ms</div>",
                unsafe_allow_html=True,
            )


# ╔══════════════════════════════════════════════════════════════════════════════
# TAB 3 — HEALTH MONITOR
# ╚══════════════════════════════════════════════════════════════════════════════
with tab_health:
    st.markdown("### 🩺 Component Health Monitor")

    col_refresh, col_auto = st.columns([1, 3])
    with col_refresh:
        if st.button("🔄 Refresh Now", use_container_width=True):
            st.session_state.health_cache = api_health()
    with col_auto:
        st.caption(f"Last checked: {_ts()}")

    health = st.session_state.health_cache or api_health()
    st.session_state.health_cache = health

    st.markdown("---")

    if not health.get("online"):
        st.error(f"❌ Server unreachable — {health.get('error', 'unknown error')}")
        st.markdown("""
        **Troubleshooting checklist:**
        1. Run `python -m src.api.server` in your project directory
        2. Verify the API URL in the sidebar matches your server
        3. Check terminal for startup errors (missing GROQ_API_KEY, port conflict)
        """)
    else:
        overall = health.get("status", "unknown")
        badge = (
            "<span class='badge-ok'>● Healthy</span>" if overall == "healthy"
            else "<span class='badge-warn'>● Degraded</span>" if overall == "degraded"
            else "<span class='badge-fail'>● Unhealthy</span>"
        )
        st.markdown(f"**Overall status:** {badge}", unsafe_allow_html=True)
        st.markdown(f"*{health.get('message', '')}*")
        st.markdown("---")

        components = health.get("components", {})
        component_labels = {
            "pipeline_initialized": ("🔧", "Pipeline"),
            "stt_ready":            ("🎙️", "Whisper STT"),
            "llm_ready":            ("🧠", "Groq LLM"),
            "tts_ready":            ("🔊", "Edge-TTS"),
        }

        cols = st.columns(4)
        for i, (key, (icon, label)) in enumerate(component_labels.items()):
            is_ok = components.get(key, False)
            status_html = (
                f"<span class='badge-ok'>Ready</span>" if is_ok
                else f"<span class='badge-fail'>Not Ready</span>"
            )
            with cols[i]:
                st.markdown(
                    f"<div class='stat-card'>"
                    f"<div style='font-size:1.8rem'>{icon}</div>"
                    f"<div class='stat-label'>{label}</div>"
                    f"<div style='margin-top:6px'>{status_html}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

        st.markdown("---")
        st.markdown("#### Pipeline Flow")
        st.markdown("""
        ```
        Audio Input  ──▶  Whisper STT  ──▶  ChromaDB RAG  ──▶  Groq LLM  ──▶  Edge-TTS  ──▶  Audio Response
             │                 │                  │                 │              │
           .wav            Transcript          Context          Grounded         .mp3
                                              (top-5 docs)       Answer
        ```
        """)


# ╔══════════════════════════════════════════════════════════════════════════════
# TAB 4 — KNOWLEDGE BASE EXPLORER
# ╚══════════════════════════════════════════════════════════════════════════════
with tab_kb:
    st.markdown("### 📚 Knowledge Base Explorer")
    st.caption("All documents currently loaded into ChromaDB. Edit `src/llm/knowledge_base.py` to add topics.")

    try:
        import sys, os
        sys.path.insert(0, os.path.abspath("."))
        from src.llm.knowledge_base import (
            get_all_documents, get_categories, get_document_count,
            get_documents_by_category,
        )

        docs       = get_all_documents()
        categories = get_categories()
        total      = get_document_count()

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(
                f"<div class='stat-card'><div class='stat-value'>{total}</div>"
                f"<div class='stat-label'>Total Documents</div></div>",
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown(
                f"<div class='stat-card'><div class='stat-value'>{len(categories)}</div>"
                f"<div class='stat-label'>Categories</div></div>",
                unsafe_allow_html=True,
            )
        with c3:
            avg_len = int(sum(len(d["content"]) for d in docs) / total) if total else 0
            st.markdown(
                f"<div class='stat-card'><div class='stat-value'>{avg_len}</div>"
                f"<div class='stat-label'>Avg Doc Length (chars)</div></div>",
                unsafe_allow_html=True,
            )

        st.markdown("---")

        all_cats = ["All"] + categories
        selected_cat = st.selectbox("Filter by category", all_cats)

        filtered = (
            docs if selected_cat == "All"
            else get_documents_by_category(selected_cat)
        )

        st.markdown(f"Showing **{len(filtered)}** document(s)")
        st.markdown("")

        for doc in filtered:
            preview = doc["content"][:160] + ("…" if len(doc["content"]) > 160 else "")
            st.markdown(
                f"<div class='kb-row'>"
                f"<div class='kb-title'>{doc['title']}</div>"
                f"<div class='kb-cat'>{doc['category']}</div>"
                f"<div class='kb-preview'>{preview}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )

    except ImportError as e:
        st.warning(
            f"Could not import knowledge_base.py directly ({e}). "
            "Make sure you are running Streamlit from the project root directory:\n\n"
            "```bash\nstreamlit run streamlit_app.py\n```"
        )
        st.info(
            "The Knowledge Base is still fully functional in the API — "
            "this tab just can't display it without the import."
        )