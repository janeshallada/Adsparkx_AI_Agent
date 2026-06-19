"""
classifier.py

Hybrid Persona Classification Engine

Priority:
1. Rule-based classification (fast, deterministic)
2. Gemini fallback classification (for ambiguous cases)

Personas:
- Technical Expert
- Frustrated User
- Business Executive
"""

import json
import logging
import traceback

from google import genai
from google.genai import types

from src.config import (
    GEMINI_API_KEY,
    GEMINI_CHAT_MODEL,
    VALID_PERSONAS,
    PERSONA_TECHNICAL,
    PERSONA_FRUSTRATED,
    PERSONA_EXECUTIVE,
)

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------
# Rule-Based Keywords
# ------------------------------------------------------------------

TECH_KEYWORDS = {
    "api",
    "endpoint",
    "oauth",
    "token",
    "authentication",
    "webhook",
    "database",
    "logs",
    "log",
    "config",
    "configuration",
    "error code",
    "sdk",
    "integration",
    "stack trace",
    "server",
    "http",
    "401",
    "403",
    "500",
}

FRUSTRATED_KEYWORDS = {
    "frustrated",
    "angry",
    "nothing works",
    "still not working",
    "unacceptable",
    "tried everything",
    "urgent",
    "immediately",
    "terrible",
    "hate",
    "ridiculous",
    "again",
    "all day",
    "hours",
    "issue",
    "problem",
}

EXEC_KEYWORDS = {
    "business impact",
    "operations",
    "operational",
    "uptime",
    "downtime",
    "timeline",
    "eta",
    "revenue",
    "executive",
    "customers affected",
    "board meeting",
    "impact",
    "resolution time",
    "sla",
}

# ------------------------------------------------------------------
# Gemini Prompt
# ------------------------------------------------------------------

CLASSIFICATION_SYSTEM_PROMPT = """
You are a customer persona classification engine.

Classify the user into EXACTLY ONE persona:

1. Technical Expert
2. Frustrated User
3. Business Executive

Return ONLY valid JSON:

{
  "persona": "...",
  "confidence": 0.0,
  "reasoning": "...",
  "sentiment": "positive|neutral|negative|urgent"
}
"""

# ------------------------------------------------------------------
# Rule-Based Classification
# ------------------------------------------------------------------

def rule_based_persona(user_message: str):
    text = user_message.lower()

    tech_score = sum(
        1 for keyword in TECH_KEYWORDS
        if keyword in text
    )

    frustrated_score = sum(
        1 for keyword in FRUSTRATED_KEYWORDS
        if keyword in text
    )

    executive_score = sum(
        1 for keyword in EXEC_KEYWORDS
        if keyword in text
    )

    scores = {
        PERSONA_TECHNICAL: tech_score,
        PERSONA_FRUSTRATED: frustrated_score,
        PERSONA_EXECUTIVE: executive_score,
    }

    highest = max(scores.values())

    if highest == 0:
        return None

    winner = max(scores, key=scores.get)

    confidence = min(0.95, 0.70 + (highest * 0.05))

    return {
        "persona": winner,
        "confidence": confidence,
        "reasoning": "Rule-based keyword classification",
        "sentiment": detect_sentiment(text),
    }

# ------------------------------------------------------------------
# Sentiment
# ------------------------------------------------------------------

def detect_sentiment(text: str):
    urgent_terms = [
        "urgent",
        "immediately",
        "critical",
        "asap",
    ]

    negative_terms = [
        "frustrated",
        "angry",
        "unacceptable",
        "terrible",
        "hate",
        "nothing works",
    ]

    if any(word in text for word in urgent_terms):
        return "urgent"

    if any(word in text for word in negative_terms):
        return "negative"

    return "neutral"

# ------------------------------------------------------------------
# Gemini Fallback
# ------------------------------------------------------------------

def gemini_classification(user_message: str):

    client = genai.Client(api_key=GEMINI_API_KEY)

    response = client.models.generate_content(
        model=GEMINI_CHAT_MODEL,
        contents=user_message,
        config=types.GenerateContentConfig(
            system_instruction=CLASSIFICATION_SYSTEM_PROMPT,
            response_mime_type="application/json",
            temperature=0.1,
            max_output_tokens=200,
        ),
    )

    result = json.loads(response.text)

    if result.get("persona") not in VALID_PERSONAS:
        raise ValueError(
            f"Invalid persona returned: {result}"
        )

    return result

# ------------------------------------------------------------------
# Main Entry
# ------------------------------------------------------------------

def classify_customer_persona(user_message: str):

    if not user_message.strip():
        return {
            "persona": PERSONA_FRUSTRATED,
            "confidence": 0.0,
            "reasoning": "Empty message",
            "sentiment": "neutral",
        }

    # -------------------------------------------------------------
    # Rule-Based First
    # -------------------------------------------------------------

    rule_result = rule_based_persona(user_message)

    if rule_result:
        logger.info(
            f"[RULE CLASSIFIER] "
            f"{rule_result['persona']}"
        )
        return rule_result

    # -------------------------------------------------------------
    # Gemini Fallback
    # -------------------------------------------------------------

    try:

        result = gemini_classification(user_message)

        logger.info(
            f"[GEMINI CLASSIFIER] "
            f"{result['persona']} "
            f"({result['confidence']})"
        )

        return result

    except Exception:

        logger.error(
            traceback.format_exc()
        )

        return {
            "persona": PERSONA_FRUSTRATED,
            "confidence": 0.0,
            "reasoning": "Gemini classification failed",
            "sentiment": "neutral",
        }

# ------------------------------------------------------------------
# Test
# ------------------------------------------------------------------

if __name__ == "__main__":

    logging.basicConfig(level=logging.INFO)

    tests = [
        "Can you explain API authentication failure and provide logs?",
        "I've tried everything and nothing works!",
        "How does this impact operations and when will it be resolved?",
        "Database connection pool exhaustion causing 500 errors.",
        "I demand a refund immediately!"
    ]

    for msg in tests:

        result = classify_customer_persona(msg)

        print("\nMessage:", msg)
        print(json.dumps(result, indent=2))