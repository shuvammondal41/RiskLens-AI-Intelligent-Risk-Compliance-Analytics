"""K01–K15, policy 1. Reporting facts stay in SQL at their native grain."""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.reporting.executive import reporting_scope
from app.modules.risk.controls.access import Actor

CATALOGUE = {
    "K01": "Duplicate invoices",
    "K02": "Active vendors sharing bank accounts",
    "K03": "Incomplete onboarding",
    "K04": "Missing or unauthorized purchase order",
    "K05": "Three-way mismatch",
    "K06": "Unit price variance",
    "K07": "Payment before approval",
    "K08": "Self-approved invoices",
    "K09": "Approval authority breach",
    "K10": "Potential split orders",
    "K11": "Late settlement",
    "K12": "Overdue outstanding amount",
    "K13": "Overpayment excess",
    "K14": "Payment to blocked or inactive vendor",
    "K15": "Top five vendors’ share of spend",
}

# Each statement returns code, population, evaluated, numerator and denominator.
# Keep the invoice queries separate to bound each statement at ledger scale.
# Use literal SQL with bound filters and project only the columns each group needs.
HEADER = """
WITH inv AS (
 SELECT id, vendor_id, invoice_date, lower(trim(invoice_number)) ref, gross_amount, submitted_by_id
 FROM invoices WHERE dataset_id=:ds AND status='posted' AND currency=:ccy
 AND (CAST(:dept AS uuid) IS NULL OR department_id=:dept)
 AND invoice_date BETWEEN :start AND :end
), signatures AS (
 SELECT DISTINCT ON (invoice_id) invoice_id, decision, actor_id, authority_amount, currency
 FROM approval_records WHERE dataset_id=:ds AND invoice_id IS NOT NULL AND decided_at<:cut
 ORDER BY invoice_id,decided_at DESC,id DESC
), onboard AS (
 SELECT vendor_id,min(decided_at) approved FROM approval_records
 WHERE dataset_id=:ds AND vendor_id IS NOT NULL AND decision='approved' GROUP BY 1
), assessed AS (
 SELECT CASE WHEN i.ref<>'' AND i.vendor_id IS NOT NULL
    THEN count(*) OVER(PARTITION BY i.vendor_id,ref,gross_amount)>1 END dup,
    nullif(trim(v.tax_identifier),'') IS NULL OR v.onboarded_at IS NULL
    OR a.approved IS NULL OR (v.onboarded_at AT TIME ZONE 'UTC')::date>i.invoice_date
    OR (a.approved AT TIME ZONE 'UTC')::date>i.invoice_date incomplete,
    CASE WHEN s.decision='approved' THEN i.submitted_by_id=s.actor_id END self,
    CASE WHEN s.decision='approved' AND s.actor_id IS NOT NULL AND s.currency=:ccy
        AND s.authority_amount IS NOT NULL THEN i.gross_amount>s.authority_amount
        ELSE true END breach
 FROM inv i JOIN vendors v ON i.vendor_id=v.id LEFT JOIN onboard a ON i.vendor_id=a.vendor_id
 LEFT JOIN signatures s ON i.id=s.invoice_id
)
SELECT code,count(*),count(failed),count(*) FILTER(WHERE failed),count(failed)
FROM assessed CROSS JOIN LATERAL (VALUES ('K01',dup),('K03',incomplete),
 ('K08',self),('K09',breach)) t(code,failed) GROUP BY 1
"""
BANK = """
WITH inv AS (
 SELECT vendor_id
 FROM invoices WHERE dataset_id=:ds AND status='posted' AND currency=:ccy
 AND (CAST(:dept AS uuid) IS NULL OR department_id=:dept)
 AND invoice_date BETWEEN :start AND :end
), active AS (
 SELECT DISTINCT ON (vendor_id) vendor_id,status FROM vendor_status_events
 WHERE dataset_id=:ds AND effective_at<:cut AND vendor_id IN (SELECT vendor_id FROM inv)
 ORDER BY vendor_id,effective_at DESC,id DESC
), tokens AS (
 SELECT DISTINCT a.vendor_id,nullif(trim(b.account_token),'') token
 FROM active a LEFT JOIN vendor_bank_account_history b ON a.vendor_id=b.vendor_id
 AND b.valid_from<:cut AND (b.valid_to IS NULL OR b.valid_to>=:cut)
 WHERE a.status='active'
), flagged AS (
 SELECT vendor_id, bool_or(token IN (SELECT token FROM tokens WHERE token IS NOT NULL
 GROUP BY token HAVING count(*)>1)) FILTER(WHERE token IS NOT NULL) shared FROM tokens GROUP BY 1
)
SELECT 'K02',count(*),count(shared),count(*) FILTER(WHERE shared),count(shared) FROM flagged
"""
MATCH = """
WITH inv AS (
 SELECT id, vendor_id, invoice_date, net_amount, purchase_order_id
 FROM invoices WHERE dataset_id=:ds AND status='posted' AND currency=:ccy
 AND (CAST(:dept AS uuid) IS NULL OR department_id=:dept)
 AND invoice_date BETWEEN :start AND :end
), received AS (
 SELECT g.purchase_order_item_id,sum(CASE WHEN r.kind='return' THEN
   -g.quantity ELSE g.quantity END) qty
 FROM goods_receipt_items g JOIN goods_receipts r ON r.id=g.goods_receipt_id
 WHERE r.dataset_id=:ds AND r.received_at<:cut GROUP BY 1
), billed AS (
 SELECT l.purchase_order_item_id,sum(l.quantity) qty,sum(l.line_amount) net
 FROM invoice_items l JOIN invoices i ON i.id=l.invoice_id
 WHERE i.dataset_id=:ds AND i.status='posted' AND i.currency=:ccy AND i.invoice_date<=:end
 AND (CAST(:dept AS uuid) IS NULL OR i.department_id=:dept) GROUP BY 1
), approved AS (
 SELECT DISTINCT ON (purchase_order_id) purchase_order_id,decision,decided_at
 FROM approval_records WHERE dataset_id=:ds AND purchase_order_id IS NOT NULL
 AND decided_at<:cut ORDER BY purchase_order_id,decided_at DESC,id DESC
), detail AS (
 SELECT i.id,i.net_amount, l.line_amount, l.unit_price price, o.unit_price agreed,
    coalesce(p.id IS NOT NULL AND p.vendor_id=i.vendor_id AND p.status IN ('approved','closed')
       AND a.decision='approved' AND (a.decided_at AT TIME ZONE 'UTC')::date<=i.invoice_date
       AND (p.ordered_at AT TIME ZONE 'UTC')::date<=i.invoice_date,false) valid,
    b.qty>least(o.quantity,coalesce(r.qty,0))+0.000001
       OR b.net>least(o.quantity,coalesce(r.qty,0))*o.unit_price+0.01 mismatch
 FROM inv i LEFT JOIN invoice_items l ON i.id=l.invoice_id
 LEFT JOIN purchase_order_items o ON o.id=l.purchase_order_item_id AND
   o.purchase_order_id=i.purchase_order_id
 LEFT JOIN purchase_orders p ON p.id=o.purchase_order_id AND p.currency=:ccy
   AND (CAST(:dept AS uuid) IS NULL OR p.department_id=:dept)
 LEFT JOIN approved a ON a.purchase_order_id=p.id
 LEFT JOIN received r ON r.purchase_order_item_id=o.id
 LEFT JOIN billed b ON b.purchase_order_item_id=o.id
), checked AS (
 SELECT id,NOT bool_and(valid) unauthorized,
   CASE WHEN bool_and(valid) THEN bool_or(mismatch) OR
   abs(max(net_amount)-sum(line_amount))>0.01 END failed,
   CASE WHEN bool_and(valid AND agreed>0) THEN bool_or(abs(price-agreed)>0.01*agreed) END variance
 FROM detail GROUP BY 1
)
SELECT code,count(*),count(flag),count(*) FILTER(WHERE flag),count(flag)
FROM checked CROSS JOIN LATERAL (VALUES ('K04',unauthorized),('K05',failed),('K06',variance))
 t(code,flag) GROUP BY 1
"""
ORDERS = """
WITH groups AS (
 SELECT count(*) n,sum(total_amount) total FROM purchase_orders
 WHERE dataset_id=:ds AND (CAST(:dept AS uuid) IS NULL OR department_id=:dept)
 AND ordered_at>=:since AND ordered_at<:cut AND currency=:ccy AND status IN ('approved','closed')
 AND total_amount>0 AND total_amount<10000 AND requester_id IS NOT NULL
 GROUP BY vendor_id,requester_id,(ordered_at AT TIME ZONE 'UTC')::date
)
SELECT 'K10',coalesce(sum(n),0),coalesce(sum(n),0),
 coalesce(sum(n) FILTER(WHERE n>=2 AND total>10000),0),coalesce(sum(n),0) FROM groups
"""
BALANCES = """
WITH inv AS (
 SELECT id, vendor_id, gross_amount, due_date
 FROM invoices WHERE dataset_id=:ds AND status='posted' AND currency=:ccy
 AND (CAST(:dept AS uuid) IS NULL OR department_id=:dept)
 AND invoice_date BETWEEN :start AND :end
), running AS (
 SELECT i.id, p.executed_at, i.gross_amount,
    sum(x.amount) OVER(PARTITION BY i.id ORDER BY p.executed_at,p.id,x.id) paid,
    p.currency<>:ccy OR x.amount<0 OR p.vendor_id<>i.vendor_id invalid
 FROM inv i JOIN payment_allocations x ON x.invoice_id=i.id JOIN payments p ON p.id=x.payment_id
 WHERE p.status='executed' AND p.executed_at<:cut
), settled AS (
 SELECT id, bool_or(invalid) invalid,max(paid) paid,
    min(executed_at) FILTER(WHERE paid>=gross_amount) settled_at FROM running GROUP BY 1
), balance AS (
 SELECT due_date, CASE WHEN NOT coalesce(invalid,false) THEN
   gross_amount-coalesce(paid,0) END remaining,
    CASE WHEN NOT invalid THEN (settled_at AT TIME ZONE 'UTC')::date>due_date END late
 FROM inv LEFT JOIN settled USING(id)
)
SELECT 'K11',count(*),count(late),count(*) FILTER(WHERE late),count(late) FROM balance
UNION ALL SELECT 'K12',count(*),count(remaining),
 sum(CASE WHEN due_date<:end AND remaining>0 THEN remaining ELSE 0 END),NULL FROM balance
UNION ALL SELECT 'K13',count(*),count(remaining),
 sum(CASE WHEN remaining< -0.01 THEN -remaining ELSE 0 END),NULL FROM balance
"""
PAYMENTS = """
WITH allocated AS (
 SELECT p.id,p.vendor_id,p.executed_at,p.amount,x.amount allocated,i.id invoice_id,
        i.department_id,i.currency,i.vendor_id supplier
 FROM payments p JOIN payment_allocations x ON x.payment_id=p.id JOIN
   invoices i ON i.id=x.invoice_id
 WHERE p.dataset_id=:ds AND p.currency=:ccy AND p.status='executed'
 AND p.executed_at>=:since AND p.executed_at<:cut
), scoped AS (
 SELECT id,vendor_id,executed_at,sum(allocated) spend,
    bool_and(currency=:ccy AND supplier=vendor_id AND allocated>=0) AND
   sum(allocated)=max(amount) valid
 FROM allocated GROUP BY 1,2,3 HAVING CAST(:dept AS uuid) IS NULL OR bool_and(department_id=:dept)
), approvals AS (
 SELECT DISTINCT ON (x.id,x.invoice_id) x.id,x.invoice_id,a.decision,a.decided_at,x.executed_at
 FROM allocated x JOIN scoped s ON s.id=x.id LEFT JOIN approval_records a
 ON a.invoice_id=x.invoice_id AND a.decided_at<=x.executed_at
 ORDER BY x.id,x.invoice_id,a.decided_at DESC NULLS LAST,a.id DESC
), early AS (
 SELECT id,CASE WHEN bool_or(decided_at=executed_at) THEN NULL
 ELSE bool_or(decision IS DISTINCT FROM 'approved') END flag FROM approvals GROUP BY 1
), state AS (
 SELECT DISTINCT ON (s.id) s.id, e.status IN ('blocked','inactive') flag
 FROM scoped s LEFT JOIN vendor_status_events e ON e.vendor_id=s.vendor_id
   AND e.effective_at<=s.executed_at
 ORDER BY s.id,e.effective_at DESC,e.id DESC
), spend AS (
 SELECT vendor_id,sum(spend) amount,bool_and(valid) valid FROM scoped GROUP BY 1
)
SELECT 'K07',count(*),count(flag),count(*) FILTER(WHERE flag),count(flag) FROM early
UNION ALL SELECT 'K14',count(*),count(flag),count(*) FILTER(WHERE flag),count(flag) FROM state
UNION ALL SELECT 'K15',count(*),count(*) FILTER(WHERE valid),
 (SELECT sum(amount) FROM (SELECT amount FROM spend ORDER BY amount DESC LIMIT 5) top5),
 sum(amount) FROM spend
"""


