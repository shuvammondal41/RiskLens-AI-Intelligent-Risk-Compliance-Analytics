"""Check startup, authenticated transaction lookup and CSV on a synthetic stack."""

import argparse
import csv
import json
import sys
from http.client import HTTPException
from io import StringIO
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:5173")
    parser.add_argument("--origin", help="HTTPS origin when probing through a private TLS proxy")
    parser.add_argument("--invoice-count", type=int, required=True)
    args = parser.parse_args()
    admin = next(row for row in json.load(sys.stdin) if row["role"] == "admin")
    token = None

    def request(path: str, payload: dict[str, str] | None = None) -> bytes:
        headers = {"Origin": args.origin or args.url}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if payload is not None:
            headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode() if payload is not None else None
        with urlopen(
            Request(f"{args.url}/api/v1/{path}", data=data, headers=headers), timeout=20
        ) as r:
            return r.read()

    try:
        assert json.loads(request("health"))["status"] == "ok"
        assert json.loads(request("ready"))["status"] == "ready"
        token = json.loads(
            request("auth/login", {"email": admin["email"], "password": admin["password"]})
        )["access_token"]
        assert json.loads(request("auth/me"))["role"] == "admin"
        (dataset,) = json.loads(request("reports/datasets"))
        scope = urlencode({"dataset_id": dataset["id"]})
        rows = json.loads(request(f"transactions?{scope}&limit=2"))
        assert len(rows) == 2
        detail = json.loads(request(f"transactions/{rows[0]['id']}?{scope}"))
        assert detail["invoice_number"] == rows[0]["invoice_number"]
        exported = list(
            csv.DictReader(
                StringIO(request(f"reports/exports/transactions.csv?{scope}").decode("utf-8-sig"))
            )
        )
        assert len(exported) == args.invoice_count
        assert rows[0]["invoice_number"] in {row["invoice_number"] for row in exported}
    except HTTPError as error:
        # Avoid printing request/response objects and credentials.
        raise SystemExit(f"Smoke request returned HTTP {error.code}") from None
    except (URLError, HTTPException):
        raise SystemExit("Smoke request could not reach the API") from None
    print(f"Startup, sign-in, invoice detail and CSV verified for {args.invoice_count} invoices")


if __name__ == "__main__":
    main()
