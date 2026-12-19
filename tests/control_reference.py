"""Independent PostgreSQL exception sets for the fixed, full-calendar synthetic QA ledger.

These queries use only operational records. They never read engine output, recipes or ML labels.
The reconciliation function reads persisted results only after freezing each expected set.
"""

import hashlib
from pathlib import Path
from uuid import UUID

from sqlalchemy import select, text

from app import models

# One decision per approval target on this generator. Supersession is tested separately.
SIGNATURES = """
WITH signatures AS (
 SELECT p.id, p.executed_at, a.actor_id, a.decided_at, a.authority_amount,
        p.amount AS amount, p.created_by_id AS initiator
 FROM payments p JOIN approval_records a ON a.payment_id=p.id
 WHERE p.dataset_id=:did AND p.status='executed' AND a.decision='approved'
 AND a.decided_at<=p.executed_at
 UNION ALL
 SELECT p.id, p.executed_at, a.actor_id, a.decided_at, a.authority_amount,
        i.gross_amount, i.submitted_by_id
 FROM payments p JOIN payment_allocations x ON x.payment_id=p.id
 JOIN invoices i ON i.id=x.invoice_id JOIN approval_records a ON a.invoice_id=i.id
 WHERE p.dataset_id=:did AND p.status='executed' AND a.decision='approved'
 AND a.decided_at<=p.executed_at
)
"""
BANK = """
WITH current_bank AS (
 SELECT * FROM vendor_bank_account_history
 WHERE dataset_id=:did AND valid_from<=:cut AND (valid_to IS NULL OR valid_to>:cut)
), represented AS (SELECT DISTINCT vendor_id FROM invoices
  WHERE dataset_id=:did AND status='posted')
"""
QUERIES = {
    "RC-001": """SELECT id FROM (
        SELECT id, count(*) OVER (PARTITION BY vendor_id, lower(trim(invoice_number)),
          currency, gross_amount) n FROM invoices WHERE dataset_id=:did AND status='posted'
          AND trim(invoice_number)<>'') q WHERE n>1""",
    "RC-002": """SELECT id FROM (
        SELECT id, count(*) OVER (PARTITION BY vendor_id, lower(trim(payment_reference)),
          currency, amount) n FROM payments WHERE dataset_id=:did AND status='executed'
          AND trim(payment_reference)<>'') q WHERE n>1""",
    "RC-003": """SELECT id FROM invoices WHERE dataset_id=:did AND status='posted'
        AND purchase_order_id IS NULL""",
    "RC-004": """SELECT i.id FROM invoices i JOIN invoice_items l ON i.id=l.invoice_id
        JOIN purchase_order_items o ON l.purchase_order_item_id=o.id
        WHERE i.dataset_id=:did AND i.status='posted' AND i.purchase_order_id=o.purchase_order_id
        GROUP BY i.id HAVING abs(i.net_amount-sum(l.quantity*o.unit_price))>0.01""",
    "RC-005": """SELECT i.id FROM invoices i JOIN purchase_order_items o
        ON o.purchase_order_id=i.purchase_order_id
        LEFT JOIN goods_receipt_items g ON g.purchase_order_item_id=o.id
        LEFT JOIN goods_receipts r ON r.id=g.goods_receipt_id AND r.received_at<=:cut
        WHERE i.dataset_id=:did AND i.status='posted' GROUP BY i.id
        HAVING coalesce(sum(CASE WHEN r.kind='return' THEN -g.quantity
           WHEN r.id IS NOT NULL THEN g.quantity END),0)<=0""",
    "RC-006": """WITH received AS (
        SELECT g.purchase_order_item_id id, sum(CASE WHEN r.kind='return'
          THEN -g.quantity ELSE g.quantity END) qty
        FROM goods_receipt_items g JOIN goods_receipts r ON g.goods_receipt_id=r.id
        WHERE r.dataset_id=:did AND r.received_at<=:cut GROUP BY 1
    ), billed AS (
        SELECT l.*, i.net_amount, i.purchase_order_id,
            sum(l.quantity*l.unit_price) OVER (PARTITION BY i.id) net,
            sum(l.quantity) OVER (PARTITION BY l.purchase_order_item_id) qty
        FROM invoices i JOIN invoice_items l ON l.invoice_id=i.id
        WHERE i.dataset_id=:did AND i.status='posted')
        SELECT DISTINCT l.invoice_id FROM billed l
        LEFT JOIN purchase_order_items o ON o.id=l.purchase_order_item_id
        LEFT JOIN received r ON r.id=o.id
        WHERE l.purchase_order_id IS NOT NULL AND
          (o.id IS NULL OR o.purchase_order_id<>l.purchase_order_id
           OR abs(l.net_amount-l.net)>0.01 OR abs(l.unit_price-o.unit_price)>0.01
           OR l.qty>least(o.quantity,coalesce(r.qty,0))+0.000001)""",
    "RC-007": SIGNATURES
    + """
        SELECT id FROM payments p WHERE dataset_id=:did AND status='executed'
        AND NOT EXISTS (SELECT FROM approval_records a WHERE a.payment_id=p.id
            AND a.decision='approved' AND a.decided_at<=p.executed_at)
        UNION SELECT s.id FROM signatures s WHERE NOT (SELECT e.is_active
           FROM employee_identity_events e WHERE e.dataset_id=:did AND e.employee_id=s.actor_id
           AND e.effective_at<=s.decided_at ORDER BY effective_at DESC LIMIT 1)""",
    "RC-008": SIGNATURES + "SELECT DISTINCT id FROM signatures WHERE actor_id=initiator",
    "RC-009": SIGNATURES + "SELECT DISTINCT id FROM signatures WHERE amount>authority_amount",
    "RC-010": """SELECT id FROM (
       SELECT id, sum(total_amount) OVER (PARTITION BY vendor_id,requester_id,department_id,
        currency ORDER BY ordered_at RANGE BETWEEN INTERVAL '1 day' PRECEDING
        AND INTERVAL '1 day' FOLLOWING) rolling
       FROM purchase_orders WHERE dataset_id=:did AND status='approved'
       AND total_amount>0 AND total_amount<10000) q WHERE rolling>10000""",
    "RC-011": """SELECT p.id FROM payments p WHERE p.dataset_id=:did AND p.status='executed'
        AND (SELECT e.status FROM vendor_status_events e WHERE e.vendor_id=p.vendor_id
         AND e.effective_at<=p.executed_at ORDER BY effective_at DESC LIMIT 1)<>'active'""",
    "RC-012": BANK
    + """SELECT DISTINCT b.vendor_id FROM current_bank b
        JOIN represented USING(vendor_id) JOIN current_bank j ON j.account_token=b.account_token
        AND j.vendor_id<>b.vendor_id""",
    "RC-013": BANK
    + """SELECT DISTINCT b.vendor_id FROM current_bank b
        JOIN represented USING(vendor_id) JOIN employees e ON b.account_token=e.bank_account_token
        WHERE e.dataset_id=:did""",
    "RC-014": """SELECT id FROM payments WHERE dataset_id=:did AND status='executed'
        AND extract(isodow from executed_at at time zone 'UTC') IN (6,7)""",
    "RC-015": """SELECT id FROM payments WHERE dataset_id=:did AND status='executed'
        AND extract(hour from executed_at at time zone 'UTC') NOT BETWEEN 8 AND 17""",
    "RC-016": """SELECT id FROM invoices WHERE dataset_id=:did AND status='posted'
        AND (trim(invoice_number)='' OR submitted_by_id IS NULL OR vendor_id IS NULL
        OR trim(currency)='')""",
    "RC-017": """SELECT p.id FROM payments p JOIN vendor_bank_account_history b
        ON b.id=p.bank_account_history_id WHERE p.dataset_id=:did AND p.status='executed'
        AND (p.vendor_id<>b.vendor_id OR p.account_token<>b.account_token
        OR p.executed_at<b.valid_from OR p.executed_at>=b.valid_to
        OR b.approved_at IS NULL OR b.approved_at>p.executed_at
        OR b.approved_by_id IS NULL OR b.approved_by_id=b.changed_by_id)""",
    "RC-018": """SELECT id FROM (SELECT id, sum(amount) OVER (PARTITION BY employee_id,
        date_trunc('month',expense_date), currency) total FROM expense_claims
        WHERE dataset_id=:did AND status IN ('submitted','approved','paid')) q WHERE total>5000""",
    "RC-019": """SELECT DISTINCT p.id FROM payments p
        JOIN payment_allocations x ON x.payment_id=p.id
        WHERE p.dataset_id=:did AND p.status='executed' AND NOT EXISTS
        (SELECT FROM approval_records a WHERE a.invoice_id=x.invoice_id
        AND a.decision='approved' AND a.decided_at<=p.executed_at)""",
    "RC-020": """WITH activity AS (
        SELECT id, created_by_id actor, executed_at at_time FROM payments
          WHERE dataset_id=:did AND status='executed'
        UNION ALL SELECT id, submitted_by_id, invoice_date::timestamp AT TIME ZONE 'UTC'
          FROM invoices WHERE dataset_id=:did AND status='posted'
        UNION ALL SELECT id, requester_id, ordered_at FROM purchase_orders
          WHERE dataset_id=:did AND status='approved'
        UNION ALL SELECT id, employee_id, submitted_at FROM expense_claims WHERE dataset_id=:did
    ), periods AS (
        SELECT employee_id, is_active, effective_at, lead(effective_at) OVER
          (PARTITION BY employee_id ORDER BY effective_at) next_time
        FROM employee_identity_events WHERE dataset_id=:did)
    SELECT a.id FROM activity a JOIN periods h ON h.employee_id=a.actor
      AND a.at_time>=h.effective_at
      AND (h.next_time IS NULL OR a.at_time<h.next_time)
      WHERE NOT h.is_active AND a.at_time<=:cut""",
}


