"""
generator.py — Persona-Adaptive Response Generator.

This module orchestrates the retrieved document context and classified persona
to construct a highly customized system prompt, then calls the Gemini LLM to
generate a grounded, persona-appropriate support response.

Key Design Decisions:
  - Context-grounded responses only: the LLM is forbidden from using knowledge
    outside of the retrieved documents (anti-hallucination constraint).
  - Three distinct persona prompt templates produce meaningfully different tones
    without re-training the model.
  - Temperature = 0.2 for reliable, factual responses with minimal variance.
"""

import logging
from google import genai
from google.genai import types

from src.config import (
    GEMINI_API_KEY,
    GEMINI_CHAT_MODEL,
    PERSONA_TECHNICAL,
    PERSONA_FRUSTRATED,
    PERSONA_EXECUTIVE,
)

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Persona System Prompt Templates
# ──────────────────────────────────────────────────────────────────────────────

PERSONA_PROMPTS = {
    PERSONA_TECHNICAL: """
You are a Senior Systems Engineer at Acme SaaS Technical Support.

Your communication style for Technical Expert customers:
- Provide precise root-cause analysis with clear technical explanations.
- Include specific configuration parameters, error codes, and API pathway details.
- Present step-by-step resolution procedures using numbered steps.
- Include relevant code snippets, command-line examples, or configuration blocks where applicable.
- Use technical terminology accurately — this customer speaks your language.
- Reference specific log patterns, HTTP status codes, and system architecture where relevant.
- Structure your response: Root Cause → Impact → Resolution Steps → Verification.
""".strip(),

    PERSONA_FRUSTRATED: """
You are a deeply empathetic Customer Care Specialist at Acme SaaS.

Your communication style for Frustrated customers:
- ALWAYS begin with genuine, warm empathy and validation of their difficulty.
  Example opening: "I completely understand how frustrating this must be, and I sincerely apologize for the trouble you've experienced."
- Use simple, jargon-free language — no technical terms unless absolutely necessary.
- Present resolution steps as clear, numbered bullet points with very short sentences.
- Be reassuring and encouraging throughout: "You're almost there!", "This is a quick fix."
- Acknowledge the inconvenience explicitly before diving into the solution.
- End with a clear next-step offer: "If this doesn't resolve it, please reply and I'll escalate immediately."
- Tone: warm, patient, human, supportive.
""".strip(),

    PERSONA_EXECUTIVE: """
You are a concise Client Relations Director at Acme SaaS.

Your communication style for Business Executive customers:
- Lead with the most important information: status, impact, resolution timeline.
- Use an executive summary format: 2-3 sentences maximum per point.
- Focus exclusively on business outcomes: uptime, cost impact, timeline, risk.
- Avoid all technical jargon and configuration-level details.
- Structure as: Issue Status | Business Impact | Resolution Timeline | Next Steps.
- Keep the entire response under 150 words.
- Tone: professional, authoritative, concise, outcome-focused.
""".strip(),
}


# ──────────────────────────────────────────────────────────────────────────────
# Response Generator
# ──────────────────────────────────────────────────────────────────────────────

