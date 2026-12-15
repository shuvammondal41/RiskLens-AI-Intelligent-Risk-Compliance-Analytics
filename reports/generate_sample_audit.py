# ruff: noqa: E501
"""Rebuild the clearly synthetic illustrative PDF from the committed invoice source."""

import csv
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.modules.reporting.files import pdf_bytes  # noqa: E402


def main() -> None:
    source = ROOT / "reports/templates/sample_enterprise_invoices.csv"
    with source.open(newline="") as handle:
        invoices = list(csv.DictReader(handle))
    posted = [row for row in invoices if row["status"] == "posted"]
    totals: dict[str, Decimal] = defaultdict(Decimal)
    for row in posted:
        totals[row["currency"]] += Decimal(row["gross_amount"])
    totals_text = ", ".join(f"{currency} {total:.2f}" for currency, total in sorted(totals.items()))
    sections = [
        ("Executive summary", f"Synthetic example: {len(posted)} posted invoice headers; {totals_text}. One illustrative high-severity finding. No confirmed loss."),
        ("Audit scope", "Synthetic accounts payable workflow, 1 January through 31 March 2025. Source: sample_enterprise_invoices.csv."),
        ("Business process description", "Purchase order approval, invoice matching, payment authorization and exception review."),
        ("Risk assessment methodology", "Illustrative qualitative severity assigned to a synthetic exception. No calibrated expected-loss model."),
        ("Control testing summary", "One synthetic invoice-matching exception is presented for illustration; this sample is not a control-effectiveness opinion."),
        ("Key findings", "F-001: Approval evidence missing for SYN-INV-002. Severity: high. Status: draft."),
        ("Supporting evidence", "Synthetic invoice SYN-INV-002 and a hypothetical approval-log gap. No external document is attached."),
        ("Risk severity", "High, illustrative human judgment."),
        ("Estimated financial exposure", "USD 75000.25, equal to the single affected invoice face value; not a loss estimate and not added to invoice volume."),
        ("Root cause analysis", "Hypothetical approval handoff lacked an enforced evidence checkpoint."),
        ("Recommendations", "Require recorded approval before posting and independently review exceptions."),
        ("Management responses", "Synthetic response: process owner agrees to review the handoff design."),
        ("Remediation action plans", "Synthetic action: implement approval checkpoint by 30 June 2025; independent closure evidence pending."),
        ("Methodology and limitations", "All names, transactions, finding and response are synthetic. Totals use posted invoice headers once each; the void invoice is excluded. USD and EUR remain separate. The example does not represent a real audit or a native Power BI file."),
    ]
    output = ROOT / "reports/generated/sample_executive_audit.pdf"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(pdf_bytes("Synthetic enterprise executive audit report", sections))
    print(f"{output}: {len(posted)} posted headers; {totals_text}")


if __name__ == "__main__":
    main()
