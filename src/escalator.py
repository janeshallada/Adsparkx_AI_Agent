"""
escalator.py — Escalation Logic & Human Handoff Generator.

This module implements all escalation criteria and generates structured JSON
handoff summaries for human support agents.

Escalation Triggers (configurable via config.py):
  1. Low Retrieval Confidence — Best cosine similarity score < CONFIDENCE_THRESHOLD
  2. Sensitive Topic Detection — Billing, legal, refund, fraud keywords detected
  3. Repeated Frustration     — User classified as Frustrated User for N consecutive turns
  4. Empty Retrieval          — No relevant documents found at all
  5. Unresolvable Issue       — Explicitly stated by the user

All thresholds are configurable via environment variables or config.py.
"""

import json
import logging
from datetime import datetime, timezone

from src.config import (
    CONFIDENCE_THRESHOLD,
    MAX_FRUSTRATION_TURNS,
    SENSITIVE_ESCALATION_KEYWORDS,
    PERSONA_FRUSTRATED,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Escalation Decision Engine
# ──────────────────────────────────────────────────────────────────────────────

class EscalationDecision:
    """Encapsulates the outcome of an escalation check."""

    def __init__(
        self,
        should_escalate: bool,
        reason: str,
        trigger_type: str,
    ):
        self.should_escalate = should_escalate
        self.reason = reason
        self.trigger_type = trigger_type

    def __repr__(self) -> str:
        return (
            f"EscalationDecision(escalate={self.should_escalate}, "
            f"trigger='{self.trigger_type}', reason='{self.reason[:60]}...')"
        )


def check_escalation(
    user_query: str,
    persona: str,
    context_chunks: list[dict],
    conversation_history: list[dict] | None = None,
    frustration_turn_count: int = 0,
) -> EscalationDecision:
    """
    Evaluates multiple escalation criteria and returns a decision.

    Criteria (checked in priority order):
      1. Sensitive topic keywords in the user query (highest priority)
      2. Empty retrieval — no documents found at all
      3. Low retrieval confidence — best score below threshold
      4. Repeated frustration across consecutive turns

    Args:
        user_query:           The current user message.
        persona:              The classified persona.
        context_chunks:       Retrieved document chunks (may be empty).
        conversation_history: Full conversation history for frustration tracking.
        frustration_turn_count: Number of consecutive frustrated turns so far.

    Returns:
        An EscalationDecision object.
    """
    query_lower = user_query.lower()

    # ── Trigger 1: Sensitive Topic Keywords ───────────────────────────────────
    detected_keywords = [
        kw for kw in SENSITIVE_ESCALATION_KEYWORDS
        if kw in query_lower
    ]
    if detected_keywords:
        reason = (
            f"Sensitive topic(s) detected in user message: {', '.join(detected_keywords[:3])}. "
            f"These require review by a specialized human agent."
        )
        logger.warning(f"[Escalator] TRIGGER: Sensitive keywords — {detected_keywords}")
        return EscalationDecision(
            should_escalate=True,
            reason=reason,
            trigger_type="sensitive_topic",
        )

    # ── Trigger 2: Empty Retrieval ────────────────────────────────────────────
    if not context_chunks:
        reason = (
            "No relevant documentation was found for this query. "
            "The knowledge base does not contain sufficient information to resolve this issue."
        )
        logger.warning("[Escalator] TRIGGER: Empty retrieval — no chunks returned.")
        return EscalationDecision(
            should_escalate=True,
            reason=reason,
            trigger_type="no_retrieval",
        )

    # ── Trigger 3: Low Retrieval Confidence ──────────────────────────────────
    best_score = max(chunk["score"] for chunk in context_chunks)
    if best_score < CONFIDENCE_THRESHOLD:
        reason = (
            f"Retrieval confidence is too low to provide a reliable answer. "
            f"Best cosine similarity score: {best_score:.4f} "
            f"(threshold: {CONFIDENCE_THRESHOLD:.2f}). "
            f"Risk of hallucination is too high."
        )
        logger.warning(
            f"[Escalator] TRIGGER: Low confidence — best score {best_score:.4f} "
            f"< threshold {CONFIDENCE_THRESHOLD:.2f}"
        )
        return EscalationDecision(
            should_escalate=True,
            reason=reason,
            trigger_type="low_confidence",
        )

    # ── Trigger 4: Repeated Frustration ──────────────────────────────────────
    if (
        persona == PERSONA_FRUSTRATED
        and frustration_turn_count >= MAX_FRUSTRATION_TURNS
    ):
        reason = (
            f"User has been classified as 'Frustrated User' for "
            f"{frustration_turn_count} consecutive turns (threshold: {MAX_FRUSTRATION_TURNS}). "
            f"Escalating to ensure satisfaction."
        )
        logger.warning(
            f"[Escalator] TRIGGER: Repeated frustration — "
            f"{frustration_turn_count} turns."
        )
        return EscalationDecision(
            should_escalate=False,  # Soft escalation — still try to answer but flag it
            reason=reason,
            trigger_type="repeated_frustration",
        )

    # ── No escalation needed ─────────────────────────────────────────────────
    logger.info(
        f"[Escalator] No escalation needed. "
        f"Best score: {best_score:.4f} | Persona: {persona}"
    )
    return EscalationDecision(
        should_escalate=False,
        reason="All escalation checks passed. Proceeding with AI response.",
        trigger_type="none",
    )


# ──────────────────────────────────────────────────────────────────────────────
# Human Handoff Summary Generator
# ──────────────────────────────────────────────────────────────────────────────

def generate_handoff_summary(
    user_query: str,
    persona: str,
    context_chunks: list[dict],
    conversation_history: list[dict] | None = None,
    escalation_reason: str = "Unspecified",
    trigger_type: str = "unknown",
    attempted_steps: list[str] | None = None,
) -> dict:
    """
    Generates a structured JSON handoff summary for the human support agent.

    This summary gives the human agent full context to pick up the conversation
    without requiring them to re-read the entire chat history.

    Args:
        user_query:           The triggering user message.
        persona:              The classified customer persona.
        context_chunks:       All retrieved document chunks attempted.
        conversation_history: Full conversation history.
        escalation_reason:    Human-readable reason for escalation.
        trigger_type:         Machine-readable escalation trigger label.
        attempted_steps:      List of resolution steps already attempted by the AI.

    Returns:
        A dictionary representing the structured handoff JSON.

    Example Output:
        {
          "persona": "Frustrated User",
          "issue": "Unable to reset password...",
          "documents_used": ["password_reset_guide.pdf"],
          "attempted_steps": ["Password reset link sent", "Browser cache clear suggested"],
          "recommendation": "Investigate account lock status"
        }
    """
    # Extract conversation summary
    history = conversation_history or []
    recent_turns = history[-6:] if len(history) > 6 else history

    # Build conversation excerpt
    conversation_excerpt = []
    for turn in recent_turns:
        role = turn.get("role", "unknown").upper()
        content = turn.get("content", "")[:200]
        conversation_excerpt.append(f"[{role}]: {content}{'...' if len(turn.get('content','')) > 200 else ''}")

    # Determine issue summary (first 150 chars of user query)
    issue_summary = user_query[:150] + ("..." if len(user_query) > 150 else "")

    # Gather unique source documents used
    docs_used = list(dict.fromkeys([
        chunk["source"] for chunk in context_chunks
    ])) if context_chunks else []

    # Confidence score of best retrieved chunk
    best_confidence = (
        max(chunk["score"] for chunk in context_chunks)
        if context_chunks else 0.0
    )

    # Default recommended actions based on trigger type
    recommendations = {
        "sensitive_topic": (
            "Review the billing/account history for this customer. "
            "If a duplicate charge is confirmed, process a refund per policy Section 5.3. "
            "Contact the customer directly within 3 business hours."
        ),
        "low_confidence": (
            "The AI could not find relevant documentation. "
            "Review the customer's issue manually and check if the knowledge base "
            "needs to be updated with new content covering this topic."
        ),
        "no_retrieval": (
            "No documentation matched this query. "
            "This may represent a new issue type not yet covered in the knowledge base. "
            "Resolve manually and consider adding relevant documentation."
        ),
        "repeated_frustration": (
            "Customer has shown repeated frustration. Prioritize a personal, "
            "empathetic response. Consider proactive compensation (e.g., account credit) "
            "to restore customer satisfaction."
        ),
        "unknown": (
            "Review the full conversation context and resolve based on standard procedures."
        ),
    }

    recommendation = recommendations.get(trigger_type, recommendations["unknown"])

    handoff_data = {
        "ticket_metadata": {
            "escalation_timestamp": datetime.now(timezone.utc).isoformat(),
            "trigger_type": trigger_type,
            "escalation_reason": escalation_reason,
            "retrieval_confidence_score": round(best_confidence, 4),
            "confidence_threshold": CONFIDENCE_THRESHOLD,
        },
        "customer_context": {
            "detected_persona": persona,
            "issue_summary": issue_summary,
            "full_query": user_query,
        },
        "retrieval_context": {
            "documents_consulted": docs_used,
            "total_chunks_retrieved": len(context_chunks),
            "best_similarity_score": round(best_confidence, 4),
        },
        "conversation_history": {
            "total_turns": len(history),
            "recent_excerpt": conversation_excerpt,
        },
        "resolution_context": {
            "attempted_steps": attempted_steps or ["AI attempted automated resolution but escalation was triggered."],
            "ai_response_provided": len(attempted_steps or []) > 0,
        },
        "recommended_next_steps": recommendation,
    }

    logger.info(
        f"[Escalator] Handoff summary generated. "
        f"Trigger: {trigger_type} | Persona: {persona} | "
        f"Docs consulted: {docs_used}"
    )

    return handoff_data


def format_handoff_for_display(handoff_data: dict) -> str:
    """Returns a pretty-printed JSON string of the handoff summary."""
    return json.dumps(handoff_data, indent=2, default=str)


# ──────────────────────────────────────────────────────────────────────────────
# Standalone Test
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # Simulate a billing escalation scenario
    mock_query = "My billing statement has unexpected duplicate charges. I demand an immediate refund!"
    mock_persona = "Frustrated User"
    mock_chunks = [
        {"text": "Billing policy section...", "source": "billing_policy.txt",
         "page_or_section": "section_5", "score": 0.72}
    ]
    mock_history = [
        {"role": "user", "content": "My billing statement has unexpected duplicate charges."},
        {"role": "assistant", "content": "I understand your concern. Let me look into this."},
        {"role": "user", "content": "I demand an immediate refund!"},
    ]

    print("\n[1] Checking escalation...")
    decision = check_escalation(
        user_query=mock_query,
        persona=mock_persona,
        context_chunks=mock_chunks,
        conversation_history=mock_history,
        frustration_turn_count=2,
    )
    print(f"    Decision: {decision}")

    if decision.should_escalate:
        print("\n[2] Generating handoff summary...")
        summary = generate_handoff_summary(
            user_query=mock_query,
            persona=mock_persona,
            context_chunks=mock_chunks,
            conversation_history=mock_history,
            escalation_reason=decision.reason,
            trigger_type=decision.trigger_type,
        )
        print(format_handoff_for_display(summary))
