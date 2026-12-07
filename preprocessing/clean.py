"""Text cleaning pipeline: lowercase, tokenize, stop-word removal, lemmatization."""

import re
import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize


def _ensure_nltk_data() -> None:
    resources = [
        ("tokenizers/punkt", "punkt"),
        ("tokenizers/punkt_tab", "punkt_tab"),
        ("corpora/stopwords", "stopwords"),
        ("corpora/wordnet", "wordnet"),
        ("corpora/omw-1.4", "omw-1.4"),
    ]
    for path, pkg in resources:
        try:
            nltk.data.find(path)
        except LookupError:
            nltk.download(pkg, quiet=True)


_ensure_nltk_data()

_LEMMATIZER = WordNetLemmatizer()
_STOP_WORDS = set(stopwords.words("english")) - {"no", "not", "never", "nor", "neither", "cannot"}

# Preserve PII tags like [EMAIL], [PHONE], [NAME] as clean tokens
_PII_TAG_RE = re.compile(r"\[(EMAIL|PHONE|NAME)\]")


def clean_text(text: str) -> str:
    """Lowercase, tokenize, remove stop words, and lemmatize text."""
    if not text or not isinstance(text, str):
        return ""

    # Temporarily protect PII placeholders from punctuation stripping
    text = _PII_TAG_RE.sub(lambda m: f" pii_{m.group(1).lower()} ", text)
    text = text.lower()
    # Keep alphanumeric characters and underscores (for pii_* tokens)
    text = re.sub(r"[^a-z0-9_\s]", " ", text)

    tokens = word_tokenize(text)
    cleaned_tokens = [
        _LEMMATIZER.lemmatize(tok)
        for tok in tokens
        if tok not in _STOP_WORDS and len(tok) > 1
    ]
    return " ".join(cleaned_tokens)
