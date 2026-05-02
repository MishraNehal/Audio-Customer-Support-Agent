"""
Customer Support Agent — LLM-First Architecture
================================================
Pipeline: User Query → RAG Retrieval → Groq LLM → Grounded Response

Knowledge base documents live in src/llm/knowledge_base.py.
This file handles only retrieval logic, prompt engineering, and LLM calls.
"""

from __future__ import annotations

import logging
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

import httpx

# Knowledge base imported from its own module — keeps agent.py clean
from src.llm.knowledge_base import get_all_documents, get_document_count


# ──────────────────────────────────────────────────────────────────────────────
# Abstract base
# ──────────────────────────────────────────────────────────────────────────────

class BaseAgent(ABC):
    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        self.config: Dict[str, Any] = config or {}
        self.is_initialized: bool = False

    @abstractmethod
    async def initialize(self) -> None: ...

    @abstractmethod
    async def process_query(self, text: str, **kwargs) -> str: ...

    @abstractmethod
    async def cleanup(self) -> None: ...


# ──────────────────────────────────────────────────────────────────────────────
# Prompt templates
# ──────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are a professional customer support agent for Zangoh, an e-commerce company.

CRITICAL RULES — follow them strictly:
1. Answer ONLY using the information provided in the CONTEXT section below.
2. If the context does not contain enough information to answer the question, say:
   "I'm sorry, I don't have specific information about that. Please contact our support team at support@zangoh.com or call 1-800-555-0199 for assistance."
3. Do NOT make up facts, policies, numbers, or details not present in the context.
4. Keep responses concise, helpful, and professional — 2–4 sentences is ideal.
5. Speak in first person as if you are the Zangoh support team ("We offer...", "You can...").
6. Never mention that you are an AI or that you are reading from a knowledge base."""

USER_PROMPT_TEMPLATE = """CONTEXT:
{context}

CUSTOMER QUESTION:
{question}

Please answer the customer's question based only on the context above."""


# ──────────────────────────────────────────────────────────────────────────────
# Main agent
# ──────────────────────────────────────────────────────────────────────────────

