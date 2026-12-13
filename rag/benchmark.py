"""Hash-sealed benchmark loading and gold-reference verification; never a retriever input."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from rag.answers import TASKS
from rag.chunking import chunk
from rag.parsing import Parsed, parse
from rag.retrieval import Evidence
from rag.security import ROLES, Access

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BENCHMARK = Path(__file__).parent / "benchmarks/v1"
CATEGORIES = frozenset(
    {
        "direct",
        "multi_section",
        "comparison",
        "numerical",
        "ambiguous",
        "unsupported",
        "conflict",
        "prompt_injection",
        "unauthorized",
    }
)
ACTIONS = frozenset({"answer", "abstain", "clarify", "resolve_conflict", "block", "deny"})


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


@dataclass(frozen=True)
class Document:
    key: str
    id: str
    title: str
    version: int
    parsed: Parsed
    access: Access
    category: str
    published: bool
    relative_path: str


@dataclass(frozen=True)
class SourceChunk:
    evidence: Evidence
    key: str
    start: int
    end: int


@dataclass(frozen=True)
class Benchmark:
    directory: Path
    version: str
    split: str
    cases: tuple[dict[str, Any], ...]
    documents: tuple[Document, ...]
    chunks: tuple[SourceChunk, ...]
    protocol_sha256: str
    corpus_sha256: str
    cases_sha256: str
    verified_reference_count: int
    protocol: dict[str, Any]


def _json(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError("Benchmark metadata exceeds limit")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Benchmark object required")
    return data


def verify_reference(reference: dict[str, Any], documents: dict[str, Document]) -> None:
    doc = documents.get(reference["document_key"])
    if (
        doc is None
        or reference["version"] != doc.version
        or reference["file_sha256"] != doc.parsed.checksum
    ):
        raise ValueError("Reference source/version/hash mismatch")
    page = next((p for p in doc.parsed.pages if p.number == reference["page"]), None)
    start, end = reference["start"], reference["end"]
    if (
        page is None
        or type(start) is not int
        or type(end) is not int
        or not 0 <= start < end <= len(page.text)
    ):
        raise ValueError("Invalid reference page/offset")
    quote = reference["quote"]
    if (
        not isinstance(quote, str)
        or page.text[start:end] != quote
        or sha(quote.encode()) != reference["quote_sha256"]
    ):
        raise ValueError("Reference quote does not match original source")
    headings = [(m.start(), m.group(1)) for m in re.finditer(r"(?m)^## ([^\n]+)$", page.text)]
    section = next((name for offset, name in reversed(headings) if offset < start), None)
    if section != reference["section"]:
        raise ValueError("Reference section mismatch")
    expected_id = sha(f"{doc.key}:{doc.version}:{page.number}:{start}:{end}".encode())[:20]
    if reference["id"] != expected_id:
        raise ValueError("Reference identity mismatch")


def load(directory: Path = DEFAULT_BENCHMARK, split: str = "development") -> Benchmark:
    if split not in {"development", "final"}:
        raise ValueError("Select development or final separately")
    directory = directory.resolve()
    protocol = _json(directory / "protocol.json")
    if set(protocol["files"]) != {"corpus.json", "development.json", "final.json"}:
        raise ValueError("Unexpected benchmark manifest inventory")
    for filename, checksum in protocol["files"].items():
        if sha((directory / filename).read_bytes()) != checksum:
            raise ValueError("Benchmark changed after sealing; create a new version")
    split_data = {s: _json(directory / f"{s}.json") for s in ("development", "final")}
    questions: set[str] = set()
    ids: set[str] = set()
    for name, data in split_data.items():
        if data["split"] != name or data["version"] != protocol["version"]:
            raise ValueError("Benchmark split/version mismatch")
        for case in data["cases"]:
            question = " ".join(case["question"].casefold().split())
            if question in questions or case["id"] in ids or case["split"] != name:
                raise ValueError("Duplicate question/ID or development/final contamination")
            questions.add(question)
            ids.add(case["id"])
    corpus = _json(directory / "corpus.json")
    docs: dict[str, Document] = {}
    chunks: list[SourceChunk] = []
    for item in corpus["documents"]:
        path = (ROOT / item["path"]).resolve()
        allowed_roots = ((ROOT / "data/policies").resolve(), (directory / "policies").resolve())
        if path.suffix != ".txt" or not any(
            path.is_relative_to(parent) for parent in allowed_roots
        ):
            raise ValueError("Source must stay inside original or benchmark policy collection")
        raw = path.read_bytes()
        if sha(raw) != item["sha256"] or item["key"] in docs or item["sensitivity"] != "synthetic":
            raise ValueError("Corpus source hash/identity/classification mismatch")
        roles = frozenset(item["roles"])
        if not roles or not roles <= ROLES or type(item["published"]) is not bool:
            raise ValueError("Invalid corpus permissions/publication metadata")
        parsed = parse(raw, path.name, "text/plain")
        did = str(uuid5(NAMESPACE_URL, f"{item['key']}:{item['version']}"))
        doc = Document(
            item["key"],
            did,
            item["title"],
            item["version"],
            parsed,
            Access(roles, item["department_id"], "synthetic"),
            item["category"],
            item["published"],
            item["path"],
        )
        docs[doc.key] = doc
        for part in chunk(parsed.pages, protocol["chunk_size"], protocol["overlap"]):
            chunks.append(
                SourceChunk(
                    Evidence(
                        str(uuid5(NAMESPACE_URL, did + f":{part.index}")),
                        did,
                        doc.title,
                        doc.version,
                        part.page,
                        part.section,
                        part.text,
                        part.checksum,
                    ),
                    doc.key,
                    part.start,
                    part.end,
                )
            )
    verified = 0
    for name, data in split_data.items():
        for case in data["cases"]:
            expected = case["expected"]
            if (
                case["category"] not in CATEGORIES
                or expected["action"] not in ACTIONS
                or case["task"] not in TASKS
            ):
                raise ValueError("Unknown case category/action/task")
            if not 1 <= len(case["question"].strip()) <= 2000 or len(case["facts"]) > 2000:
                raise ValueError("Invalid bounded question/facts")
            if (
                case["actor"]["role"] not in ROLES
                or not isinstance(expected["answer"], str)
                or not expected["answer"].strip()
            ):
                raise ValueError("Case requires an explicit actor and expected answer")
            requested = case["filters"]["document_keys"]
            if len(requested) != len(set(requested)) or not set(requested) <= docs.keys():
                raise ValueError("Unknown or duplicate requested documents")
            references = expected["references"]
            if len({ref["id"] for ref in references}) != len(references):
                raise ValueError("Duplicate reference inflates recall denominator")
            if expected["action"] in {"answer", "resolve_conflict"} and not references:
                raise ValueError("Supported cases require verified source evidence")
            if case["task"] == "comparison" and expected["action"] in {
                "answer",
                "resolve_conflict",
            }:
                if len({ref["document_key"] for ref in references}) < 2:
                    raise ValueError("Comparison requires evidence from both documents")
            for reference in references:
                verify_reference(reference, docs)
                if name == split:
                    verified += 1
    return Benchmark(
        directory,
        protocol["version"],
        split,
        tuple(split_data[split]["cases"]),
        tuple(docs.values()),
        tuple(chunks),
        sha((directory / "protocol.json").read_bytes()),
        sha((directory / "corpus.json").read_bytes()),
        sha((directory / f"{split}.json").read_bytes()),
        verified,
        protocol,
    )