def calculate(
    session: Session,
    actor: Actor,
    dataset_id: UUID,
    start: date,
    end: date,
    currency: str,
    department_id: UUID | None,
) -> dict[str, Any]:
    if actor.role not in {"admin", "analyst", "auditor"}:
        raise HTTPException(403, "Financial indicators unavailable")
    department_id = reporting_scope(session, actor, dataset_id, start, end, department_id)
    params = dict(
        ds=dataset_id,
        dept=department_id,
        ccy=currency,
        start=start,
        end=end,
        since=datetime.combine(start, time.min, UTC),
        cut=datetime.combine(end + timedelta(days=1), time.min, UTC),
    )
    facts = {}
    for statement in (HEADER, BANK, MATCH, ORDERS, BALANCES, PAYMENTS):
        for code, pop, eligible, num, den in session.execute(text(statement), params):
            facts[code] = (int(pop), int(eligible), num, den)
    items = []
    for code, name in CATALOGUE.items():
        population, evaluated, numerator, denominator = facts.get(code, (0, 0, None, None))
        monetary = code in {"K12", "K13"}
        value = None
        if code in {"K12", "K13", "K15"} and evaluated != population:
            numerator = denominator = None
        if evaluated and numerator is not None:
            if monetary:
                value = format(Decimal(numerator), ".4f")
            elif denominator:
                value = format(Decimal(numerator) * 100 / Decimal(denominator), ".2f")
        items.append(
            dict(
                code=code,
                name=name,
                population=population,
                evaluated=evaluated,
                excluded=population - evaluated,
                unit=currency if monetary else "%",
                numerator=str(numerator) if numerator is not None else None,
                denominator=str(denominator) if denominator is not None else None,
                value=value,
                status="available" if value is not None else "not_available",
            )
        )
    return dict(
        items=items,
        policy="KRI-1",
        currency=currency,
        department_id=department_id,
        dataset_id=dataset_id,
        start=start,
        end=end,
    )
