"""Remove sensitive fields and token-like text from command answers."""

import re

_SENSITIVE = ("token", "secret", "password", "authorization", "cookie",
              "credential", "api_key", "apikey", "private")
# Start JWT matches at a segment boundary to keep long strings linear to scan.
_TOKEN = re.compile(
    r"\bbearer\s+[a-z0-9._~+/=-]{20,}|(?<![a-z0-9_-])(?:[a-z0-9_-]{20,}\.){2}[a-z0-9_-]{20,}",
    re.IGNORECASE | re.ASCII,
)
# Treat "a secret:" followed by plain words as prose. An assignment otherwise
# covers one quoted value or one field, including the scheme for Basic and Bearer.
_LABELLED = re.compile(
    r"""(?<!\w)(?!(?<=\ba )secret[ \t]*:[ \t]*[a-z]+[ \t]+[a-z]+\b)"""
    r"""(?P<label>["']?(?:password|secret|token|api_key|apikey|authorization)["']?[ \t]*[:=][ \t]*)"""
    r"""(?:(?:basic|bearer)[ \t]+)?"""
    r'''(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\s,;'"{}]+)''',
    re.IGNORECASE | re.ASCII,
)


def redact_text(text):
    """Keep the surrounding text and count each replacement."""
    text, labels = _LABELLED.subn(r"\g<label>[removed]", text)
    text, tokens = _TOKEN.subn("[removed]", text)
    return text, labels + tokens


def redact(value):
    """Count removed fields, labelled assignments and token-like string values."""
    removed = 0

    def clean(item):
        nonlocal removed
        if isinstance(item, dict):
            result = {}
            for key, child in item.items():
                lower = key.lower()
                if any(word in lower for word in _SENSITIVE) or _TOKEN.search(key):
                    removed += 1
                else:
                    result[key] = clean(child)
            return result
        if isinstance(item, list):
            result = []
            for child in item:
                result.append(clean(child))
            return result
        if isinstance(item, str):
            item, labels = _LABELLED.subn(r"\g<label>[removed]", item)
            removed += labels
            if _TOKEN.search(item):
                removed += 1
                return "[removed]"
        return item

    return clean(value), removed
