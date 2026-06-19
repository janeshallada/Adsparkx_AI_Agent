"""
app.py — Persona-Adaptive Customer Support Agent: Streamlit Web UI.

Entry point for the full-stack chatbot application. Combines:
  - Persona Classifier (src/classifier.py)
  - RAG Pipeline (src/rag_pipeline.py)
  - Adaptive Generator (src/generator.py)
  - Escalation Engine (src/escalator.py)

Interface displays:
  - User message
  - Detected persona (with confidence badge)
  - Retrieved source documents
  - Adaptive AI response
  - Escalation status & handoff JSON (when triggered)

Run with:
  streamlit run app.py
"""


import logging
import time
import streamlit as st
from datetime import datetime

# ── Project imports ───────────────────────────────────────────────────────────
from src.config import (
    APP_TITLE,
    APP_ICON,
    PERSONA_TECHNICAL,
    PERSONA_FRUSTRATED,
    PERSONA_EXECUTIVE,
    CONFIDENCE_THRESHOLD,
    MAX_FRUSTRATION_TURNS,
)
from src.classifier import classify_customer_persona
from src.rag_pipeline import LocalRAGPipeline
from src.generator import generate_adaptive_response
from src.escalator import (
    check_escalation,
    generate_handoff_summary,
    format_handoff_for_display,
)

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
# Page Configuration
# ══════════════════════════════════════════════════════════════════════════════

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ══════════════════════════════════════════════════════════════════════════════
# Custom CSS
# ══════════════════════════════════════════════════════════════════════════════

