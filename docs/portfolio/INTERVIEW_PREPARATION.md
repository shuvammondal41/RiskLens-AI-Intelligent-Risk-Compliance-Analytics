# RiskLens AI interview preparation

Use this as an independent portfolio example. The numbers come from [project metrics](../../PROJECT_METRICS.md). The walkthrough uses 120 records and the research run uses 100,000. Keep those populations separate.

## Audit planning and business judgment

1. **What business problem did you address?** Accounts payable evidence spans orders, receipts, invoices, approvals and settlements. I built a way to trace those relationships and distinguish an investigative lead from an approved finding.
2. **Who was the client?** Northstar Demo Services is a fictional shared-services scenario. I used synthetic data and original example policies.
3. **How did you establish population completeness?** I compared the generated manifest and CSV records with committed counts, direct SQL sums, the authenticated dashboard and the text of a generated audit PDF.
4. **What is one financial transaction?** A posted invoice header in the specified dataset and period. Several line items or payments can relate to that one invoice.
5. **Why are there two vendor counts?** The master contains 500 vendors. Only 499 occur on posted invoices. The denominator must match the question.
6. **Which finding would you investigate first?** I would trace the 312 missing-order signals to procurement authority and documented exemptions. The SQL and worker ID sets agree, so I have a reproducible starting population.
7. **Does a missing order prove unauthorized spending?** No. An approved exemption, delayed linkage or incomplete integration could explain it. I would request evidence from the process owner.
8. **How would you communicate the USD 28.18 million figure?** It is the rounded gross value of distinct flagged obligations. A loss estimate would require confirmed overpayments, credits, reversals and recovery evidence.
9. **How would you validate completeness beyond this demonstration?** Obtain an independent source-system control total by entity, period and currency. Reconcile exclusions, rejected rows and late adjustments before relying on the population.
10. **How would you measure time saved?** Define identical scope, evidence requirements and review quality. Measure representative manual and automated workflows including investigation and rework. No such baseline was available here.

## Control design and testing

11. **Are these preventive or detective controls?** The implemented rules inspect existing records. They are detective tests even when they assess a preventive policy such as prior approval.
12. **What makes two invoices duplicate candidates?** RC-001 groups by vendor, trimmed case-folded invoice reference, currency and Decimal gross amount. Matching group members are flagged for investigation.
13. **Why do 624 duplicate flags not mean 624 excess payments?** The rule can flag both the original and the repeat. A flagged invoice might never have settled.
14. **How is RC-003 independently checked?** A SQL left join matches posted invoices to purchase orders within the same dataset. The benchmark compares the complete sorted invoice-ID set with persisted worker violations.
15. **Are all controls written in SQL?** No. Twenty registered Python rules evaluate indexed snapshots of PostgreSQL records. The separate scale SQL comparison covers RC-003.
16. **How does a three-way match fail?** RC-006 compares order and invoice lines against cumulative quantities, net receipts and configured tolerances. A missing order prevents evaluation and is handled separately by RC-003.
17. **Why did RC-006 miss half its references?** The original line-only rule missed 312 header changes. Checking billed line totals against net caught all 624 references on the new ledger.
18. **What if comparison data is absent?** Mark coverage unknown. RC-013 now has synthetic payroll tokens. RC-020 uses source identity history at activity time.
19. **Can a successful execution have no coverage?** Yes. The earlier ledger lacked two populations. The new ledger had evaluable observations on all 20 rules, with exclusions still disclosed.
20. **How were the two control metrics calculated?** For 16 supported recipe mappings precision is 5,713/5,882 and recall is 5,713/5,834. A separate native-target comparison to SQL covered all 20 rules.
21. **Why are the 169 extra detections provisional?** The injection recipes do not describe every valid policy exception. Additional results require independent review.
22. **How do you avoid double-counting gross exposure?** Resolve payments and orders to eligible invoice IDs. Deduplicate by obligation type, identity and currency. Expense claims retain separate keys.
23. **Can the executive dashboard exposure differ from the control portfolio?** Yes. The dashboard uses direct invoice-target violations from eligible successful runs. Portfolio exposure also maps indirect targets and includes expenses.
24. **Which KRIs are implemented?** K01 through K15 cover duplication, onboarding, authority, matching, split purchases, settlement, outstanding and excess payments, and vendor risk and concentration. The three latest-run diagnostics remain separate.
25. **Why can the missing-order indicator initially be unavailable?** The dashboard filters jobs by completion date. A control executed today over 2025 invoices falls outside a dashboard ending in 2025.

## Architecture, data and access

