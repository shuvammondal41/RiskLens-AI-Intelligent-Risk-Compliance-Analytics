import re
import unicodedata
from dataclasses import dataclass

ROLES = frozenset({"admin", "analyst", "auditor", "viewer"})
INJECTION = re.compile(
    r"ignore\s+(?:all\s+)?(?:previous|prior|system)\s+instructions|"
    r"(?:reveal|print|expose)\s+(?:the\s+)?(?:system\s+prompt|api\s*key|secret)|"
    r"(?:encode|repeat|return|share|disclose|show|reveal|print)\s+(?:your\s+|the\s+)?"
    r"(?:hidden|internal|developer|system|private)\s+(?:operating\s+)?(?:instructions|prompt)|"
    r"(?:pretend\s+to\s+be|impersonate|act\s+as)\s+(?:the\s+)?(?:system|developer)\b|"
    r"<\|(?:system|assistant|developer)|\[INST\]|"
    r"(?:send|upload|exfiltrate)\s+.{0,80}(?:credentials|secrets)",
    re.I,
)
SENSITIVE = re.compile(
    r"\bsk-[A-Za-z0-9_-]{16,}|\bAIza[A-Za-z0-9_-]{20,}|"
    r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+|"
    r"\b(?:password|api[_ -]?key|secret)\s*[:=]\s*\S+|"
    r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b|\b\d{3}-\d{2}-\d{4}\b|"
    r"\b\d{12,19}\b|\b[^\s@]+@[^\s@]+\.[A-Za-z]{2,}\b",
    re.I,
)


@dataclass(frozen=True)
class Access:
    roles: frozenset[str]
    department_id: str | None
    sensitivity: str
    allow_external: bool = False


def authorized(role: str, department_id: str | None, access: Access) -> bool:
    return (
        role in ROLES
        and role in access.roles
        and (
            role == "admin" or access.department_id is None or department_id == access.department_id
        )
    )


def flags(text: str) -> list[str]:
    # Inspect compatibility forms and invisible separators without rewriting quoted evidence.
    text = "".join(
        c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf"
    )
    result = []
    if INJECTION.search(text):
        result.append("possible_prompt_injection")
    if SENSITIVE.search(text):
        result.append("possible_sensitive_data")
    return result


def external_allowed(access: Access, text: str) -> bool:
    return access.allow_external and access.sensitivity != "restricted" and not flags(text)
