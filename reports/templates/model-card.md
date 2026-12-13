# Model card — {{model_name}} / version {{version}}

Status: {{experimental | under_review | approved | deprecated | retired}}.
This is a human-authored governance record for an independent synthetic portfolio project. It is not a NIST certification, regulatory audit opinion, fraud determination or deployment authorization by itself.

## Govern

- Registry/version UUID: {{version_id}}; algorithm: {{algorithm}}.
- Business owner: {{active_same_department_owner_id}}; department: {{department_id}}.
- Accountability and independent reviewer: {{owner_duties}} / {{reviewer_id}}.
- Artifact manifest checksum and optional local MLflow run ID: {{checksum}} / {{run_id_or_not_measured}}.
- Approval policy/revision: {{policy}} / {{revision}}; approval evidence IDs: {{evaluation_id}}, {{drift_id}}.
- Human oversight (`human_oversight`): {{who_reviews_flags_and_can_override_recommendations}}.

## Map

- Intended use (`intended_use`): {{decision_support_only_use_case}}.
- Business context (`business_context`): {{process_currency_population_prediction_time_and_exclusions}}.
- Stakeholders (`stakeholders`): {{analysts_auditors_suppliers_and_affected_people}}.
- Potential harms (`potential_harms`): {{false_accusations_delays_bias_privacy_and_automation_risk}}.
- Limitations (`limitations`): {{synthetic_labels_scope_leakage_assumptions_and_unknowns}}.
- Training date (`training_date`, ISO date): {{owner_attested_date}}. Do not infer training completion from registration time.
- Dataset version: {{generation_run_id_generator_version_configuration_and_output_checksums}}.

## Measure

- Evaluation IDs, splits, label provenance, class counts and measurement dates: {{references}}.
- Precision/recall/F1/PR-AUC/FPR/latency: **Not measured unless linked to an executed report**.
- Explainability (`explainability`): {{recorded_method_artifact_reference_and_known_limits}}.
- Data quality (`data_quality`): {{validation_reference_missingness_rejections_and_remaining_gaps}}.
- Drift: {{reference_and_observed_windows_feature_schema_PSI_parameters_and_report_id}}.
- Performance degradation: **Not measured without comparable labeled outcomes**; feature drift is not evidence of fraud or performance loss.

## Manage

- Mitigation strategy (`mitigation_strategy`): {{actions_owners_success_criteria_and_fallback}}.
- Open AI risks/incidents: {{issue_ids_severity_due_dates_and_evidence}}.
- Review schedule: {{next_review}}; overdue reviews block inference.
- Approval/return/deprecation/retirement decision and rationale: {{immutable_event_id}}.
- Retirement/fallback plan: {{stop_use_preserve_evidence_route_work_to_human_review}}.

The card API accepts only the ten named text/date fields above; model identity, algorithm, dataset lineage, policy, owner, status and evidence are supplied by their separate typed fields/endpoints. Text fields have 4,000-character bounds; total request size is 16 KiB. Do not paste client secrets, tokens or identifying bank data. Human reviewers must verify narrative claims against the linked artifacts.