def compare(session, dataset, cutoff, runs):
    assert set(runs) == set(QUERIES)
    result = {}
    # Separate one-off analytic queries from the application API latency envelope.
    session.execute(text("SET LOCAL statement_timeout = '60s'"))
    for code, sql in QUERIES.items():
        print("Checking", code, flush=True)
        expected = set(session.scalars(text(sql), {"did": dataset, "cut": cutoff}))
        rid = UUID(runs[code])
        run = session.get(models.ControlExecutionRun, rid)
        assert run.dataset_id == dataset and run.status == "succeeded"
        assert session.get(models.ControlDefinition, run.control_definition_id).code == code
        rows = session.scalars(
            select(models.ControlViolation.evidence).where(models.ControlViolation.run_id == rid)
        ).all()
        observed = {UUID(item["target_id"]) for item in rows}
        assert len(observed) == len(rows) == run.summary["exception_count"]
        result[code] = dict(
            processed=run.summary["records_processed"],
            unknown=len(run.summary["not_evaluated"]),
            detected=len(observed),
            expected=len(expected),
            tp=len(observed & expected),
            fp=len(observed - expected),
            fn=len(expected - observed),
            expected_sha256=hashlib.sha256(
                "".join(sorted(map(str, expected))).encode()
            ).hexdigest(),
            detected_sha256=hashlib.sha256(
                "".join(sorted(map(str, observed))).encode()
            ).hexdigest(),
        )
    return {
        "reference_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "rules": result,
    }
