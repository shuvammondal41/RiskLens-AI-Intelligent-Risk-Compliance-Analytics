# RiskLens AI in five minutes

**Audience** — risk and compliance interview panel. Use only the local synthetic environment. Keep credentials, terminal history and private files off screen.

## Prepare before the presentation

For a replayable automated demonstration, run the [native harness](../../README.md#native-test-environment). It creates and removes its own database. The authenticated workspace screenshots show that run. The read-only dashboard uses a separate snapshot.

For an interactive session, start a fresh development stack and create the private demo identities using the README commands. **Replace** the general generation command with this one. The three expected exceptions require the explicit 2.5% missing-order scenario. These Compose commands await Docker verification.

```sh
printf '%s\n' '{"missing_purchase_orders":0.025}' | docker compose exec -T backend sh -c 'cat > /tmp/demo-rates.json'
docker compose exec backend python -m data_generation generate --transactions 120 --departments 2 --employees 12 --vendors 20 --anomaly-rates /tmp/demo-rates.json --insert-db --output /tmp/demo-ledger
admin_id=$(docker compose exec -T db psql -XAt -U risklens_bootstrap -d risklens -c "SELECT id FROM users WHERE is_demo AND email='admin@demo.risklens.invalid'")
docker compose exec -T backend python -m app.modules.intelligence.copilot.seed --admin-id "$admin_id"
```

Confirm the controls worker is running. Sign in as the synthetic administrator. Open [the evidence table](../../PROJECT_METRICS.md) and [the illustrative PDF](../../reports/generated/sample_executive_audit.pdf) in separate tabs. Keep the scale results separate from the on-screen seed.

## 0:00–0:35 · Define the audit population

Open **Executive Dashboard**. Show 2025 and the 120 financial transactions. Select one department to narrow the population, then return to all departments.

> I count invoice headers once. A single invoice can have several lines, approvals or payments. A missing measurement stays unavailable until evidence exists.

## 0:35–1:20 · Follow a transaction

Open **Transactions**, select **Next**, copy a visible invoice reference and use **Invoice or vendor** and **Search**. Open the detail drawer and point out the linked evidence. Close it with Escape.

> This is a server-side page. I would verify that each link belongs to the same obligation before interpreting any exception.

## 1:20–2:20 · Execute a control

Open **Internal Controls**, choose **RC-003**, set Start to 2025-01-01 and End to 2025-12-31. Select **Run control**, then **Refresh history** until the job succeeds. Open **View results** and the first **Evidence** entry.

> Three invoices lack a linked purchase order. I would ask procurement for the original order or exemption. This is a screening result and requires review.

Return to **Executive Dashboard**. Set the end date to today's UTC date so the completion falls within the selected window. Scroll to **Key risk indicators** and show 3 of 120, or 2.50%. Keep the report range within the API limit of 1,096 days.

## 2:20–3:10 · Check the source policy

Open **Compliance Copilot**. Keep the external checkbox off. Enter “What purchase order approval is required?” and select **Find policy evidence**. Expand the purchase order authorization source. Repeat with “Zyzzogeton quasar astrophotometry?” to show the insufficient-evidence state.

> I can inspect a page, version and excerpt. I still need to determine which requirement applies and whether an authorized exception exists.

## 3:10–4:05 · Explain ownership and challenge

Show **Audit Management** and **Remediation**. The fresh seed has no approved findings. Explain how an assigned auditor would document the condition and evidence, request a management response and assign an action. A separate reviewer must verify closure. Show the synthetic PDF for the reporting structure, clearly identifying its separate sample ledger.

## 4:05–5:00 · Close with measured outcomes

Open **Reports** and choose **Download dataset** for transactions. The live browser test checked all 120 records. Switch to **Project metrics**.

> In the separate 100,000-invoice run, SQL and the application agreed on 312 missing orders. Two controls had no evaluable source data. The model missed 253 labelled positives. My recommendation is to improve data coverage and retain independent human review.

If a worker or service is unavailable, use the captured evidence in the README and identify it as a prior run. Never present a screenshot as a live result.