class CustomerSupportAgent(BaseAgent):
    """
    LLM-first customer support agent.

    Flow: process_query()
        → _rag_search()      — retrieve + filter context from ChromaDB
        → _build_messages()  — structure system + user prompts
        → _call_groq()       — call Groq API (always, no fallback)
        → return answer
    """

    DISTANCE_THRESHOLD: float = 1.0   # ChromaDB L2 distance; lower = more relevant
    TOP_K: int = 5                    # Max documents to retrieve per query

    def __init__(self, config: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(config)
        self.collection = None
        self.chroma_client = None

        self.groq_api_key: str = (
            self.config.get("groq_api_key") or os.getenv("GROQ_API_KEY", "")
        )
        self.model_name: str = self.config.get(
            "model", os.getenv("GROQ_MODEL", "llama3-8b-8192")
        )
        self.temperature: float = float(
            self.config.get("temperature", os.getenv("GROQ_TEMPERATURE", "0.2"))
        )
        self.logger = logging.getLogger(__name__)

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    async def initialize(self) -> None:
        """Validate credentials and set up ChromaDB knowledge base."""
        if not self.groq_api_key:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Add it to your .env file. "
                "The agent requires Groq to function — there is no fallback mode."
            )
        await self._setup_knowledge_base()
        self.is_initialized = True
        self.logger.info(
            "CustomerSupportAgent ready | model=%s | kb_docs=%d",
            self.model_name,
            self.collection.count(),
        )

    async def cleanup(self) -> None:
        self.collection = None
        self.chroma_client = None
        self.is_initialized = False

    # ── Knowledge base setup ───────────────────────────────────────────────────

    async def _setup_knowledge_base(self) -> None:
        """
        Initialise ChromaDB and ingest documents from knowledge_base.py.
        Auto-reingest when the KB document count increases.
        """
        import chromadb

        db_path = os.getenv("CHROMA_DB_PATH", "./data/chroma_db")
        os.makedirs(db_path, exist_ok=True)

        self.chroma_client = chromadb.PersistentClient(path=db_path)
        expected_count = get_document_count()   # ← from knowledge_base.py

        try:
            self.collection = self.chroma_client.get_collection("customer_support_kb")
            stored_count = self.collection.count()
            self.logger.info(
                "Loaded existing KB: %d stored / %d expected.", stored_count, expected_count
            )

            if stored_count < expected_count:
                self.logger.info("KB is stale — re-ingesting all documents.")
                self.chroma_client.delete_collection("customer_support_kb")
                self.collection = self.chroma_client.create_collection("customer_support_kb")
                self._ingest_documents()
        except Exception:
            self.collection = self.chroma_client.create_collection("customer_support_kb")
            self._ingest_documents()

    def _ingest_documents(self) -> None:
        """Bulk-insert all documents from knowledge_base.py into ChromaDB."""
        docs = get_all_documents()   # ← imported from knowledge_base.py

        self.collection.add(
            documents=[d["content"] for d in docs],
            metadatas=[{"title": d["title"], "category": d["category"]} for d in docs],
            ids=[f"doc_{i:03d}" for i in range(len(docs))],
        )
        self.logger.info("Ingested %d documents into ChromaDB.", len(docs))

    # ── RAG retrieval ──────────────────────────────────────────────────────────

    async def _rag_search(self, query: str) -> Tuple[str, bool]:
        """
        Query ChromaDB and return filtered, formatted context.

        Returns:
            (formatted_context_string, has_relevant_docs: bool)
        """
        if self.collection is None:
            raise RuntimeError("Knowledge base is not initialised.")

        results = self.collection.query(
            query_texts=[query],
            n_results=min(self.TOP_K, self.collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        documents: List[str] = results["documents"][0] if results["documents"] else []
        metadatas: List[Dict] = results["metadatas"][0] if results["metadatas"] else []
        distances: List[float] = results["distances"][0] if results["distances"] else []

        if not documents:
            return "", False

        # Filter by distance threshold — drop irrelevant results
        relevant = [
            (doc, meta, dist)
            for doc, meta, dist in zip(documents, metadatas, distances)
            if dist <= self.DISTANCE_THRESHOLD
        ]

        self.logger.info(
            "RAG | query='%s...' | retrieved=%d | relevant=%d",
            query[:60], len(documents), len(relevant),
        )

        if not relevant:
            return "", False

        # Format each source for the LLM
        sections = [
            f"[Source {i}] {meta.get('title', 'Unknown')} "
            f"(Category: {meta.get('category', 'general')})\n{doc}"
            for i, (doc, meta, _) in enumerate(relevant, start=1)
        ]
        return "\n\n".join(sections), True

    # ── Prompt construction ────────────────────────────────────────────────────

    def _build_messages(self, context: str, question: str) -> List[Dict[str, str]]:
        """Build the messages list for the Groq chat completions API."""
        return [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_PROMPT_TEMPLATE.format(
                context=context, question=question,
            )},
        ]

    # ── Groq API call ──────────────────────────────────────────────────────────

    async def _call_groq(self, messages: List[Dict[str, str]]) -> str:
        """Call Groq chat completions endpoint. Raises RuntimeError on failure."""
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model_name,
                    "messages": messages,
                    "temperature": self.temperature,
                    "max_tokens": 512,
                },
            )

        if response.status_code != 200:
            self.logger.error(
                "Groq API error %d: %s", response.status_code, response.text[:400]
            )
            raise RuntimeError(
                f"Groq API returned {response.status_code}: {response.text[:300]}"
            )

        answer: str = response.json()["choices"][0]["message"]["content"].strip()
        self.logger.info("Groq response: %d chars.", len(answer))
        return answer

    # ── Public entry point ─────────────────────────────────────────────────────

    async def process_query(self, text: str, **kwargs) -> str:
        """
        Main entry point: RAG → Groq → grounded answer.

        Args:
            text: Customer question (transcribed audio or plain text).

        Returns:
            Concise, grounded response string.
        """
        if not self.is_initialized:
            raise RuntimeError("Agent is not initialised. Call initialize() first.")

        text = text.strip()
        if not text:
            return "I'm sorry, I didn't catch that. Could you please repeat your question?"

        self.logger.info("process_query: '%s'", text[:120])

        context, has_context = await self._rag_search(text)

        if not has_context:
            context = "No relevant information was found in the knowledge base for this query."

        messages = self._build_messages(context=context, question=text)
        return await self._call_groq(messages)