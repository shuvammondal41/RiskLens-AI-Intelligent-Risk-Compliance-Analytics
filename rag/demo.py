"""Real local parsing/chunking/retrieval. Never calls a provider or writes PostgreSQL."""

import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from rag.answers import answer
from rag.chunking import chunk
from rag.parsing import parse
from rag.retrieval import Evidence, rank
from rag.security import Access, authorized

COLLECTION = Path(__file__).resolve().parents[1] / "data/policies"


def run(question: str, task: str = "policy_qa") -> dict[str, Any]:
    start = perf_counter()
    manifest = json.loads((COLLECTION / "manifest.json").read_text())
    candidates = []
    hashes = {}
    for doc in manifest:
        path = (COLLECTION / doc["path"]).resolve()
        if path.parent != COLLECTION.resolve() or path.suffix != ".txt":
            raise ValueError("Manifest path must remain inside the synthetic collection")
        if not authorized(
            "analyst", "demo", Access(frozenset(doc["roles"]), None, doc["sensitivity"])
        ):
            continue
        data = path.read_bytes()
        hashes[path.name] = hashlib.sha256(data).hexdigest()
        parsed = parse(data, path.name, "text/plain")
        did = str(uuid5(NAMESPACE_URL, doc["document_key"] + ":1"))
        for part in chunk(parsed.pages):
            candidates.append(
                Evidence(
                    str(uuid5(NAMESPACE_URL, did + f":{part.index}")),
                    did,
                    doc["title"],
                    doc["version"],
                    part.page,
                    part.section,
                    part.text,
                    part.checksum,
                )
            )
    result = answer(
        question, task, rank(question, candidates, summary=task == "summarization"), None
    )
    return {
        "synthetic": True,
        "documents_loaded": len(hashes),
        "chunks_indexed_in_memory": len(candidates),
        "file_sha256": hashes,
        "response": result,
        "duration_seconds": perf_counter() - start,
        "database_rows_inserted": None,
        "limitations": "No database, semantic model or external AI call.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.question)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
    print(
        json.dumps(
            {
                "documents": result["documents_loaded"],
                "chunks": result["chunks_indexed_in_memory"],
                "status": result["response"]["status"],
                "external_called": False,
                "seconds": result["duration_seconds"],
            }
        )
    )


if __name__ == "__main__":
    main()
