"""PII masking utilities using regular expressions.

Replaces emails, phone numbers, and self-introduced names with
[EMAIL], [PHONE], and [NAME] placeholders.
"""

import re

EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# Matches phone numbers with at least 10 digits (with optional country code, spaces, dashes, parens)
# Avoids matching short order IDs like #ORD-12345
PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}|\d{10,12})(?!\w)"
)

# Matches common self-introductions or sign-offs followed by 1-2 capitalized name tokens
NAME_PATTERN = re.compile(
    r"\b(?i:my name is|i am|i'm|this is|regards,|thanks,|sincerely,|name:)\s+"
    r"([A-Z][a-z]{1,20}(?:\s+[A-Z][a-z]{1,20})?)\b"
)


def mask_pii(text: str) -> str:
    """Mask emails, phone numbers, and names in a support ticket string."""
    if not text or not isinstance(text, str):
        return ""

    masked = EMAIL_PATTERN.sub("[EMAIL]", text)
    masked = PHONE_PATTERN.sub("[PHONE]", masked)

    def _replace_name(match: re.Match) -> str:
        full = match.group(0)
        name = match.group(1)
        return full.replace(name, "[NAME]")

    masked = NAME_PATTERN.sub(_replace_name, masked)
    return masked