26. **Why store both dataset and record identifiers?** Cross-table joins and authorization must preserve the dataset boundary. An identifier alone cannot establish permission to inspect the record.
27. **How do you avoid multiplying totals when a payment covers several invoices?** Aggregate posted headers at their own grain. Use allocation links for investigation and deduplicate invoice obligations before calculating exposure.
28. **Why use Decimal and text representations of money?** Decimal preserves source precision. Returning monetary strings lets the frontend format digits without introducing JavaScript binary floating-point rounding.
29. **What does the server paginate?** The transactions API applies scope, filters, search, offset and limit before returning the page. The benchmark requests 50 records at offset 50,000.
30. **When would you replace offset pagination?** If deep pages or concurrent changes cause unacceptable latency or unstable results, I would benchmark a cursor using an indexed sort key and unique tie-breaker.
31. **How are concurrent workers separated?** A worker selects a queued job using row locking with SKIP LOCKED. Publication and audit updates commit together. A second worker can process another unlocked job.
32. **Why increment the control version after an engine fix?** Stored definitions bind a code hash. Reusing the same version with changed implementation bytes would conflict with retained descriptions and undermine reproducibility.
33. **How does the project test migrations?** Disposable PostgreSQL databases run Alembic upgrades and rollback checks, compare schema metadata and exercise privileges. The tested head is 0015.
34. **How does authentication work?** Password verification uses scrypt. Signed short-lived access tokens reference sessions. Refresh handling includes cookie, CSRF and session-state checks.
35. **Where is role enforcement implemented?** The server maps methods and paths to explicit grants and resolves the live actor. The frontend uses those permissions for navigation. Services additionally check object relationships.
36. **What protects a transaction from a different department?** Queries constrain department and dataset. Related payment details that cross departments require broader authority.
37. **What can an executive viewer do?** Read permitted aggregate risk reporting and their own identity. Detailed transactions, control evidence and export endpoints require other grants.
38. **How would you test an object-level authorization defect?** Create two isolated departments with their own fixtures, call the same permitted endpoint for each object and verify that the other department's data never appears in the body, download or error.
39. **How do you protect spreadsheet exports?** Restrict the source query and export route, neutralize formula-leading text after whitespace and verify the workbook has text cells without executable formulas.
40. **What does an attachment checksum prove?** Equality with the bytes used to compute the hash. It cannot establish authorship, malware safety or whether the document describes a real event.

## ML, policy evidence and governance

41. **What is the anomaly target?** An invoice linked to an injected scenario, including supported related records. Unlabelled invoices are imperfect negatives. The target does not establish fraud.
42. **What leakage defect did the audit uncover?** Null order IDs could link unrelated invoices through an approval. The label join now skips missing keys, and a regression test checks that unrelated groups remain separate.
43. **How do you maintain point-in-time features?** Only prior observable events contribute to history. Cancelled payments and missing execution times are excluded. Preprocessing is fitted on training records.
44. **How was the holdout protected?** Chronological boundaries are 31 August and 31 October 2025. Related duplicate and recipe groups are purged across boundaries. A simulated 30-day maturity window also considers known later events.
45. **Why are there 10,030 test invoices?** Of 100,000, training used 53,451 and validation 10,204. Group purging removed 387 and maturity exclusions removed 25,928.
46. **How were thresholds selected?** The amount baseline, Isolation Forest and novelty LOF optimize validation F1. XGBoost maximizes validation recall at a 70% precision floor with a maximum-F1 fallback.
47. **How do you interpret XGBoost’s results?** The 314 alerts included 266 mapped positives. The model missed 214. Precision was 84.71% and recall 55.42%.
48. **Would you choose the highest recall?** LOF detected 432 of 480 positives alongside 8,621 extra alerts. Evaluate review capacity and error costs first.
49. **What do SHAP explanations add?** They attribute a particular model score to features under the explainer's assumptions. They cannot establish root cause or intent.
50. **How is model approval enforced?** The backend checks the approved version, governance status, next review, blocking issues and matching approval digest before loading a trusted artifact. An independent auditor owns approval.
51. **How should drift be interpreted?** A distribution shift triggers review. Establishing a decline in prediction quality requires observed outcomes. The governance demo uses simulated shifts.
52. **How many policies were processed?** The live restore included 11 documents and 21 chunks after an upload. The separate benchmark used 13 fixture documents and 23 chunks.
53. **How does recall differ from citation quality?** Recall@6 was 86% across eligible questions. Citation relevance covered 36 of 52 returned excerpts.
54. **What does perfect provenance mean here?** All 52 references matched authorized source metadata and excerpts. Relevance and claim entailment require separate assessment.
55. **How does the Copilot handle insufficient evidence?** It returns an explicit abstention when appropriate. Unsafe input is blocked. The offline UI distinguishes excerpts, insufficient evidence and provider errors.
56. **How can a model misuse a real quote?** It can attach a contradictory interpretation to a valid source. The response boundary validates quotations and only releases selected source wording. Semantic correctness remains unmeasured.
57. **What would you require before enabling an external provider?** Approved data-handling terms, explicit consent and source eligibility, adversarial evaluation, reviewed answers, incident procedures and retention controls. Current tests run offline.

## Workflow and delivery

58. **How is residual risk derived?** Multiply likelihood by the larger impact level, then multiply by one minus estimated control effectiveness. This ordinal index does not have monetary units.
59. **Who verifies remediation?** Independent reviewers check submitted actions and fresh closure evidence. Authors and historical management contributors cannot approve their own work.
60. **What would block production release?** Container vulnerability review, trusted-edge and recovery drills, sustained load testing, incomplete control evidence and independent model and retrieval review remain open. I would demonstrate the synthetic workflow locally.