st.markdown("""
<style>
/* ── Global ── */
.main { padding-top: 1rem; }

/* ── Persona badges ── */
.persona-badge {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 12px;
    font-size: 0.78rem;
    font-weight: 600;
    margin: 2px 0;
}
.persona-tech    { background: #dbeafe; color: #1d4ed8; border: 1px solid #93c5fd; }
.persona-frust   { background: #fee2e2; color: #b91c1c; border: 1px solid #fca5a5; }
.persona-exec    { background: #d1fae5; color: #065f46; border: 1px solid #6ee7b7; }

/* ── Confidence bar ── */
.conf-bar-container {
    background: #e5e7eb;
    border-radius: 6px;
    height: 8px;
    margin: 4px 0 8px 0;
    overflow: hidden;
}
.conf-bar-fill {
    height: 100%;
    border-radius: 6px;
    background: linear-gradient(90deg, #3b82f6, #2563eb);
}

/* ── Source chips ── */
.source-chip {
    display: inline-block;
    background: #f3f4f6;
    border: 1px solid #d1d5db;
    border-radius: 8px;
    padding: 2px 8px;
    font-size: 0.72rem;
    color: #374151;
    margin: 2px 3px 2px 0;
}

/* ── Escalation alert ── */
.escalation-alert {
    background: #fff7ed;
    border: 1px solid #fed7aa;
    border-left: 4px solid #f97316;
    border-radius: 6px;
    padding: 12px 16px;
    margin: 8px 0;
}

/* ── Chat messages ── */
.user-message {
    background: #eff6ff;
    border: 1px solid #bfdbfe;
    border-radius: 12px 12px 2px 12px;
    padding: 10px 14px;
    margin: 6px 0;
    max-width: 85%;
    margin-left: auto;
}
.assistant-message {
    background: #f9fafb;
    border: 1px solid #e5e7eb;
    border-radius: 2px 12px 12px 12px;
    padding: 10px 14px;
    margin: 6px 0;
    max-width: 92%;
}

/* ── Metric cards ── */
.metric-card {
    background: white;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    padding: 12px;
    text-align: center;
}
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# Session State Initialization
# ══════════════════════════════════════════════════════════════════════════════

def init_session_state() -> None:
    """Initialize all Streamlit session state variables."""
    defaults = {
        "messages": [],              # Full conversation history [{role, content}]
        "chat_display": [],          # Rich display records for the UI
        "rag_pipeline": None,        # Singleton RAG pipeline instance
        "kb_loaded": False,          # Whether knowledge base has been indexed
        "kb_summary": {},            # {filename: chunk_count}
        "frustration_count": 0,      # Consecutive frustrated turns counter
        "total_queries": 0,          # Session query counter
        "escalation_count": 0,       # Session escalation counter
        "current_persona": None,     # Last detected persona
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


# ══════════════════════════════════════════════════════════════════════════════
# RAG Pipeline Initialization
# ══════════════════════════════════════════════════════════════════════════════

@st.cache_resource(show_spinner=False)
def load_rag_pipeline() -> LocalRAGPipeline:
    """
    Initializes and returns a singleton RAG pipeline.
    @st.cache_resource ensures this runs only once per server session,
    preventing redundant re-indexing on UI interactions.
    """
    return LocalRAGPipeline()


def ensure_knowledge_base_loaded(pipeline: LocalRAGPipeline) -> dict:
    """
    Ensures knowledge base documents are indexed. Uses ChromaDB persistence
    so documents are not re-embedded on every page refresh.
    """
    if not st.session_state.kb_loaded:
        with st.spinner("📚 Indexing knowledge base documents..."):
            summary = pipeline.ingest_all_documents()
            st.session_state.kb_summary = summary
            st.session_state.kb_loaded = True
        logger.info(f"Knowledge base loaded: {summary}")
    return st.session_state.kb_summary



PERSONA_CSS_MAP = {
    PERSONA_TECHNICAL: ("persona-tech", "🔧"),
    PERSONA_FRUSTRATED: ("persona-frust", "😟"),
    PERSONA_EXECUTIVE: ("persona-exec", "💼"),
}

PERSONA_EMOJIS = {
    PERSONA_TECHNICAL: "🔧",
    PERSONA_FRUSTRATED: "😟",
    PERSONA_EXECUTIVE: "💼",
}


def persona_badge_html(persona: str) -> str:
    css_class, emoji = PERSONA_CSS_MAP.get(persona, ("persona-frust", "❓"))
    return f'<span class="persona-badge {css_class}">{emoji} {persona}</span>'


# ══════════════════════════════════════════════════════════════════════════════
# Core Query Processing
# ══════════════════════════════════════════════════════════════════════════════

def process_user_query(user_input: str, pipeline: LocalRAGPipeline) -> dict:
    """
    Full pipeline orchestration for a single user turn:
      1. Persona Classification
      2. RAG Retrieval
      3. Escalation Check
      4. Response Generation (or Handoff)

    Args:
        user_input: Raw user message string.
        pipeline:   Initialized RAG pipeline.

    Returns:
        A rich result dictionary containing all metadata for display.
    """
    result = {
        "user_input": user_input,
        "persona": None,
        "persona_confidence": 0.0,
        "persona_reasoning": "",
        "persona_sentiment": "neutral",
        "context_chunks": [],
        "response": "",
        "escalated": False,
        "escalation_reason": "",
        "escalation_trigger": "",
        "handoff_json": None,
        "timestamp": datetime.now().strftime("%H:%M:%S"),
        "processing_time_ms": 0,
    }

    start_time = time.time()

    # ── Step 1: Persona Classification ───────────────────────────────────────
    with st.spinner("🔍 Detecting customer persona..."):
        classification = classify_customer_persona(user_input)
        result["persona"] = classification["persona"]
        result["persona_confidence"] = classification["confidence"]
        result["persona_reasoning"] = classification["reasoning"]
        result["persona_sentiment"] = classification.get("sentiment", "neutral")

    # Update frustration counter for escalation tracking
    if result["persona"] == PERSONA_FRUSTRATED:
        st.session_state.frustration_count += 1
    else:
        st.session_state.frustration_count = 0

    st.session_state.current_persona = result["persona"]

    # ── Step 2: RAG Retrieval ─────────────────────────────────────────────────
    with st.spinner("📖 Searching knowledge base..."):
        context_chunks = pipeline.retrieve_context(user_input, top_k=3)
        result["context_chunks"] = context_chunks

    # ── Step 3: Escalation Check ──────────────────────────────────────────────
    escalation_decision = check_escalation(
        user_query=user_input,
        persona=result["persona"],
        context_chunks=context_chunks,
        conversation_history=st.session_state.messages,
        frustration_turn_count=st.session_state.frustration_count,
    )

    result["escalated"] = escalation_decision.should_escalate
    result["escalation_reason"] = escalation_decision.reason
    result["escalation_trigger"] = escalation_decision.trigger_type

    if escalation_decision.should_escalate:
        # ── Escalation Path ───────────────────────────────────────────────────
        st.session_state.escalation_count += 1

        # Generate empathetic escalation message
        result["response"] = (
            "I sincerely apologize, but I need to connect you with a specialist "
            "who can give your issue the dedicated attention it deserves. "
            "A member of our team will be in touch with you shortly.\n\n"
            f"*Escalation reason: {escalation_decision.reason}*"
        )

        # Generate structured handoff summary
        handoff = generate_handoff_summary(
            user_query=user_input,
            persona=result["persona"],
            context_chunks=context_chunks,
            conversation_history=st.session_state.messages,
            escalation_reason=escalation_decision.reason,
            trigger_type=escalation_decision.trigger_type,
        )
        result["handoff_json"] = handoff

    else:
        # ── AI Response Path ──────────────────────────────────────────────────
        with st.spinner("✍️ Generating adaptive response..."):
            try:
                response_text = generate_adaptive_response(
                    user_query=user_input,
                    persona=result["persona"],
                    context_chunks=context_chunks,
                    conversation_history=st.session_state.messages,
                )
                result["response"] = response_text
            except Exception as exc:
                logger.error(f"Response generation failed: {exc}")
                result["response"] = (
                    "I apologize, but I encountered an issue generating a response. "
                    "Please try again or contact our support team directly."
                )

    result["processing_time_ms"] = int((time.time() - start_time) * 1000)

    # Update conversation history for multi-turn context
    st.session_state.messages.append({"role": "user", "content": user_input})
    st.session_state.messages.append({
        "role": "assistant",
        "content": result["response"],
    })
    st.session_state.total_queries += 1

    return result


# ══════════════════════════════════════════════════════════════════════════════
# UI Rendering Functions
# ══════════════════════════════════════════════════════════════════════════════

def render_sidebar(pipeline: LocalRAGPipeline) -> None:
    """Renders the sidebar with system status and configuration info."""
    with st.sidebar:
        st.image("https://via.placeholder.com/200x60/2563eb/ffffff?text=Acme+SaaS", width=200)
        st.markdown("---")

        # ── Knowledge Base Status ─────────────────────────────────────────────
        st.markdown("### 📚 Knowledge Base")
        kb_summary = st.session_state.kb_summary
        total_chunks = pipeline.get_total_chunk_count()

        if kb_summary:
            st.success(f"✅ {len(kb_summary)} documents indexed")
            st.caption(f"Total vector chunks: **{total_chunks}**")

            with st.expander("📄 View Documents", expanded=False):
                for doc_name, chunk_count in kb_summary.items():
                    st.markdown(f"- `{doc_name}` → {chunk_count} chunks")
        else:
            st.warning("⏳ Knowledge base not yet loaded")

        st.markdown("---")

        # ── Session Statistics ────────────────────────────────────────────────
        st.markdown("### 📊 Session Stats")
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Queries", st.session_state.total_queries)
        with col2:
            st.metric("Escalations", st.session_state.escalation_count)

        if st.session_state.current_persona:
            st.markdown("**Last Detected Persona:**")
            css, emoji = PERSONA_CSS_MAP.get(
                st.session_state.current_persona, ("persona-frust", "❓")
            )
            st.markdown(
                f'<span class="persona-badge {css}">'
                f'{emoji} {st.session_state.current_persona}</span>',
                unsafe_allow_html=True,
            )

        st.markdown("---")

        # ── Configuration ─────────────────────────────────────────────────────
        st.markdown("### ⚙️ Configuration")
        st.caption(f"Confidence threshold: **{CONFIDENCE_THRESHOLD}**")
        st.caption(f"Max frustration turns: **{MAX_FRUSTRATION_TURNS}**")
        st.caption(f"Top-K retrieval: **3**")

        st.markdown("---")

        # ── Example Queries ───────────────────────────────────────────────────
        st.markdown("### 💬 Example Queries")
        examples = [
            "Where is the guide to clear cookies? It's been an hour and nothing is loading!",
            "What are the header parameter requirements for bearer token auth?",
            "Our operational uptime is decreasing. We need a timeline for resolution.",
            "I'm experiencing an issue with your database integration causing errors.",
            "My billing has duplicate charges. I demand an immediate refund!",
        ]
        for ex in examples:
            if st.button(ex[:55] + ("..." if len(ex) > 55 else ""), use_container_width=True):
                st.session_state["pending_input"] = ex

        st.markdown("---")

        # ── Reset ─────────────────────────────────────────────────────────────
        if st.button("🗑️ Clear Conversation", use_container_width=True, type="secondary"):
            st.session_state.messages = []
            st.session_state.chat_display = []
            st.session_state.frustration_count = 0
            st.session_state.total_queries = 0
            st.session_state.escalation_count = 0
            st.session_state.current_persona = None
            st.rerun()

        if st.button("🔄 Re-index Knowledge Base", use_container_width=True):
            pipeline.reset_collection()
            st.session_state.kb_loaded = False
            st.session_state.kb_summary = {}
            st.rerun()


def render_chat_turn(turn_data: dict) -> None:
    """Renders a single complete chat turn with all metadata."""

    # ── User Message ──────────────────────────────────────────────────────────
    with st.chat_message("user"):
        st.markdown(turn_data["user_input"])

    # ── Assistant Response ────────────────────────────────────────────────────
    with st.chat_message("assistant"):

        # Persona detection display
        persona = turn_data.get("persona")
        confidence = turn_data.get("persona_confidence", 0.0)
        sentiment = turn_data.get("persona_sentiment", "neutral")

        if persona:
            st.markdown(
                f"**Detected Persona:** {persona_badge_html(persona)}",
                unsafe_allow_html=True,
            )
            conf_pct = int(confidence * 100)
            st.markdown(
                f'<div class="conf-bar-container">'
                f'<div class="conf-bar-fill" style="width:{conf_pct}%"></div>'
                f'</div>'
                f'<small style="color:#6b7280;">Confidence: {conf_pct}% | '
                f'Sentiment: {sentiment}</small>',
                unsafe_allow_html=True,
            )

        # Retrieved sources
        chunks = turn_data.get("context_chunks", [])
        if chunks:
            source_labels = []
            seen = set()
            for c in chunks:
                label = f"{c['source']} (score: {c['score']:.2f})"
                if label not in seen:
                    source_labels.append(label)
                    seen.add(label)
            sources_html = "".join(
                f'<span class="source-chip">📄 {s}</span>'
                for s in source_labels
            )
            st.markdown(
                f"**Retrieved Sources:** {sources_html}",
                unsafe_allow_html=True,
            )

        # Escalation alert
        if turn_data.get("escalated"):
            st.markdown(
                f'<div class="escalation-alert">'
                f'<strong>🚨 Escalated to Human Agent</strong><br>'
                f'<small>Trigger: {turn_data.get("escalation_trigger", "N/A")} — '
                f'{turn_data.get("escalation_reason", "")[:120]}...</small>'
                f'</div>',
                unsafe_allow_html=True,
            )

        # Main response
        st.markdown("---")
        st.markdown(turn_data.get("response", ""))

        # Handoff JSON expander
        if turn_data.get("handoff_json"):
            with st.expander("📋 Human Handoff Summary (JSON)", expanded=True):
                st.code(
                    format_handoff_for_display(turn_data["handoff_json"]),
                    language="json",
                )

        # Metadata footer
        st.caption(
            f"⏱️ {turn_data.get('processing_time_ms', 0)}ms | "
            f"🕐 {turn_data.get('timestamp', '')}"
        )


# ══════════════════════════════════════════════════════════════════════════════
# Main Application
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    """Main Streamlit application entry point."""
    init_session_state()

    # ── Initialize Pipeline ───────────────────────────────────────────────────
    pipeline = load_rag_pipeline()
    st.write("Chunk Count:", pipeline.get_total_chunk_count())
    if st.button("Force Ingest"):
        summary = pipeline.ingest_all_documents()
        st.write(summary)
    st.session_state.rag_pipeline = pipeline
    ensure_knowledge_base_loaded(pipeline)

    # ── Sidebar ───────────────────────────────────────────────────────────────
    render_sidebar(pipeline)

    # ── Header ────────────────────────────────────────────────────────────────
    st.markdown(f"# {APP_ICON} {APP_TITLE}")
    st.markdown(
        "_Powered by **Google Gemini** · **ChromaDB RAG** · **Adaptive Persona Engine**_"
    )
    st.markdown("---")

    # ── Chat History ──────────────────────────────────────────────────────────
    if not st.session_state.chat_display:
        st.info(
            "👋 **Welcome!** I'm your Acme SaaS support agent. "
            "I automatically adapt my responses based on how you communicate. "
            "Ask me about password resets, API issues, billing, or any other support topic!"
        )
    else:
        for turn_data in st.session_state.chat_display:
            render_chat_turn(turn_data)

    # ── Handle sidebar example button clicks ──────────────────────────────────
    if "pending_input" in st.session_state and st.session_state["pending_input"]:
        pending = st.session_state.pop("pending_input")
        result = process_user_query(pending, pipeline)
        st.session_state.chat_display.append(result)
        st.rerun()

    # ── Chat Input ────────────────────────────────────────────────────────────
    user_input = st.chat_input(
        "Type your support question here...",
        key="chat_input",
    )

    if user_input and user_input.strip():
        result = process_user_query(user_input.strip(), pipeline)
        st.session_state.chat_display.append(result)
        st.rerun()


if __name__ == "__main__":
    main()
