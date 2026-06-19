"""
config.py — Centralized application configuration and thresholds.

All tunable parameters are defined here so they can be updated without
touching core business logic. Values can be overridden by environment variables.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ──────────────────────────────────────────────────
# API Credentials
# ──────────────────────────────────────────────────
GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "")

# ──────────────────────────────────────────────────
# LLM Model Names
# ──────────────────────────────────────────────────
GEMINI_CHAT_MODEL: str = "gemini-2.5-flash"        # Fast, cost-efficient generation
GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"  # State-of-the-art 768-dim embeddings

# ──────────────────────────────────────────────────
# Vector Database Settings
# ──────────────────────────────────────────────────
CHROMA_DB_DIR: str = os.environ.get("CHROMA_DB_DIR", "./chroma_db")
CHROMA_COLLECTION_NAME: str = "support_kb"

# ──────────────────────────────────────────────────
# Document Chunking Settings
# ──────────────────────────────────────────────────
CHUNK_SIZE: int = 500        # Characters per chunk
CHUNK_OVERLAP: int = 50      # Overlap between adjacent chunks

# ──────────────────────────────────────────────────
# Retrieval Settings
# ──────────────────────────────────────────────────
TOP_K_RESULTS: int = int(os.environ.get("TOP_K_RESULTS", 3))

# ──────────────────────────────────────────────────
# Escalation Thresholds (configurable)
# ──────────────────────────────────────────────────
CONFIDENCE_THRESHOLD: float = float(os.environ.get("CONFIDENCE_THRESHOLD", 0.40))
"""
Minimum cosine similarity score required for a retrieved chunk to be considered
relevant. If the best score falls below this threshold, the conversation is
escalated to a human agent.
"""

MAX_FRUSTRATION_TURNS: int = int(os.environ.get("MAX_FRUSTRATION_TURNS", 3))
"""
Number of consecutive turns where the user is classified as 'Frustrated User'
before an automatic escalation is triggered, regardless of retrieval confidence.
"""

# Keywords that always trigger escalation regardless of retrieval confidence
SENSITIVE_ESCALATION_KEYWORDS: list[str] = [
    "refund", "chargeback", "legal", "lawyer", "sue", "lawsuit",
    "fraud", "stolen", "unauthorized charge", "data breach",
    "delete my account", "cancel my account", "file a complaint",
    "regulatory", "gdpr request", "duplicate charge", "overcharged",
]

# ──────────────────────────────────────────────────
# Knowledge Base Directory
# ──────────────────────────────────────────────────
DATA_DIR: str = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")

# ──────────────────────────────────────────────────
# Persona Labels
# ──────────────────────────────────────────────────
PERSONA_TECHNICAL = "Technical Expert"
PERSONA_FRUSTRATED = "Frustrated User"
PERSONA_EXECUTIVE = "Business Executive"

VALID_PERSONAS: list[str] = [
    PERSONA_TECHNICAL,
    PERSONA_FRUSTRATED,
    PERSONA_EXECUTIVE,
]

# ──────────────────────────────────────────────────
# UI Settings
# ──────────────────────────────────────────────────
APP_TITLE: str = "Persona-Adaptive Customer Support Agent"
APP_ICON: str = "🤖"
MAX_HISTORY_DISPLAY: int = 20      # Max chat messages shown in UI history
