# Data model status

The phase 0 draft has been superseded by the implemented schema source:

- [DATABASE_SCHEMA.md](engineering/DATABASE_SCHEMA.md): normalization, integrity, transactions, migrations and ER overview.
- [DATA_DICTIONARY.md](../DATA_DICTIONARY.md): every table's fields, checks, FKs and indexes.
- [Full Mermaid ER source](database-er.mmd): all 116 foreign-key relationships.
- [Actual verification](verification-database.md): source checks passed; live DB tests blocked.

There are 40 application tables in source, not a verified deployed database. dataset_generation_runs identifies a snapshot. Structurally valid business anomalies remain representable, while orphan/cross-dataset records are rejected into staging. Each control execution run refers to one exact definition version. User-role assignments are normalized with one current role per user.

The earlier draft included future sessions, jobs, full control-result rows, KRI snapshots, score records, RAG answer/citation history and report snapshots. Those tables remain deferred until their services are implemented. Publication/authorization services and actual data generation remain unimplemented; registry/document tables imply no AI behavior.
