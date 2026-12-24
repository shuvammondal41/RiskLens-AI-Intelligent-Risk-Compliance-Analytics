# Data dictionary

See the [current schema](docs/engineering/DATABASE_SCHEMA.md#revision-0017) for the latest inventory. The entries below preserve the field definitions at each migration.

Dashboard migration 0013 adds five indexes documented in DATABASE_SCHEMA.md. Column definitions and relationships are unchanged.

Source schema definition for revisions 0002–0011. See the [test report](TEST_REPORT.md) for subsequent verification. All tables have UUID `id` (PK, database gen_random_uuid and Python uuid4), `created_at` (UTC timestamptz, now) and `updated_at` (UTC timestamptz, now; baseline DB triggers refresh on UPDATE where installed, newer tables use Python onupdate). 0007 and 0010 use the Python onupdate timestamp for mutable jobs and no update trigger for append-only reviews. These common columns are omitted from repeated rows below. The append-only governance tables added in 0006 do not install an UPDATE trigger; runtime UPDATE/DELETE is revoked and historical timestamps remain fixed.

Money is NUMERIC(20,4); quantity/unit price NUMERIC(20,6). No currency field is floating point. FK and JSON values are synthetic or approved nonsecret data. All FK deletes RESTRICT. ORM relationships are view-only navigation; write FK IDs explicitly.

## departments

Organization departments and cost centers.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| code | VARCHAR(40) | No | — | Stable department code. |
| name | VARCHAR(160) | No | — | Department name. |
| is_active | BOOLEAN | No | true | Administrative availability. |

Unique keys: (code).

Foreign keys:

None.

Indexes: PK/unique indexes only.

Checks: none beyond types/keys/nullability.

## users

Application identities; no authentication API is implemented.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| department_id | UUID | Yes | — | Administrative department. |
| email | VARCHAR(320) | No | — | Lowercase normalized login email. |
| display_name | VARCHAR(160) | No | — | Human display name. |
| password_hash | TEXT | No | — | Argon2id hash, never plaintext. |
| is_active | BOOLEAN | No | true | Whether authentication may be permitted. |

Unique keys: (email).

Foreign keys:

- fk_users_01: (department_id) → departments (id).

Indexes: ix_users_01 (department_id).

Checks: normalized_email: `email = lower(email) AND length(trim(email)) > 0`.

## roles

Fixed access role definitions.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| code | VARCHAR(7) | No | — | One of the four supported access roles. |
| name | VARCHAR(80) | No | — | Display label. |

Unique keys: (code).

Foreign keys:

None.

Indexes: PK/unique indexes only.

Checks: code_enum: `code IN ('admin', 'analyst', 'auditor', 'viewer')`.

## user_roles

Current role assignment; one active role per user.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| user_id | UUID | No | — | Assigned user. |
| role_id | UUID | No | — | Assigned role. |
| granted_by_id | UUID | Yes | — | User granting the assignment. |

Unique keys: (user_id).

Foreign keys:

- fk_user_roles_01: (user_id) → users (id).
- fk_user_roles_02: (role_id) → roles (id).
- fk_user_roles_03: (granted_by_id) → users (id).

Indexes: ix_user_roles_01 (user_id); ix_user_roles_02 (role_id); ix_user_roles_03 (granted_by_id).

Checks: none beyond types/keys/nullability.

## dataset_generation_runs

A reproducible generation/import manifest and its snapshot identity.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| name | VARCHAR(120) | No | — | Dataset name. |
| version | INTEGER | No | — | Dataset version. |
| seed | BIGINT | No | — | Fixed generator seed. |
| generator_version | VARCHAR(80) | No | — | Generator code version. |
| schema_version | VARCHAR(40) | No | — | Schema revision used by generation. |
| config_hash | VARCHAR(64) | No | — | SHA-256 configuration checksum. |
| config | JSONB | No | '{}'::jsonb | Generation/import parameters. |
| output_checksum | VARCHAR(64) | Yes | — | Published output checksum. |
| reporting_start | DATE | No | — | Inclusive reporting start. |
| reporting_end | DATE | No | — | Inclusive reporting end. |
| status | VARCHAR(10) | No | 'draft' | Snapshot publication state. |
| record_count | BIGINT | Yes | — | Accepted invoice-header count, when known; not a sum of lifecycle rows. |
| created_by_id | UUID | Yes | — | Requesting application user. |
| completed_at | TIMESTAMP WITH TIME ZONE | Yes | — | Generation/validation completion time. |

Unique keys: (name, version).

Foreign keys:

- fk_dataset_generation_runs_01: (created_by_id) → users (id).

Indexes: ix_dataset_generation_runs_01 (created_by_id).

Checks: version_positive: `version > 0`; reporting_window: `reporting_end >= reporting_start`; record_count: `record_count IS NULL OR record_count >= 0`; ready_manifest: `status <> 'ready' OR (output_checksum IS NOT NULL AND record_count IS NOT NULL AND completed_at IS NOT NULL)`; config_object: `jsonb_typeof(config) = 'object'`; config_hash_sha256: `config_hash ~ '^[0-9a-f]{64}$'`; output_checksum_sha256: `output_checksum ~ '^[0-9a-f]{64}$'`; status_enum: `status IN ('draft', 'generating', 'ready', 'rejected')`.

## staging_records

Malformed source payloads preserved separately from canonical relations.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original input record key. |
| entity_type | VARCHAR(80) | No | — | Expected source entity kind. |
| payload | JSONB | No | — | Synthetic rejected input; never real client secrets. |
| errors | JSONB | No | '{}'::jsonb | Validation errors. |

Unique keys: (dataset_id, id); (dataset_id, entity_type, source_record_id).

Foreign keys:

- fk_staging_records_01: (dataset_id) → dataset_generation_runs (id).

Indexes: ix_staging_records_01 (dataset_id).

Checks: none beyond types/keys/nullability.

## employees

Snapshot employees and authority limits, distinct from application users.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| bank_account_token | VARCHAR(160) | Yes | — | Optional pseudonymous bank destination; missing means unavailable for RC-013. |
| employee_number | VARCHAR(80) | No | — | Source employee number. |
| department_id | UUID | No | — | Employee department. |
| user_id | UUID | Yes | — | Optional application identity. |
| name | VARCHAR(160) | No | — | Synthetic employee name. |
| approval_limit | NUMERIC(20,4) | No | — | Effective example approval authority; may be anomalous. |
| currency | VARCHAR(3) | No | — | Authority currency. |
| is_active | BOOLEAN | No | true | Source employee active flag. |

Unique keys: (dataset_id, id); (dataset_id, employee_number); (dataset_id, source_record_id).

Foreign keys:

- fk_employees_01: (dataset_id) → dataset_generation_runs (id).
- fk_employees_02: (department_id) → departments (id).
- fk_employees_03: (user_id) → users (id).

Indexes: ix_employees_01 (dataset_id); ix_employees_02 (department_id); ix_employees_03 (user_id).

Checks: finite_approval_limit: `approval_limit > '-Infinity'::numeric AND approval_limit < 'Infinity'::numeric`; currency_iso: `currency ~ '^[A-Z]{3}$'`.

## vendors

Vendor identities; tax identifiers and names need not be unique.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| vendor_number | VARCHAR(80) | No | — | Source vendor number. |
| name | VARCHAR(200) | No | — | Synthetic legal/display name. |
| tax_identifier | VARCHAR(80) | Yes | — | Synthetic tax identifier; nullable for completeness testing. |
| onboarded_at | TIMESTAMP WITH TIME ZONE | Yes | — | Recorded onboarding time. |
| status | VARCHAR(8) | No | 'pending' | Source vendor state. |

Unique keys: (dataset_id, id); (dataset_id, vendor_number); (dataset_id, source_record_id).

Foreign keys:

- fk_vendors_01: (dataset_id) → dataset_generation_runs (id).

Indexes: ix_vendors_01 (dataset_id).

Checks: status_enum: `status IN ('pending', 'active', 'blocked', 'inactive')`.

## vendor_status_events

Effective-dated vendor states for historical payment controls.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| vendor_id | UUID | No | — | Affected vendor. |
| status | VARCHAR(8) | No | — | Recorded state. |
| effective_at | TIMESTAMP WITH TIME ZONE | No | — | Effective event time. |
| actor_id | UUID | Yes | — | Source employee actor, if known. |

Unique keys: (dataset_id, id); (dataset_id, source_record_id).

Foreign keys:

- fk_vendor_status_events_01: (dataset_id) → dataset_generation_runs (id).
- fk_vendor_status_events_02: (dataset_id, vendor_id) → vendors (dataset_id, id).
- fk_vendor_status_events_03: (dataset_id, actor_id) → employees (dataset_id, id).

Indexes: ix_vendor_status_events_01 (dataset_id); ix_vendor_status_events_02 (dataset_id, vendor_id); ix_vendor_status_events_03 (dataset_id, actor_id); ix_vendor_status_events_04 (dataset_id, vendor_id, effective_at).

Checks: status_enum: `status IN ('pending', 'active', 'blocked', 'inactive')`.

## vendor_bank_account_history

Effective-dated synthetic bank destinations and approval evidence.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| vendor_id | UUID | No | — | Vendor whose account changed. |
| account_token | VARCHAR(160) | No | — | Synthetic token, never a real bank account. |
| valid_from | TIMESTAMP WITH TIME ZONE | No | — | Start of observed validity. |
| valid_to | TIMESTAMP WITH TIME ZONE | Yes | — | Exclusive observed validity end. |
| changed_by_id | UUID | Yes | — | Employee making the change. |
| approved_by_id | UUID | Yes | — | Employee approving the change. |
| approved_at | TIMESTAMP WITH TIME ZONE | Yes | — | Approval time; may be absent or after payment. |

Unique keys: (dataset_id, id); (dataset_id, source_record_id).

Foreign keys:

- fk_vendor_bank_account_history_01: (dataset_id) → dataset_generation_runs (id).
- fk_vendor_bank_account_history_02: (dataset_id, vendor_id) → vendors (dataset_id, id).
- fk_vendor_bank_account_history_03: (dataset_id, changed_by_id) → employees (dataset_id, id).
- fk_vendor_bank_account_history_04: (dataset_id, approved_by_id) → employees (dataset_id, id).

Indexes: ix_vendor_bank_account_history_01 (dataset_id); ix_vendor_bank_account_history_02 (dataset_id, vendor_id); ix_vendor_bank_account_history_03 (dataset_id, changed_by_id); ix_vendor_bank_account_history_04 (dataset_id, approved_by_id); ix_vendor_bank_account_history_05 (dataset_id, account_token); ix_vendor_bank_account_history_06 (dataset_id, vendor_id, valid_from).

Checks: validity_window: `valid_to IS NULL OR valid_to > valid_from`.

## purchase_orders

Recorded purchase-order headers; approval breaches remain representable.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| order_number | VARCHAR(100) | No | — | Business PO number. |
| vendor_id | UUID | No | — | Supplier. |
| requester_id | UUID | No | — | Requesting employee. |
| department_id | UUID | No | — | Charged cost center. |
| ordered_at | TIMESTAMP WITH TIME ZONE | No | — | Source order timestamp. |
| currency | VARCHAR(3) | No | — | Order currency. |
| total_amount | NUMERIC(20,4) | No | — | Recorded total, including deliberately inconsistent totals. |
| status | VARCHAR(9) | No | 'draft' | Source order state. |

Unique keys: (dataset_id, id); (dataset_id, source_record_id).

Foreign keys:

- fk_purchase_orders_01: (dataset_id) → dataset_generation_runs (id).
- fk_purchase_orders_02: (dataset_id, vendor_id) → vendors (dataset_id, id).
- fk_purchase_orders_03: (dataset_id, requester_id) → employees (dataset_id, id).
- fk_purchase_orders_04: (department_id) → departments (id).

Indexes: ix_purchase_orders_01 (dataset_id); ix_purchase_orders_02 (dataset_id, vendor_id); ix_purchase_orders_03 (dataset_id, requester_id); ix_purchase_orders_04 (department_id); ix_purchase_orders_05 (dataset_id, ordered_at).

Checks: currency_iso: `currency ~ '^[A-Z]{3}$'`; finite_total_amount: `total_amount > '-Infinity'::numeric AND total_amount < 'Infinity'::numeric`; status_enum: `status IN ('draft', 'approved', 'closed', 'cancelled')`.

## purchase_order_items

Normalized purchase-order lines.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| purchase_order_id | UUID | No | — | Parent purchase order. |
| line_number | INTEGER | No | — | Line identity within the order. |
| description | TEXT | No | — | Item description. |
| quantity | NUMERIC(20,6) | No | — | Recorded quantity. |
| unit_price | NUMERIC(20,6) | No | — | Recorded price per unit. |
| line_amount | NUMERIC(20,4) | No | — | Recorded net line amount. |

Unique keys: (dataset_id, id); (dataset_id, purchase_order_id, line_number); (dataset_id, source_record_id).

Foreign keys:

- fk_purchase_order_items_01: (dataset_id) → dataset_generation_runs (id).
- fk_purchase_order_items_02: (dataset_id, purchase_order_id) → purchase_orders (dataset_id, id).

Indexes: ix_purchase_order_items_01 (dataset_id); ix_purchase_order_items_02 (dataset_id, purchase_order_id).

Checks: line_number: `line_number > 0`; finite_quantity: `quantity > '-Infinity'::numeric AND quantity < 'Infinity'::numeric`; finite_unit_price: `unit_price > '-Infinity'::numeric AND unit_price < 'Infinity'::numeric`; finite_line_amount: `line_amount > '-Infinity'::numeric AND line_amount < 'Infinity'::numeric`.

## goods_receipts

Goods receipt/return headers.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| receipt_number | VARCHAR(100) | No | — | Business receipt reference. |
| purchase_order_id | UUID | No | — | Recorded PO association. |
| received_by_id | UUID | Yes | — | Receiving employee. |
| received_at | TIMESTAMP WITH TIME ZONE | No | — | Source receipt/return time. |
| kind | VARCHAR(7) | No | 'receipt' | Receipt or return. |

Unique keys: (dataset_id, id); (dataset_id, source_record_id).

Foreign keys:

- fk_goods_receipts_01: (dataset_id) → dataset_generation_runs (id).
- fk_goods_receipts_02: (dataset_id, purchase_order_id) → purchase_orders (dataset_id, id).
- fk_goods_receipts_03: (dataset_id, received_by_id) → employees (dataset_id, id).

Indexes: ix_goods_receipts_01 (dataset_id); ix_goods_receipts_02 (dataset_id, purchase_order_id); ix_goods_receipts_03 (dataset_id, received_by_id); ix_goods_receipts_04 (dataset_id, received_at).

Checks: kind_enum: `kind IN ('receipt', 'return')`.

## goods_receipt_items

Receipt quantities per PO item; supports partial receipts and returns.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| goods_receipt_id | UUID | No | — | Parent goods receipt. |
| purchase_order_item_id | UUID | No | — | Referenced PO line. |
| line_number | INTEGER | No | — | Line identity within receipt. |
| quantity | NUMERIC(20,6) | No | — | Observed quantity; over-receipts can be tested. |

Unique keys: (dataset_id, id); (dataset_id, goods_receipt_id, line_number); (dataset_id, source_record_id).

Foreign keys:

- fk_goods_receipt_items_01: (dataset_id) → dataset_generation_runs (id).
- fk_goods_receipt_items_02: (dataset_id, goods_receipt_id) → goods_receipts (dataset_id, id).
- fk_goods_receipt_items_03: (dataset_id, purchase_order_item_id) → purchase_order_items (dataset_id, id).

Indexes: ix_goods_receipt_items_01 (dataset_id); ix_goods_receipt_items_02 (dataset_id, goods_receipt_id); ix_goods_receipt_items_03 (dataset_id, purchase_order_item_id).

Checks: line_number: `line_number > 0`; finite_quantity: `quantity > '-Infinity'::numeric AND quantity < 'Infinity'::numeric`.

## invoices

Invoice headers; business invoice numbers deliberately are not unique.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| vendor_id | UUID | No | — | Recorded supplier. |
| purchase_order_id | UUID | Yes | — | Optional header-level PO association. |
| submitted_by_id | UUID | Yes | — | Source submitting employee. |
| department_id | UUID | No | — | Charged department. |
| invoice_number | VARCHAR(120) | No | — | Business invoice number; duplicates are control-test inputs. |
| invoice_date | DATE | No | — | Source invoice date. |
| due_date | DATE | No | — | Source due date; invalid chronology is testable. |
| currency | VARCHAR(3) | No | — | Invoice currency. |
| net_amount | NUMERIC(20,4) | No | — | Recorded goods net amount. |
| tax_amount | NUMERIC(20,4) | No | 0 | Recorded tax. |
| freight_amount | NUMERIC(20,4) | No | 0 | Recorded freight. |
| gross_amount | NUMERIC(20,4) | No | — | Recorded total; reconciliation is a business control. |
| status | VARCHAR(6) | No | 'posted' | Source invoice state. |

Unique keys: (dataset_id, id); (dataset_id, source_record_id).

Foreign keys:

- fk_invoices_01: (dataset_id) → dataset_generation_runs (id).
- fk_invoices_02: (dataset_id, vendor_id) → vendors (dataset_id, id).
- fk_invoices_03: (dataset_id, purchase_order_id) → purchase_orders (dataset_id, id).
- fk_invoices_04: (dataset_id, submitted_by_id) → employees (dataset_id, id).
- fk_invoices_05: (department_id) → departments (id).

Indexes: ix_invoices_01 (dataset_id); ix_invoices_02 (dataset_id, vendor_id); ix_invoices_03 (dataset_id, purchase_order_id); ix_invoices_04 (dataset_id, submitted_by_id); ix_invoices_05 (department_id); ix_invoices_06 (dataset_id, invoice_date); ix_invoices_07 (dataset_id, vendor_id, invoice_number).

Checks: currency_iso: `currency ~ '^[A-Z]{3}$'`; finite_net_amount: `net_amount > '-Infinity'::numeric AND net_amount < 'Infinity'::numeric`; finite_tax_amount: `tax_amount > '-Infinity'::numeric AND tax_amount < 'Infinity'::numeric`; finite_freight_amount: `freight_amount > '-Infinity'::numeric AND freight_amount < 'Infinity'::numeric`; finite_gross_amount: `gross_amount > '-Infinity'::numeric AND gross_amount < 'Infinity'::numeric`; status_enum: `status IN ('draft', 'posted', 'void')`.

## invoice_items

Normalized invoice lines with optional PO-line matching.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| invoice_id | UUID | No | — | Parent invoice. |
| purchase_order_item_id | UUID | Yes | — | Optional matched PO item. |
| line_number | INTEGER | No | — | Line identity within invoice. |
| description | TEXT | No | — | Item description. |
| quantity | NUMERIC(20,6) | No | — | Recorded quantity. |
| unit_price | NUMERIC(20,6) | No | — | Recorded unit price. |
| line_amount | NUMERIC(20,4) | No | — | Recorded line net amount. |

Unique keys: (dataset_id, id); (dataset_id, invoice_id, line_number); (dataset_id, source_record_id).

Foreign keys:

- fk_invoice_items_01: (dataset_id) → dataset_generation_runs (id).
- fk_invoice_items_02: (dataset_id, invoice_id) → invoices (dataset_id, id).
- fk_invoice_items_03: (dataset_id, purchase_order_item_id) → purchase_order_items (dataset_id, id).

Indexes: ix_invoice_items_01 (dataset_id); ix_invoice_items_02 (dataset_id, invoice_id); ix_invoice_items_03 (dataset_id, purchase_order_item_id).

Checks: line_number: `line_number > 0`; finite_quantity: `quantity > '-Infinity'::numeric AND quantity < 'Infinity'::numeric`; finite_unit_price: `unit_price > '-Infinity'::numeric AND unit_price < 'Infinity'::numeric`; finite_line_amount: `line_amount > '-Infinity'::numeric AND line_amount < 'Infinity'::numeric`.

## payments

Recorded payments only; no bank execution capability.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| payment_reference | VARCHAR(120) | No | — | Business payment reference. |
| vendor_id | UUID | No | — | Recorded payee. |
| bank_account_history_id | UUID | Yes | — | Optional historical bank-record association. |
| account_token | VARCHAR(160) | No | — | Actual synthetic destination token. |
| created_by_id | UUID | Yes | — | Employee creating the payment. |
| executed_at | TIMESTAMP WITH TIME ZONE | Yes | — | Observed execution time. |
| amount | NUMERIC(20,4) | No | — | Recorded payment amount. |
| currency | VARCHAR(3) | No | — | Payment currency. |
| status | VARCHAR(8) | No | 'pending' | Source payment state. |

Unique keys: (dataset_id, id); (dataset_id, source_record_id).

Foreign keys:

- fk_payments_01: (dataset_id) → dataset_generation_runs (id).
- fk_payments_02: (dataset_id, vendor_id) → vendors (dataset_id, id).
- fk_payments_03: (dataset_id, bank_account_history_id) → vendor_bank_account_history (dataset_id, id).
- fk_payments_04: (dataset_id, created_by_id) → employees (dataset_id, id).

Indexes: ix_payments_01 (dataset_id); ix_payments_02 (dataset_id, vendor_id); ix_payments_03 (dataset_id, bank_account_history_id); ix_payments_04 (dataset_id, created_by_id); ix_payments_05 (dataset_id, executed_at).

Checks: finite_amount: `amount > '-Infinity'::numeric AND amount < 'Infinity'::numeric`; currency_iso: `currency ~ '^[A-Z]{3}$'`; status_enum: `status IN ('pending', 'executed', 'reversed', 'failed')`.

## payment_allocations

Many-to-many settlement of invoices by payments.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| payment_id | UUID | No | — | Payment allocated. |
| invoice_id | UUID | No | — | Invoice settled. |
| amount | NUMERIC(20,4) | No | — | Allocated payment-currency amount; overpayment remains testable. |

Unique keys: (dataset_id, id); (dataset_id, payment_id, invoice_id); (dataset_id, source_record_id).

Foreign keys:

- fk_payment_allocations_01: (dataset_id) → dataset_generation_runs (id).
- fk_payment_allocations_02: (dataset_id, payment_id) → payments (dataset_id, id).
- fk_payment_allocations_03: (dataset_id, invoice_id) → invoices (dataset_id, id).

Indexes: ix_payment_allocations_01 (dataset_id); ix_payment_allocations_02 (dataset_id, payment_id); ix_payment_allocations_03 (dataset_id, invoice_id).

Checks: finite_amount: `amount > '-Infinity'::numeric AND amount < 'Infinity'::numeric`.

## expense_claims

Employee expense claims for approval/duplicate controls.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| employee_id | UUID | No | — | Claiming employee. |
| department_id | UUID | No | — | Charged cost center. |
| vendor_id | UUID | Yes | — | Optional vendor. |
| claim_number | VARCHAR(100) | No | — | Business claim number. |
| expense_date | DATE | No | — | Source expense date. |
| submitted_at | TIMESTAMP WITH TIME ZONE | Yes | — | Submission time. |
| description | TEXT | No | — | Claim explanation. |
| amount | NUMERIC(20,4) | No | — | Recorded claim amount. |
| currency | VARCHAR(3) | No | — | Claim currency. |
| status | VARCHAR(9) | No | 'draft' | Claim state. |

Unique keys: (dataset_id, id); (dataset_id, source_record_id).

Foreign keys:

- fk_expense_claims_01: (dataset_id) → dataset_generation_runs (id).
- fk_expense_claims_02: (dataset_id, employee_id) → employees (dataset_id, id).
- fk_expense_claims_03: (department_id) → departments (id).
- fk_expense_claims_04: (dataset_id, vendor_id) → vendors (dataset_id, id).

Indexes: ix_expense_claims_01 (dataset_id); ix_expense_claims_02 (dataset_id, employee_id); ix_expense_claims_03 (department_id); ix_expense_claims_04 (dataset_id, vendor_id).

Checks: finite_amount: `amount > '-Infinity'::numeric AND amount < 'Infinity'::numeric`; currency_iso: `currency ~ '^[A-Z]{3}$'`; status_enum: `status IN ('draft', 'submitted', 'approved', 'rejected', 'paid')`.

## approval_records

Typed approval events with exactly one source target.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| source_record_id | VARCHAR(160) | No | — | Original ingestion record identity; not a business invoice number. |
| vendor_id | UUID | Yes | — | Approval target; exactly one typed target is required. |
| bank_account_history_id | UUID | Yes | — | Approval target; exactly one typed target is required. |
| purchase_order_id | UUID | Yes | — | Approval target; exactly one typed target is required. |
| invoice_id | UUID | Yes | — | Approval target; exactly one typed target is required. |
| payment_id | UUID | Yes | — | Approval target; exactly one typed target is required. |
| expense_claim_id | UUID | Yes | — | Approval target; exactly one typed target is required. |
| actor_id | UUID | Yes | — | Source employee approver. |
| decision | VARCHAR(8) | No | 'pending' | Recorded decision. |
| decided_at | TIMESTAMP WITH TIME ZONE | Yes | — | Effective decision time. |
| authority_amount | NUMERIC(20,4) | Yes | — | Authority at event time. |
| currency | VARCHAR(3) | Yes | — | Authority currency. |

Unique keys: (dataset_id, id); (dataset_id, source_record_id).

Foreign keys:

- fk_approval_records_01: (dataset_id) → dataset_generation_runs (id).
- fk_approval_records_02: (dataset_id, vendor_id) → vendors (dataset_id, id).
- fk_approval_records_03: (dataset_id, bank_account_history_id) → vendor_bank_account_history (dataset_id, id).
- fk_approval_records_04: (dataset_id, purchase_order_id) → purchase_orders (dataset_id, id).
- fk_approval_records_05: (dataset_id, invoice_id) → invoices (dataset_id, id).
- fk_approval_records_06: (dataset_id, payment_id) → payments (dataset_id, id).
- fk_approval_records_07: (dataset_id, expense_claim_id) → expense_claims (dataset_id, id).
- fk_approval_records_08: (dataset_id, actor_id) → employees (dataset_id, id).

Indexes: ix_approval_records_01 (dataset_id); ix_approval_records_02 (dataset_id, vendor_id); ix_approval_records_03 (dataset_id, bank_account_history_id); ix_approval_records_04 (dataset_id, purchase_order_id); ix_approval_records_05 (dataset_id, invoice_id); ix_approval_records_06 (dataset_id, payment_id); ix_approval_records_07 (dataset_id, expense_claim_id); ix_approval_records_08 (dataset_id, actor_id).

Checks: one_target: `num_nonnulls(vendor_id, bank_account_history_id, purchase_order_id, invoice_id, payment_id, expense_claim_id) = 1`; decision_enum: `decision IN ('pending', 'approved', 'rejected')`; finite_authority_amount: `authority_amount > '-Infinity'::numeric AND authority_amount < 'Infinity'::numeric`; currency_iso: `currency ~ '^[A-Z]{3}$'`.

## control_definitions

Immutable versioned control policy definitions.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| code | VARCHAR(20) | No | — | Stable control identifier, e.g. C01. |
| version | INTEGER | No | — | Definition version. |
| name | VARCHAR(200) | No | — | Control name. |
| description | TEXT | No | — | Methodology and limits. |
| parameters | JSONB | No | '{}'::jsonb | Validated policy parameters. |
| severity | VARCHAR(8) | No | — | Default exception severity. |
| is_active | BOOLEAN | No | true | Whether this version may be selected. |

Unique keys: (code, version).

Foreign keys:

None.

Indexes: PK/unique indexes only.

Checks: version_positive: `version > 0`; severity_enum: `severity IN ('low', 'medium', 'high', 'critical')`.

## control_execution_runs

Snapshot-scoped execution of one exact control-definition version.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| fingerprint | VARCHAR(64) | Yes | — | Unique content/scope/definition fingerprint; NULL only for legacy runs. |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| control_definition_id | UUID | No | — | Exact control version evaluated by this run. |
| requested_by_id | UUID | No | — | Requesting analyst. |
| status | VARCHAR(9) | No | 'queued' | Execution state. |
| as_of | TIMESTAMP WITH TIME ZONE | No | — | Fixed event-time cutoff. |
| parameters | JSONB | No | '{}'::jsonb | Pinned execution parameters. |
| idempotency_key | VARCHAR(160) | No | — | Caller-scoped retry key. |
| started_at | TIMESTAMP WITH TIME ZONE | Yes | — | Execution start. |
| completed_at | TIMESTAMP WITH TIME ZONE | Yes | — | Execution completion. |
| summary | JSONB | No | '{}'::jsonb | Coverage/outcome counts, not full result rows. |

Additional unique key: (fingerprint).

Unique keys: (dataset_id, id); (requested_by_id, idempotency_key).

Foreign keys:

- fk_control_execution_runs_01: (dataset_id) → dataset_generation_runs (id).
- fk_control_execution_runs_02: (requested_by_id) → users (id).
- fk_control_execution_runs_03: (control_definition_id) → control_definitions (id).

Indexes: ix_control_execution_runs_01 (dataset_id); ix_control_execution_runs_02 (requested_by_id); ix_control_execution_runs_03 (control_definition_id).

Checks: time_order: `completed_at IS NULL OR (started_at IS NOT NULL AND completed_at >= started_at)`; status_enum: `status IN ('queued', 'running', 'succeeded', 'failed')`.

## control_violations

Failed-control evidence, not all pass/eligibility results.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| run_id | UUID | No | — | Execution run; its control-definition version is authoritative. |
| vendor_id | UUID | Yes | — | Affected typed entity; exactly one target. |
| purchase_order_id | UUID | Yes | — | Affected typed entity; exactly one target. |
| invoice_id | UUID | Yes | — | Affected typed entity; exactly one target. |
| payment_id | UUID | Yes | — | Affected typed entity; exactly one target. |
| expense_claim_id | UUID | Yes | — | Affected typed entity; exactly one target. |
| result_key | VARCHAR(160) | No | — | Deterministic entity/group membership result key. |
| severity | VARCHAR(8) | No | — | Recorded exception severity. |
| description | TEXT | No | — | Observed versus expected condition. |
| evidence | JSONB | No | '{}'::jsonb | Safe structured source references/observations. |

Unique keys: (dataset_id, id); (dataset_id, run_id, result_key).

Foreign keys:

- fk_control_violations_01: (dataset_id) → dataset_generation_runs (id).
- fk_control_violations_02: (dataset_id, run_id) → control_execution_runs (dataset_id, id).
- fk_control_violations_03: (dataset_id, vendor_id) → vendors (dataset_id, id).
- fk_control_violations_04: (dataset_id, purchase_order_id) → purchase_orders (dataset_id, id).
- fk_control_violations_05: (dataset_id, invoice_id) → invoices (dataset_id, id).
- fk_control_violations_06: (dataset_id, payment_id) → payments (dataset_id, id).
- fk_control_violations_07: (dataset_id, expense_claim_id) → expense_claims (dataset_id, id).

Indexes: ix_control_violations_01 (dataset_id); ix_control_violations_02 (dataset_id, run_id); ix_control_violations_03 (dataset_id, vendor_id); ix_control_violations_04 (dataset_id, purchase_order_id); ix_control_violations_05 (dataset_id, invoice_id); ix_control_violations_06 (dataset_id, payment_id); ix_control_violations_07 (dataset_id, expense_claim_id).

Checks: one_target: `num_nonnulls(vendor_id, purchase_order_id, invoice_id, payment_id, expense_claim_id) = 1`; severity_enum: `severity IN ('low', 'medium', 'high', 'critical')`.

## risk_register

Identified risks for a snapshot/business unit.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| code | VARCHAR(40) | No | — | Register risk identifier. |
| department_id | UUID | No | — | Responsible department. |
| owner_id | UUID | No | — | Accountable user. |
| title | VARCHAR(200) | No | — | Risk title. |
| description | TEXT | No | — | Cause/event/impact statement. |
| status | VARCHAR(10) | No | 'open' | Treatment state. |

Unique keys: (dataset_id, id); (dataset_id, code).

Foreign keys:

- fk_risk_register_01: (dataset_id) → dataset_generation_runs (id).
- fk_risk_register_02: (department_id) → departments (id).
- fk_risk_register_03: (owner_id) → users (id).

Indexes: ix_risk_register_01 (dataset_id); ix_risk_register_02 (department_id); ix_risk_register_03 (owner_id).

Checks: status_enum: `status IN ('open', 'mitigating', 'accepted', 'closed')`.

## risk_assessments

Time-stamped human risk judgments with explicit scales.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| risk_id | UUID | No | — | Assessed risk. |
| assessed_by_id | UUID | No | — | Human assessor. |
| assessed_at | TIMESTAMP WITH TIME ZONE | No | — | Assessment effective time. |
| likelihood | SMALLINT | No | — | Inherent likelihood 1 through 5. |
| impact | SMALLINT | No | — | Inherent impact 1 through 5. |
| residual_likelihood | SMALLINT | Yes | — | Residual likelihood 1 through 5. |
| residual_impact | SMALLINT | Yes | — | Residual impact 1 through 5. |
| exposure_amount | NUMERIC(20,4) | Yes | — | Estimated exposure, not confirmed loss. |
| currency | VARCHAR(3) | Yes | — | Exposure currency. |
| rationale | TEXT | No | — | Evidence, assumptions and limitations. |

Unique keys: (dataset_id, id).

Foreign keys:

- fk_risk_assessments_01: (dataset_id) → dataset_generation_runs (id).
- fk_risk_assessments_02: (dataset_id, risk_id) → risk_register (dataset_id, id).
- fk_risk_assessments_03: (assessed_by_id) → users (id).

Indexes: ix_risk_assessments_01 (dataset_id); ix_risk_assessments_02 (dataset_id, risk_id); ix_risk_assessments_03 (assessed_by_id); ix_risk_assessments_04 (dataset_id, risk_id, assessed_at).

Checks: likelihood_scale: `likelihood BETWEEN 1 AND 5`; impact_scale: `impact BETWEEN 1 AND 5`; residual_scale: `(residual_likelihood IS NULL AND residual_impact IS NULL) OR (residual_likelihood IS NOT NULL AND residual_impact IS NOT NULL AND residual_likelihood BETWEEN 1 AND 5 AND residual_impact BETWEEN 1 AND 5)`; exposure_currency: `(exposure_amount IS NULL) = (currency IS NULL)`; finite_exposure_amount: `exposure_amount > '-Infinity'::numeric AND exposure_amount < 'Infinity'::numeric`; currency_iso: `currency ~ '^[A-Z]{3}$'`.

## risk_control_mappings

Explicit many-to-many risk/control-version coverage.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| risk_id | UUID | No | — | Covered risk. |
| control_definition_id | UUID | No | — | Exact mitigating control version. |
| rationale | TEXT | No | — | Why the control addresses the risk. |

Unique keys: (dataset_id, id); (dataset_id, risk_id, control_definition_id).

Foreign keys:

- fk_risk_control_mappings_01: (dataset_id) → dataset_generation_runs (id).
- fk_risk_control_mappings_02: (dataset_id, risk_id) → risk_register (dataset_id, id).
- fk_risk_control_mappings_03: (control_definition_id) → control_definitions (id).

Indexes: ix_risk_control_mappings_01 (dataset_id); ix_risk_control_mappings_02 (dataset_id, risk_id); ix_risk_control_mappings_03 (control_definition_id).

Checks: none beyond types/keys/nullability.

## audit_engagements

Audit scope, timing and accountable lead.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| code | VARCHAR(40) | No | — | Engagement reference. |
| title | VARCHAR(200) | No | — | Engagement title. |
| scope | TEXT | No | — | Scope and limitations. |
| lead_id | UUID | No | — | Lead auditor. |
| period_start | DATE | No | — | Review start. |
| period_end | DATE | No | — | Review end. |
| status | VARCHAR(9) | No | 'planned' | Engagement state. |

Unique keys: (dataset_id, id); (dataset_id, code).

Foreign keys:

- fk_audit_engagements_01: (dataset_id) → dataset_generation_runs (id).
- fk_audit_engagements_02: (lead_id) → users (id).

Indexes: ix_audit_engagements_01 (dataset_id); ix_audit_engagements_02 (lead_id).

Checks: period_order: `period_end >= period_start`; status_enum: `status IN ('planned', 'active', 'completed', 'cancelled')`.

## audit_findings

Human-reviewed findings and independent closure.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| engagement_id | UUID | No | — | Parent audit engagement. |
| assessment_id | UUID | Yes | — | Supporting risk assessment. |
| title | VARCHAR(200) | No | — | Finding title. |
| description | TEXT | No | — | Condition, cause and impact. |
| recommendation | TEXT | No | — | Proposed corrective action. |
| severity | VARCHAR(8) | No | — | Human severity decision. |
| status | VARCHAR(9) | No | 'open' | Review state. |
| created_by_id | UUID | No | — | Finding author. |
| owner_id | UUID | No | — | Remediation owner. |
| reviewed_by_id | UUID | Yes | — | Independent reviewer. |
| reviewed_at | TIMESTAMP WITH TIME ZONE | Yes | — | Review timestamp. |
| due_date | DATE | No | — | Remediation due date. |
| lock_version | INTEGER | No | 1 | Optimistic concurrency version. |

Unique keys: (dataset_id, id); (dataset_id, engagement_id, id).

Foreign keys:

- fk_audit_findings_01: (dataset_id) → dataset_generation_runs (id).
- fk_audit_findings_02: (dataset_id, engagement_id) → audit_engagements (dataset_id, id).
- fk_audit_findings_03: (dataset_id, assessment_id) → risk_assessments (dataset_id, id).
- fk_audit_findings_04: (created_by_id) → users (id).
- fk_audit_findings_05: (owner_id) → users (id).
- fk_audit_findings_06: (reviewed_by_id) → users (id).

Indexes: ix_audit_findings_01 (dataset_id); ix_audit_findings_02 (dataset_id, engagement_id); ix_audit_findings_03 (dataset_id, assessment_id); ix_audit_findings_04 (created_by_id); ix_audit_findings_05 (owner_id); ix_audit_findings_06 (reviewed_by_id).

Checks: independent_review: `reviewed_by_id IS NULL OR (reviewed_by_id <> created_by_id AND reviewed_by_id <> owner_id)`; closed_review: `status <> 'closed' OR (reviewed_by_id IS NOT NULL AND reviewed_at IS NOT NULL)`; lock_version: `lock_version > 0`; severity_enum: `severity IN ('low', 'medium', 'high', 'critical')`; status_enum: `status IN ('open', 'in_review', 'closed')`.

## compliance_documents

Original/public policy document versions and provenance.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| document_key | VARCHAR(160) | No | — | Logical document identity. |
| version | INTEGER | No | — | Document version. |
| title | VARCHAR(200) | No | — | Policy title. |
| source_reference | TEXT | No | — | Approved public/original source reference; never fetched automatically. |
| content_checksum | VARCHAR(64) | No | — | Content SHA-256. |
| content | TEXT | No | — | Approved source text. |
| status | VARCHAR(10) | No | 'draft' | Publication state. |
| uploaded_by_id | UUID | No | — | Ingesting administrator. |

Unique keys: (document_key, version).

Foreign keys:

- fk_compliance_documents_01: (uploaded_by_id) → users (id).

Indexes: ix_compliance_documents_01 (uploaded_by_id).

Checks: version_positive: `version > 0`; content_checksum_sha256: `content_checksum ~ '^[0-9a-f]{64}$'`; status_enum: `status IN ('draft', 'published', 'superseded')`.

## document_role_access

Normalized allowlist per document version; no grant means no access.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| document_id | UUID | No | — | Published or draft document version. |
| role_id | UUID | No | — | Allowed application role. |

Unique keys: (document_id, role_id).

Foreign keys:

- fk_document_role_access_01: (document_id) → compliance_documents (id).
- fk_document_role_access_02: (role_id) → roles (id).

Indexes: ix_document_role_access_01 (document_id); ix_document_role_access_02 (role_id).

Checks: none beyond types/keys/nullability.

## document_chunks

Policy chunks with versioned optional pgvector embeddings.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| document_id | UUID | No | — | Immutable document version. |
| chunk_index | INTEGER | No | — | Stable zero-based chunk index. |
| content | TEXT | No | — | Chunk source text. |
| content_checksum | VARCHAR(64) | No | — | Chunk SHA-256. |
| chunker_version | VARCHAR(80) | No | — | Parser/chunker version. |
| embedding_model | VARCHAR(160) | Yes | — | Provider and embedding-model version. |
| embedding_dimensions | INTEGER | Yes | — | Embedding dimensionality. |
| embedding | VECTOR | Yes | — | Optional embedding; never used for monetary arithmetic. |

Unique keys: (document_id, chunk_index).

Foreign keys:

- fk_document_chunks_01: (document_id) → compliance_documents (id).

Indexes: ix_document_chunks_01 (document_id).

Checks: chunk_index: `chunk_index >= 0`; dimensions_positive: `embedding_dimensions IS NULL OR embedding_dimensions > 0`; embedding_metadata: `embedding IS NULL OR (embedding_model IS NOT NULL AND embedding_dimensions IS NOT NULL AND vector_dims(embedding) = embedding_dimensions)`; content_checksum_sha256: `content_checksum ~ '^[0-9a-f]{64}$'`.

## evidence_records

Append-only evidence links/checksums within an audit engagement.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| engagement_id | UUID | No | — | Engagement owning this evidence. |
| finding_id | UUID | Yes | — | Optional finding in the same engagement. |
| control_violation_id | UUID | Yes | — | Supporting failed-control evidence. |
| invoice_id | UUID | Yes | — | Supporting invoice. |
| payment_id | UUID | Yes | — | Supporting payment. |
| document_chunk_id | UUID | Yes | — | Supporting versioned policy chunk. |
| collected_by_id | UUID | No | — | Collecting user. |
| title | VARCHAR(200) | No | — | Evidence label. |
| storage_key | TEXT | No | — | Owned artifact key, not an arbitrary filesystem path. |
| checksum | VARCHAR(64) | No | — | Artifact SHA-256. |

Unique keys: (dataset_id, id); (dataset_id, finding_id, id).

Foreign keys:

- fk_evidence_records_01: (dataset_id) → dataset_generation_runs (id).
- fk_evidence_records_02: (dataset_id, engagement_id) → audit_engagements (dataset_id, id).
- fk_evidence_records_03: (dataset_id, engagement_id, finding_id) → audit_findings (dataset_id, engagement_id, id).
- fk_evidence_records_04: (dataset_id, control_violation_id) → control_violations (dataset_id, id).
- fk_evidence_records_05: (dataset_id, invoice_id) → invoices (dataset_id, id).
- fk_evidence_records_06: (dataset_id, payment_id) → payments (dataset_id, id).
- fk_evidence_records_07: (document_chunk_id) → document_chunks (id).
- fk_evidence_records_08: (collected_by_id) → users (id).

Indexes: ix_evidence_records_01 (dataset_id); ix_evidence_records_02 (dataset_id, engagement_id); ix_evidence_records_03 (dataset_id, engagement_id, finding_id); ix_evidence_records_04 (dataset_id, control_violation_id); ix_evidence_records_05 (dataset_id, invoice_id); ix_evidence_records_06 (dataset_id, payment_id); ix_evidence_records_07 (document_chunk_id); ix_evidence_records_08 (collected_by_id).

Checks: checksum_sha256: `checksum ~ '^[0-9a-f]{64}$'`.

## remediation_actions

Assigned finding remediation and reviewable completion evidence.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| finding_id | UUID | No | — | Finding being remediated. |
| assigned_to_id | UUID | No | — | Responsible application user. |
| description | TEXT | No | — | Proposed action. |
| due_date | DATE | No | — | Action due date. |
| status | VARCHAR(11) | No | 'open' | Action state. |
| completed_at | TIMESTAMP WITH TIME ZONE | Yes | — | Completion time. |
| evidence_id | UUID | Yes | — | Completion evidence from the same dataset. |

Unique keys: (dataset_id, id); (dataset_id, finding_id, id).

Foreign keys:

- fk_remediation_actions_01: (dataset_id) → dataset_generation_runs (id).
- fk_remediation_actions_02: (dataset_id, finding_id) → audit_findings (dataset_id, id).
- fk_remediation_actions_03: (assigned_to_id) → users (id).
- fk_remediation_actions_04: (dataset_id, finding_id, evidence_id) → evidence_records (dataset_id, finding_id, id).

Indexes: ix_remediation_actions_01 (dataset_id); ix_remediation_actions_02 (dataset_id, finding_id); ix_remediation_actions_03 (assigned_to_id); ix_remediation_actions_04 (dataset_id, finding_id, evidence_id).

Checks: completion_evidence: `status <> 'completed' OR (completed_at IS NOT NULL AND evidence_id IS NOT NULL)`; status_enum: `status IN ('open', 'in_progress', 'in_review', 'completed')`.

## management_responses

Append-only management responses and optional action references.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Immutable source snapshot / dataset generation run. |
| finding_id | UUID | No | — | Finding addressed. |
| remediation_action_id | UUID | Yes | — | Optional action for this same finding. |
| author_id | UUID | No | — | Responding application user. |
| response | TEXT | No | — | Management explanation/commitment. |
| responded_at | TIMESTAMP WITH TIME ZONE | No | — | Response timestamp. |

Unique keys: (dataset_id, id).

Foreign keys:

- fk_management_responses_01: (dataset_id) → dataset_generation_runs (id).
- fk_management_responses_02: (dataset_id, finding_id) → audit_findings (dataset_id, id).
- fk_management_responses_03: (dataset_id, finding_id, remediation_action_id) → remediation_actions (dataset_id, finding_id, id).
- fk_management_responses_04: (author_id) → users (id).

Indexes: ix_management_responses_01 (dataset_id); ix_management_responses_02 (dataset_id, finding_id); ix_management_responses_03 (dataset_id, finding_id, remediation_action_id); ix_management_responses_04 (author_id).

Checks: none beyond types/keys/nullability.

## model_registry

Logical ML model identities.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| name | VARCHAR(120) | No | — | Stable unique model name. |
| description | TEXT | No | — | Purpose and limitations. |

Unique keys: (name).

Foreign keys:

None.

Indexes: PK/unique indexes only.

Checks: none beyond types/keys/nullability.

## model_versions

Approved artifact/feature lineage; registry metadata never executes artifacts.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| model_id | UUID | No | — | Logical registered model. |
| version | INTEGER | No | — | Model version. |
| training_dataset_id | UUID | No | — | Training snapshot. |
| submitted_by_id | UUID | No | — | Submitting analyst. |
| approved_by_id | UUID | Yes | — | Independent approving auditor. |
| approved_at | TIMESTAMP WITH TIME ZONE | Yes | — | Promotion approval time. |
| status | VARCHAR(10) | No | 'registered' | Governance state. |
| artifact_key | TEXT | No | — | Trusted artifact location key. |
| artifact_checksum | VARCHAR(64) | No | — | Artifact SHA-256. |
| feature_schema | JSONB | No | — | Versioned input feature contract. |
| mlflow_run_id | VARCHAR(160) | Yes | — | Experiment lineage reference. |

Unique keys: (model_id, version).

Foreign keys:

- fk_model_versions_01: (model_id) → model_registry (id).
- fk_model_versions_02: (training_dataset_id) → dataset_generation_runs (id).
- fk_model_versions_03: (submitted_by_id) → users (id).
- fk_model_versions_04: (approved_by_id) → users (id).

Indexes: ix_model_versions_01 (model_id); ix_model_versions_02 (training_dataset_id); ix_model_versions_03 (submitted_by_id); ix_model_versions_04 (approved_by_id).

Checks: version_positive: `version > 0`; independent_approval: `approved_by_id IS NULL OR approved_by_id <> submitted_by_id`; approved_evidence: `status <> 'approved' OR (approved_by_id IS NOT NULL AND approved_at IS NOT NULL)`; status_enum: `status IN ('registered', 'approved', 'retired', 'rejected')`; artifact_checksum_sha256: `artifact_checksum ~ '^[0-9a-f]{64}$'`.

## model_evaluations

Frozen dataset/model evaluation metadata; no performance claims implied.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| model_version_id | UUID | No | — | Evaluated immutable model version. |
| dataset_id | UUID | No | — | Evaluation snapshot. |
| split_checksum | VARCHAR(64) | No | — | Holdout/split manifest hash. |
| metrics | JSONB | No | — | Model metrics; not authoritative financial amounts. |
| evaluated_by_id | UUID | No | — | Responsible evaluator. |
| evaluated_at | TIMESTAMP WITH TIME ZONE | No | — | Evaluation time. |
| status | VARCHAR(13) | No | — | Evaluation decision. |

Unique keys: PK only.

Foreign keys:

- fk_model_evaluations_01: (model_version_id) → model_versions (id).
- fk_model_evaluations_02: (dataset_id) → dataset_generation_runs (id).
- fk_model_evaluations_03: (evaluated_by_id) → users (id).

Indexes: ix_model_evaluations_01 (model_version_id); ix_model_evaluations_02 (dataset_id); ix_model_evaluations_03 (evaluated_by_id).

Checks: split_checksum_sha256: `split_checksum ~ '^[0-9a-f]{64}$'`; status_enum: `status IN ('pass', 'warning', 'fail', 'not_evaluated')`.

## drift_reports

Baseline/observed dataset comparison for a model version.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| model_version_id | UUID | No | — | Monitored model version. |
| baseline_dataset_id | UUID | No | — | Reference distribution snapshot. |
| observed_dataset_id | UUID | No | — | Observed distribution snapshot. |
| metrics | JSONB | No | — | Distribution statistics and thresholds. |
| reported_at | TIMESTAMP WITH TIME ZONE | No | — | Evaluation timestamp. |
| status | VARCHAR(13) | No | — | Drift outcome. |

Unique keys: PK only.

Foreign keys:

- fk_drift_reports_01: (model_version_id) → model_versions (id).
- fk_drift_reports_02: (baseline_dataset_id) → dataset_generation_runs (id).
- fk_drift_reports_03: (observed_dataset_id) → dataset_generation_runs (id).

Indexes: ix_drift_reports_01 (model_version_id); ix_drift_reports_02 (baseline_dataset_id); ix_drift_reports_03 (observed_dataset_id).

Checks: status_enum: `status IN ('pass', 'warning', 'fail', 'not_evaluated')`.

## audit_logs

Append-only safe security/action metadata, outside source dataset immutability.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| actor_id | UUID | Yes | — | Application actor, null for unauthenticated/system events. |
| actor_role | VARCHAR(7) | Yes | — | Role snapshot at action time, not the actor current role. |
| dataset_id | UUID | Yes | — | Optional affected snapshot. |
| action | VARCHAR(120) | No | — | Safe action code. |
| object_type | VARCHAR(80) | No | — | Object category; logging reference, not evidence ownership. |
| object_id | UUID | Yes | — | Optional object identity snapshot. |
| request_id | UUID | No | — | Request/job correlation. |
| outcome | VARCHAR(7) | No | — | Action outcome. |
| safe_metadata | JSONB | No | '{}'::jsonb | Allowlisted metadata only; never passwords/tokens/prompts. |

Unique keys: PK only.

Foreign keys:

- fk_audit_logs_01: (actor_id) → users (id).
- fk_audit_logs_02: (dataset_id) → dataset_generation_runs (id).

Indexes: ix_audit_logs_01 (actor_id); ix_audit_logs_02 (dataset_id); ix_audit_logs_03 (created_at); ix_audit_logs_04 (request_id).

Checks: safe_metadata_object: `jsonb_typeof(safe_metadata) = 'object'`; actor_role_snapshot: `actor_id IS NULL OR actor_role IS NOT NULL`; actor_role_enum: `actor_role IN ('admin', 'analyst', 'auditor', 'viewer')`; outcome_enum: `outcome IN ('success', 'denied', 'failure')`.

## application_settings

Versioned nonsecret application policy settings.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| namespace | VARCHAR(80) | No | — | Owning module. |
| key | VARCHAR(120) | No | — | Setting key; secrets do not belong here. |
| value | JSONB | No | — | Nonsecret typed policy value. |
| version | INTEGER | No | 1 | Optimistic update version. |
| updated_by_id | UUID | No | — | Last updating user. |

Unique keys: (namespace, key).

Foreign keys:

- fk_application_settings_01: (updated_by_id) → users (id).

Indexes: ix_application_settings_01 (updated_by_id).

Checks: version_positive: `version > 0`.

## control_exception_reviews

Append-only human dispositions; no source exception or evidence edits. Common UUID/timestamps apply; updates are denied to runtime credentials.

| Column | PostgreSQL type | Nullable | Default | Meaning |
| --- | --- | --- | --- | --- |
| dataset_id | UUID | No | — | Scope inherited through composite violation FK. |
| violation_id | UUID | No | — | Reviewed control exception. |
| reviewer_id | UUID | No | — | Independent active auditor, checked by service. |
| decision | VARCHAR(30) | No | — | confirmed, dismissed or needs_information. |
| rationale | TEXT | No | — | Trimmed nonempty review rationale, at most 2000 characters. |

Unique keys: PK only.

Foreign keys: (dataset_id,violation_id) → control_violations(dataset_id,id); reviewer_id → users(id), both RESTRICT.

Indexes: ix_control_reviews_violation(dataset_id,violation_id,created_at), ix_control_reviews_reviewer(reviewer_id).

Checks: allowed decision; rationale length 1–2000. Prior-review concurrency and author independence are service checks; no claim that a database owner cannot alter history.

## ingestion_uploads

| Column | Type | Meaning / integrity |
| --- | --- | --- |
| dataset_id | UUID FK | Ready reference snapshot → dataset_generation_runs.id; RESTRICT |
| uploaded_by_id | UUID FK | Uploading active admin/analyst → users.id |
| department_id | nullable UUID FK | users' department scope → departments.id; null is admin organization scope |
| filename | varchar(160) | Plain source name; never used as filesystem path |
| format | varchar(8) | csv or xlsx CHECK |
| file_hash | varchar(64) | Lowercase SHA-256 CHECK of exact original bytes |
| content | bytea | Immutable original bytes; 1–5,242,880-byte CHECK |
| manifest | jsonb object | Headers, size/count, parser/code versions, reference checksum, transformation history; CHECK object |
| rows | jsonb array | Original parsed string values, source row order; CHECK 1–10,000 rows |

Indexes ix_ingestion_uploads_01–03: dataset_id, uploaded_by_id, department_id respectively. All three FKs have matching view-only associations. No duplicate-upload uniqueness: repeat submissions are retained separately. Application daily quota is 50 uploads/user. Common UUID PK/timestamps apply; runtime cannot UPDATE/DELETE.

## quality_validation_runs

| Column | Type | Meaning / integrity |
| --- | --- | --- |
| upload_id | UUID FK | ingestion_uploads.id; RESTRICT |
| requested_by_id | UUID FK | users.id; active admin/analyst request |
| fingerprint | varchar(64) UNIQUE | SHA-256 CHECK; source ID/hash + effective policy + version + reference/code hashes |
| report | jsonb object | CHECK object; immutable per-rule/dimension counts, scores, coverage, exceptions, duration and provenance |

Indexes ix_quality_validation_runs_01–02: upload_id and requested_by_id. Unique uq_quality_validation_fingerprint prevents unchanged replay duplication; advisory transaction lock serializes publication. Both FKs have view-only associations. JSON amounts/scores are decimal strings, not currency floats. Runtime cannot UPDATE/DELETE.

## quality_exception_reviews

| Column | Type | Meaning / integrity |
| --- | --- | --- |
| run_id | UUID FK | quality_validation_runs.id; RESTRICT |
| reviewer_id | UUID FK | users.id; independent auditor |
| row_number | integer | Original logical row (header = 1); CHECK 2–10,001; service verifies it is an exception |
| decision | varchar(40) | CHECK confirmed_invalid / accepted_for_investigation / needs_information |
| rationale | text | CHECK trimmed length 1–2,000 |

Indexes ix_quality_exception_reviews_01–02: run_id and reviewer_id. Both FKs have view-only associations. Append-only decisions use serialized latest-review checks; reviews never modify rows or scores and do not authorize payment. Common timestamps record history; runtime cannot UPDATE/DELETE.

## anomaly_scoring_runs

Migration 0007; mutable queue state with immutable source/model fingerprints by service contract. Record fields: id UUID PK, created_at/updated_at TIMESTAMPTZ. dataset_id UUID FK dataset_generation_runs, model_version_id UUID FK model_versions, requested_by_id UUID FK users, department_id nullable UUID FK departments. Each FK has its matching ix_anomaly_scoring_runs_01–04 index; all deletes RESTRICT. fingerprint VARCHAR(64) SHA-256, globally unique uq_anomaly_scoring_fingerprint. status VARCHAR(16): queued/succeeded/failed. parameters JSONB object contains sorted invoice UUIDs (1–1000, 20 with explanations), algorithm, pinned source/model checksums. result JSONB object contains ordered IDs, scores, flags, initial review statuses, optional explanations or a safe failure. Four checks: fingerprint, status, parameters object, result object. No currency ledger values stored as float; model scores/contributions are nonfinancial numeric outputs. The owning service checks dataset-qualified invoice membership; JSON source IDs are not individual FKs. One pending request per actor is serialized by advisory lock. Runtime UPDATE remains necessary for worker publication; a compromised runtime role could alter job results, so this table is not tamper-proof evidence.

## anomaly_reviews

Migration 0007, append-only runtime permissions. Record fields id UUID PK, created_at/updated_at TIMESTAMPTZ. run_id UUID FK anomaly_scoring_runs, reviewer_id UUID FK users, invoice_id UUID FK invoices, RESTRICT deletion. Each FK has ix_anomaly_reviews_01–03. decision VARCHAR(40) allowlist: dismissed/needs_information/escalated_for_investigation; rationale TEXT trimmed 1–2000 characters (two checks). Service verifies the invoice belongs to this run/dataset and was flagged, independent auditor identity, department scope, and optimistic previous-review UUID under advisory lock. Reviews never change scores or confirm fraud. Historical rows remain retained; current disposition is latest created_at/id for each run/invoice. No new unique constraint.

## risk_policies

0008: id UUID PK and common timestamps. version INTEGER positive/global unique uq_risk_policies_version; created_by_id UUID FK users (RESTRICT, ix_risk_policies_01). configuration JSONB object containing exactly five likelihood descriptions, five impact descriptions, three ascending severity boundaries, default appetite, category catalog and category overrides. Bounds/semantics are validated by the domain service; no default policy is silently installed. Two checks: positive version and object configuration. Runtime UPDATE/DELETE revoked; corrections create another version. Configuration is illustrative and organization-wide reference information.

## risk_change_events

0008: common UUID/timestamps; dataset_id/risk_id composite RESTRICT FK risk_register (ix_risk_change_events_01 includes version); actor_id UUID FK users (ix_02); optional dataset_id/risk_id/assessment_id composite FK risk_assessments (ix_03). version INTEGER positive, unique per dataset/risk; action VARCHAR(30) allowlist create/edit/assess/review/accept/escalate/mitigate/close/reopen/link_control/link_evidence. rationale TEXT trimmed 1–4000. before_state/after_state JSONB objects preserve profile, status, stale/escalation flags and lock version; exact scoring history remains in risk_assessments. Four checks: version, action, rationale, object states. Atomic with risk mutation and audit log; runtime UPDATE/DELETE revoked. No fake historical events backfilled.

## risk_evidence_links

0008: common UUID/timestamps; dataset_id/risk_id FK risk_register, linked_by_id FK users; optional composite dataset-qualified FKs violation_id/control_violations, evidence_id/evidence_records, anomaly_run_id/anomaly_scoring_runs, invoice_id/invoices. All RESTRICT; ix_risk_evidence_links_01–06 cover the six FK prefixes. kind VARCHAR(16) note/control/audit/anomaly, description TEXT 1–4000, checksum VARCHAR(64) SHA-256, snapshot JSONB object. Four checks: exact target by kind (anomaly requires run+invoice), checksum, snapshot object, nonblank bounded description. Service verifies department, flagged membership and safe evidence scope before preserving a snapshot. Notes are explicit human statements, not independently validated evidence. Runtime UPDATE/DELETE revoked; source alerts/records never changed. No file fetching or new file-upload capability.

### ERM extensions to existing risk tables (0008)

risk_register adds policy_id nullable UUID FK risk_policies (ix_risk_register_04), created_by_id nullable UUID FK users (ix_05), category VARCHAR(40), business_process VARCHAR(160), root_cause/mitigation_strategy TEXT, review_date DATE, appetite_limit NUMERIC(8,4), lock_version INTEGER NOT NULL default 1, assessment_stale BOOLEAN NOT NULL default true, escalated BOOLEAN NOT NULL default false. Context fields are nullable only to preserve legacy rows; new API profiles require complete context. ix_06 covers department_id/review_date. Two checks enforce positive lock_version and 0–25 appetite. Owner/source department FKs remain unchanged. Register code/UUID and four lifecycle statuses are preserved.

risk_assessments adds nullable policy_id UUID FK risk_policies (ix_risk_assessments_05), register_version INTEGER, financial_impact/operational_impact SMALLINT, effectiveness NUMERIC(5,4), inherent_score SMALLINT, residual_score NUMERIC(8,4), details JSONB. All are SQL NULL for unadopted legacy assessments, or all present for a scored assessment. New unique constraints uq_risk_assessments_02 (dataset/risk/id) and _03 (dataset/risk/register_version) protect event ownership and assessment version. Three checks: positive version when present, complete object scoring bundle versus all-new-fields-null legacy state, and 1–5 impact dimensions/max-impact/0–1 effectiveness/inherent product/exact residual formula/0–25 residual/nonnegative optional exposure. Existing NUMERIC(20,4) exposure_amount and currency pairing remain; no guessed effectiveness or formula result is backfilled. Legacy residual_likelihood/residual_impact remain for compatibility; new scalar scoring leaves both NULL and never fabricates residual heatmap coordinates. details freezes score, policy definitions, context, control-version IDs and evidence IDs. Assessment UPDATE/DELETE is now revoked.

risk_control_mappings retains its existing schema and uniqueness; runtime UPDATE/DELETE is newly revoked to preserve linked control-version history. anomaly_scoring_runs gains uq_anomaly_scoring_runs_dataset_id (dataset_id,id) to support the dataset-qualified evidence FK. No existing model or source financial columns are changed.

## audit_assignments

0009: common UUID PK/timestamps. dataset_id/engagement_id composite FK audit_engagements, auditor_id UUID FK users; RESTRICT; ix_audit_assignments_01/02 cover both FK prefixes. uq_audit_assignments_member is unique per dataset/engagement/auditor. active BOOLEAN NOT NULL default true; assignment/revocation are lead/admin actions recorded in audit_workflow_events. New assignments require current active same-department auditor; inactive/moved users can be revoked without inventing current authorization. At most 100 assignment rows by service contract. Lead assignment cannot be revoked. Department and role are rechecked through the trusted principal; table membership alone never creates a role.

## evidence_attachments

0009: common UUID PK/timestamps. evidence_id UUID FK evidence_records RESTRICT, globally unique uq_evidence_attachments_evidence, explicit ix_evidence_attachments_01. filename VARCHAR(160), media_type VARCHAR(64), purpose VARCHAR(16), content BYTEA, all NOT NULL. Three checks: bytes 1–5242880, media_type text/plain or text/csv, purpose support/remediation/validation. File SHA-256, original size/parser/version/malware-not-scanned metadata and uploader identity are preserved in the owning EvidenceRecord checksum/snapshot/collected_by_id. Original bytes remain unchanged, immutable-by-application/runtime grants; no path supplied by caller is opened. Download rehashes bytes and forces attachment/octet-stream/nosniff. No malware-clean or PDF/Excel support claim.

## audit_workflow_events

0009: common UUID PK/timestamps. dataset_id/engagement_id FK engagement, optional dataset/engagement/finding_id FK finding, optional dataset/finding/task_id FK remediation action, actor_id FK users; all RESTRICT, ix_audit_workflow_events_01–04 cover FK prefixes (_01 includes version). version INTEGER positive and unique per dataset/engagement/version. action VARCHAR(40), rationale TEXT 1–4000, changes JSONB object, all required. Four checks: version, task requires finding, rationale and object changes. changes preserves before/after status/profile, signed response IDs, progress/verification decisions or upload metadata. Author/time/explicit reason retained; root engagement version serializes nested mutations. UPDATE/DELETE revoked. Application immutability does not protect against a privileged operator or compromised mutable source rows.

### Audit extensions to existing tables (0009)

AuditEngagement adds department_id nullable UUID FK departments (ix_audit_engagements_03), objectives TEXT, business_processes JSONB, lock_version INTEGER NOT NULL default 1 and workflow_version nullable INTEGER. Two checks enforce positive version and complete v1 department/objectives/1–20 process-array context. New creation requires active department, ready dataset, valid period order and an assigned active auditor lead; legacy context stays unknown.

AuditFinding adds source_violation_id UUID with dataset-qualified FK control_violations (ix_audit_findings_07), closure_evidence_id UUID with composite (dataset_id,id,closure_evidence_id) FK evidence_records(dataset_id,finding_id,id) (ix_08, use_alter breaks the metadata cycle), criteria/root_cause/business_consequence/exposure_basis TEXT, financial_exposure NUMERIC(20,4), exposure_currency VARCHAR(3), workflow_version INTEGER, all nullable for legacy preservation. uq_audit_findings_source prevents duplicate source-violation conversion per engagement/dataset. Five new checks: amount/currency pairing, finite nonnegative amount, uppercase currency, v1 report context and closure evidence. Existing independent-review/closure/lock constraints remain. The status column widens from VARCHAR(9) to VARCHAR(23) to match the new enum before transitions. The status CHECK now permits draft/under_review/approved/remediation_in_progress/validation/closed plus legacy open/in_review; default becomes draft. New APIs serialize description as condition, severity as risk_rating, owner_id as control_owner_id and due_date as deadline. Unknown estimate requires explicit null amount/currency with an exposure basis, never zero inferred from absence.

EvidenceRecord adds kind VARCHAR(16) (control/attachment, nullable legacy) and snapshot JSONB (object, nullable legacy), two checks. SHA-256 is original attachment bytes or canonical control snapshot. Existing collector/dataset/finding/source FKs and runtime append-only grants remain. File metadata includes captured_engagement_version, filename, measured size, purpose, MIME/parser version and malware_scan=not_performed; owner ID/timestamps remain relational.

RemediationAction adds nullable workflow_version INTEGER, progress_percent SMALLINT, submitted_at TIMESTAMPTZ, verified_by_id UUID FK users (ix_remediation_actions_05), verified_at TIMESTAMPTZ. Two checks enforce v1 0–100 progress and completed-task independent verification: 100%, original evidence/submission, nonnull verifier/time, verification not before submission, and verifier different from assignee. Legacy progress/verification remain unknown rather than guessed zero. Existing completed_at/evidence checks remain. Progress/history changes append to AuditWorkflowEvent; there is no duplicate task-progress table. ManagementResponse schema/grants remain unchanged and responses never overwrite earlier signed text.

## auth_sessions

Authentication boundary, outside synthetic datasets. `id` UUID PK; `user_id` required FK users.id / RESTRICT / indexed; `csrf_hash` SHA-256 hex of random CSRF secret (not an auth credential); `expires_at` absolute UTC expiry after `created_at`; `revoked_at` nullable UTC. Standard Record timestamps. Checked on each protected request. Session IDs are random UUIDs, never role claims.

## refresh_tokens

`id` UUID PK, standard Record timestamps; `session_id` required indexed FK auth_sessions.id / RESTRICT; `token_hash` unique 64-character SHA-256 hex of a 256-bit random opaque token; `expires_at` UTC after creation; `used_at` nullable UTC. Retain consumed hashes until the whole family expires for replay detection. Raw tokens never enter SQL, logs, reports or source.

## login_buckets

`id` UUID PK, standard Record timestamps; `bucket_key` unique HMAC-SHA-256 pseudonym including 15-minute window and rate-limit namespace; `attempts` positive integer; indexed `expires_at` UTC. No raw address/email. Atomic PostgreSQL UPSERT, opportunistic expired-window cleanup. No FK: counters deliberately do not reveal account existence.

Identity extension in revision 0010: users.is_demo is a required boolean default false; production login rejects demo identities. Role codes are unchanged; display names match Administrator, Risk Analyst, Internal Auditor and Executive Viewer.

## copilot_embeddings

Revision 0011. Standard UUID PK and UTC Record timestamps. `chunk_id` required indexed FK document_chunks.id / RESTRICT; `profile` VARCHAR(160) identifies provider/model/dimensions, indexed and unique with chunk_id; `embedding_dimensions` integer 64–3072; required pgvector `embedding` has matching dimensions and nonzero norm. Values are finite/normalized in the provider adapter. Append-only to runtime. Exact cosine ranking after authorized document filtering; no unfiltered ANN candidate pool. Original document_chunks.embedding always retains deterministic offline 256-dimensional lexical hashes.

## copilot_conversations

Standard UUID PK/UTC timestamps; `owner_id` required indexed FK users.id / RESTRICT. Only that current user can read history; administrators have no history bypass. Ownership cannot be updated/deleted by runtime; a timestamp-only UPDATE grant supports row locking. The reporting role has no grants. No user-supplied owner assignment, public sharing, title preview or persisted browser conversation cache.

## copilot_turns

Standard UUID PK/UTC timestamps; required indexed `conversation_id` FK copilot_conversations.id / RESTRICT; `question` TEXT, length 1–2000; `task` VARCHAR(40); `retrieval_profile` VARCHAR(160); `response` JSONB object with answer, mode, call metadata, citations/source excerpts, uncertainty, human-review flag and prompt/model versions. Protected user input is retained only here; no prompt/answer in logs. Facts are not appended to later prompts. Append-only runtime; reporting role denied. History is not automatically supplied to the model.

## copilot_turn_sources

Standard UUID PK/UTC timestamps. `turn_id` required indexed FK copilot_turns.id / RESTRICT; required (`document_id`, `chunk_id`) indexed composite FK document_chunks(document_id,id) / RESTRICT. Unique turn/chunk. These immutable bindings cover every retrieved context source, including abstaining/failed generations, so revocation can redact the entire saved turn before history is returned. View-only relationships navigate turn and chunk. No grant to reporting role.

Revision 0011 extends compliance_documents with nullable department FK/index, filename, MIME, original bounded bytes, parser/page/security metadata JSON, category, sensitivity, external_allowed default false and ingestion_version. The context CHECK requires complete v1 metadata; legacy rows stay null and are excluded from copilot retrieval. Restricted documents cannot opt into external processing. content_checksum is the original file SHA-256; content is extracted page text joined by form-feed. Document content/metadata stay immutable; status is the existing mutable column. document_role_access remains the normalized mutable role grant table; ACL service serializes grants through the parent document lock.

Document chunks add page_number, section, char_start/char_end (page-local Unicode character offsets), pair unique(document_id,id) and all-null legacy versus valid new offsets CHECK. SHA-256 covers the exact chunk text. Chunker version and offsets never imply OCR completeness or policy truth. New embedding/history tables use Python onupdate timestamp declarations. Only conversations have a timestamp-only UPDATE grant for row locking; turn/source/embedding data remain append-only.

## model_governance

Revision 0012. Original illustrative AI governance; not a certification record. Shared UUID/time fields follow the dictionary conventions.

| Column | PostgreSQL declaration |
| --- | --- |
| model_version_id | UUID NOT NULL |
| owner_id | UUID NOT NULL |
| department_id | UUID NOT NULL |
| state | VARCHAR(24) NOT NULL |
| revision | INTEGER NOT NULL |
| card | JSONB NOT NULL |
| policy | JSONB NOT NULL |
| next_review | DATE |
| approved_digest | VARCHAR(64) |

Foreign keys (all ON DELETE RESTRICT):

- `model_version_id` → `model_versions.id`.
- `owner_id` → `users.id`.
- `department_id` → `departments.id`.

Indexes: `ix_model_governance_01`, `ix_model_governance_02`, `ix_model_governance_03`.

Unique constraints: model_version_id.

Checks: state, revision, card, policy, digest, approval. See frozen migration for exact expressions.

## model_governance_events

Revision 0012. Original illustrative AI governance; not a certification record. Shared UUID/time fields follow the dictionary conventions.

| Column | PostgreSQL declaration |
| --- | --- |
| governance_id | UUID NOT NULL |
| actor_id | UUID NOT NULL |
| revision | INTEGER NOT NULL |
| action | VARCHAR(64) NOT NULL |
| rationale | TEXT NOT NULL |
| snapshot | JSONB NOT NULL |

Foreign keys (all ON DELETE RESTRICT):

- `governance_id` → `model_governance.id`.
- `actor_id` → `users.id`.

Indexes: `ix_model_governance_events_01`, `ix_model_governance_events_02`.

Unique constraints: (governance_id, revision).

Checks: revision, snapshot. See frozen migration for exact expressions.

## model_issues

Revision 0012. Original illustrative AI governance; not a certification record. Shared UUID/time fields follow the dictionary conventions.

| Column | PostgreSQL declaration |
| --- | --- |
| governance_id | UUID NOT NULL |
| owner_id | UUID NOT NULL |
| opened_by_id | UUID NOT NULL |
| closed_by_id | UUID |
| kind | VARCHAR(16) NOT NULL |
| severity | VARCHAR(16) NOT NULL |
| status | VARCHAR(16) NOT NULL |
| title | VARCHAR(200) NOT NULL |
| details | JSONB NOT NULL |
| due_date | DATE NOT NULL |

Foreign keys (all ON DELETE RESTRICT):

- `governance_id` → `model_governance.id`.
- `owner_id` → `users.id`.
- `opened_by_id` → `users.id`.
- `closed_by_id` → `users.id`.

Indexes: `ix_model_issues_01`, `ix_model_issues_02`, `ix_model_issues_03`, `ix_model_issues_04`.

Unique constraints: none beyond UUID PK.

Checks: kind, severity, status, details, closure, title. See frozen migration for exact expressions.

## Analytical view fields

Revision 0014 adds `bi_transaction_analysis`, `bi_control_effectiveness`, `bi_risk_assessment`, `bi_audit_findings`, and `bi_remediation_tracking`. They project typed identifiers, dates, statuses, NUMERIC amounts and recorded scores from source tables. `gross_amount` is invoice face value at one-header grain; `financial_exposure` is a separately recorded finding estimate; `exposure_amount` is a separate risk-assessment estimate. These measures are not additive across facts. `has_control_exception` is an existence flag, and `is_overdue` is computed at query time from current date. Control-run counts come from the stored run summary, not recalculated individual passes. See [POWER_BI_GUIDE.md](docs/audit/POWER_BI_GUIDE.md) for exact grain and relationships.

## Revision 0015

No column or grain changes. The reporting role can query the five cross-department analytical views. It loses SELECT on the application tables, including user, session, evidence and audit data. Per-user release still requires the scoped API or separate BI security.

## employee_identity_events

One immutable source-system access change per employee and effective UTC instant. The composite dataset and employee reference prevents cross-dataset linkage. `identity_ref` is an opaque source identifier, never a credential. `is_active` applies from `effective_at` to the next event. Earlier dates have unknown coverage. `source_record_id` identifies the imported row. `id`, `created_at` and `updated_at` follow the standard record convention. No reporting-role grant.

## report_snapshots

One private job per actor and hashed idempotency key. UUID primary key, actor and dataset foreign keys, origin request UUID, creation and update times. JSON payload holds approved request parameters and origin scope. State is queued, ready or failed. Ready rows carry bounded binary content and a SHA-256 checksum. Treat as sensitive audit evidence with the same backup and retention controls as findings.
