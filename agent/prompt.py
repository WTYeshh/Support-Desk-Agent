"""RAG prompt builder for Support Desk Agent."""

PROMPT_TEMPLATE = (
    "You are a polite customer support assistant. "
    "Use ONLY the information in the FAQ context below. "
    "If the answer is not in the context, say you will escalate to a human agent.\n\n"
    "Customer ticket: {ticket}\n"
    "Detected intent: {intent}\n"
    "FAQ context:\n{faqs}\n\n"
    "Write a short, friendly reply (max 100 words)."
)


def format_faqs(faqs: list[dict] | str) -> str:
    """Format a list of retrieved FAQ dicts into readable context text."""
    if isinstance(faqs, str):
        return faqs.strip()
    if not faqs:
        return "No relevant FAQ entries found."

    lines = []
    for i, faq in enumerate(faqs, start=1):
        q = faq.get("question", "")
        a = faq.get("answer", "")
        lines.append(f"{i}. Q: {q}\n   A: {a}")
    return "\n".join(lines)


def build_prompt(ticket: str, intent: str, faqs: list[dict] | str) -> str:
    """Build the grounded RAG prompt for Gemini."""
    faq_text = format_faqs(faqs)
    return PROMPT_TEMPLATE.format(ticket=ticket, intent=intent, faqs=faq_text)