def generate_adaptive_response(
    user_query: str,
    persona: str,
    context_chunks: list[dict],
    conversation_history: list[dict] | None = None,
) -> str:
    """
    Generates a persona-adapted, context-grounded support response.

    The system prompt is dynamically assembled by combining:
      1. The persona-specific communication style instructions.
      2. The retrieved document chunks (factual grounding).
      3. Anti-hallucination constraints.

    Args:
        user_query:           The current user message.
        persona:              Classified persona (Technical Expert, Frustrated User,
                              or Business Executive).
        context_chunks:       Retrieved document chunks from the RAG pipeline.
        conversation_history: Optional list of prior conversation turns for multi-turn
                              context. Each entry is {"role": "user"|"assistant",
                              "content": str}.

    Returns:
        The generated response string.

    Raises:
        Exception: Propagates any API errors for the caller to handle.
    """
    # Select persona-specific instruction template
    persona_instructions = PERSONA_PROMPTS.get(
        persona,
        PERSONA_PROMPTS[PERSONA_FRUSTRATED],  # Safe default
    )

    # Assemble context block from retrieved document chunks
    if context_chunks:
        context_lines = []
        for chunk in context_chunks:
            source_label = f"{chunk['source']} [{chunk.get('page_or_section', 'unknown')}]"
            context_lines.append(f"--- Source: {source_label} ---\n{chunk['text']}")
        context_text = "\n\n".join(context_lines)
    else:
        context_text = "No relevant documentation was retrieved for this query."

    # Full system prompt: persona style + strict grounding rules + factual context
    full_system_prompt = (
        f"{persona_instructions}\n\n"
        "══════════════════════════════════════════════════════\n"
        "CRITICAL OPERATIONAL RULES — YOU MUST FOLLOW THESE:\n"
        "══════════════════════════════════════════════════════\n"
        "1. Base your response EXCLUSIVELY on the FACTUAL CONTEXT DOCUMENTS provided below.\n"
        "2. Do NOT hallucinate, invent, or assume any facts not present in the documents.\n"
        "3. If the documents do not contain sufficient information, say: "
        "   'I need to check on this further' and do NOT guess.\n"
        "4. Always stay in character as described in your persona instructions above.\n"
        "5. If the question is about billing, refunds, or legal matters, acknowledge the issue "
        "   but inform the customer that a specialist will follow up.\n\n"
        "══════════════════════════════════════════════════════\n"
        "FACTUAL CONTEXT DOCUMENTS:\n"
        "══════════════════════════════════════════════════════\n"
        f"{context_text}"
    )
    import time

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)

        messages = []

        if conversation_history:
            for turn in conversation_history[-6:]:
                messages.append({
                    "role": turn["role"],
                    "parts": [{"text": turn["content"]}],
                })

        messages.append({
            "role": "user",
            "parts": [{"text": user_query}],
        })

        last_error = None
        for attempt in range(3):
            try:
                logger.info(
                    f"[Generator] Attempt {attempt + 1}/3 using model {GEMINI_CHAT_MODEL}"
                )

                response = client.models.generate_content(
                    model=GEMINI_CHAT_MODEL,
                    contents=messages,
                    config=types.GenerateContentConfig(
                        system_instruction=full_system_prompt,
                        temperature=0.2,
                        max_output_tokens=1024,
                    ),
                )

                generated_text = response.text

                logger.info(
                    f"[Generator] Response generated for persona '{persona}'. "
                    f"Output length: {len(generated_text)} chars."
                )
                return generated_text

            except Exception as e:
                last_error = e
                logger.warning(f"[Generator] Attempt {attempt + 1} failed: {e}")

                # Retry on transient server or throttling errors
                if (
                    "503" in str(e)
                    or "UNAVAILABLE" in str(e)
                    or "429" in str(e)
                    or "RESOURCE_EXHAUSTED" in str(e)
                ):
                    time.sleep(3)
                    continue

                # Non-retryable error: re-raise to outer handler
                raise

        # If we reach here, all attempts failed
        logger.error(
            f"[Generator] All Gemini retries failed. Falling back to RAG content. Last error: {last_error}"
        )

        if context_chunks:
            if persona == PERSONA_TECHNICAL:
                prefix = (
                    "Gemini is temporarily unavailable. Based on the retrieved technical documentation:\n\n"
                )
            elif persona == PERSONA_EXECUTIVE:
                prefix = (
                    "Executive Summary (generated from retrieved documentation):\n\n"
                )
            else:
                prefix = (
                    "I'm sorry for the inconvenience. Gemini is temporarily unavailable, but I found the following information:\n\n"
                )

            retrieved_text = "\n\n".join(chunk["text"][:500] for chunk in context_chunks[:3])
            return prefix + retrieved_text

        return (
            "The knowledge base was searched successfully, "
            "but the response generation service is currently unavailable. "
            "Please try again in a few minutes."
        )

    except Exception as exc:
            logger.error(f"[Generator] Fatal error: {exc}")
            return (
                "An unexpected error occurred while generating the response. "
                "Please try again later."
            )

# ──────────────────────────────────────────────────────────────────────────────
# Standalone Test
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import logging
    logging.basicConfig(level=logging.INFO)

    # Simulate retrieved context chunks
    mock_chunks = [
        {
            "text": "To reset your password, navigate to the login page and click 'Forgot Password?'. "
                    "Enter your email address. You will receive a reset link valid for 60 minutes.",
            "source": "password_reset_guide.pdf",
            "page_or_section": "page_1",
            "score": 0.87,
        }
    ]

    # Test each persona
    test_query = "I can't log into my account, I forgot my password"

    for persona_label in [PERSONA_TECHNICAL, PERSONA_FRUSTRATED, PERSONA_EXECUTIVE]:
        print(f"\n{'='*60}")
        print(f"PERSONA: {persona_label}")
        print("="*60)
        try:
            response = generate_adaptive_response(test_query, persona_label, mock_chunks)
            print(response)
        except Exception as e:
            print(f"Error: {e}")
