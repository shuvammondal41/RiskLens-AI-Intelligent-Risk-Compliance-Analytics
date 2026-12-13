# ruff: noqa: E501
"""Policy ingestion lineage, immutable embedding profiles and private copilot history."""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

DDL = (
    "ALTER TABLE compliance_documents ADD COLUMN department_id UUID",
    "ALTER TABLE compliance_documents ADD COLUMN filename VARCHAR(160)",
    "ALTER TABLE compliance_documents ADD COLUMN media_type VARCHAR(64)",
    "ALTER TABLE compliance_documents ADD COLUMN original_bytes BYTEA",
    "ALTER TABLE compliance_documents ADD COLUMN ingestion_metadata JSONB",
    "ALTER TABLE compliance_documents ADD COLUMN category VARCHAR(80)",
    "ALTER TABLE compliance_documents ADD COLUMN sensitivity VARCHAR(16)",
    "ALTER TABLE compliance_documents ADD COLUMN external_allowed BOOLEAN DEFAULT false NOT NULL",
    "ALTER TABLE compliance_documents ADD COLUMN ingestion_version INTEGER",
    "ALTER TABLE compliance_documents ADD CONSTRAINT fk_compliance_documents_department FOREIGN KEY (department_id) REFERENCES departments (id) ON DELETE RESTRICT",
    "CREATE INDEX ix_compliance_documents_department ON compliance_documents (department_id)",
    "ALTER TABLE compliance_documents ADD CONSTRAINT ck_compliance_documents_copilot_context CHECK (ingestion_version IS NULL OR (ingestion_version = 1 AND filename IS NOT NULL AND media_type IS NOT NULL AND media_type IN ('text/plain','application/pdf') AND original_bytes IS NOT NULL AND octet_length(original_bytes) BETWEEN 1 AND 5242880 AND ingestion_metadata IS NOT NULL AND jsonb_typeof(ingestion_metadata) = 'object' AND category IS NOT NULL AND sensitivity IS NOT NULL AND sensitivity IN ('synthetic','internal','restricted')))",
    "ALTER TABLE compliance_documents ADD CONSTRAINT ck_compliance_documents_external_classification CHECK (NOT external_allowed OR (sensitivity IS NOT NULL AND sensitivity IN ('synthetic','internal')))",
    "ALTER TABLE document_chunks ADD COLUMN page_number INTEGER",
    "ALTER TABLE document_chunks ADD COLUMN section VARCHAR(160)",
    "ALTER TABLE document_chunks ADD COLUMN char_start INTEGER",
    "ALTER TABLE document_chunks ADD COLUMN char_end INTEGER",
    "ALTER TABLE document_chunks ADD CONSTRAINT uq_document_chunks_document_id UNIQUE (document_id, id)",
    "ALTER TABLE document_chunks ADD CONSTRAINT ck_document_chunks_source_offsets CHECK ((page_number IS NULL AND char_start IS NULL AND char_end IS NULL) OR (page_number > 0 AND char_start >= 0 AND char_end > char_start AND page_number IS NOT NULL AND char_start IS NOT NULL AND char_end IS NOT NULL))",
    "CREATE TABLE copilot_embeddings (id UUID NOT NULL DEFAULT gen_random_uuid(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), chunk_id UUID NOT NULL, profile VARCHAR(160) NOT NULL, embedding_dimensions INTEGER NOT NULL, embedding VECTOR NOT NULL, CONSTRAINT pk_copilot_embeddings PRIMARY KEY (id), CONSTRAINT fk_copilot_embeddings_chunk FOREIGN KEY (chunk_id) REFERENCES document_chunks (id) ON DELETE RESTRICT, CONSTRAINT uq_copilot_embeddings_profile UNIQUE (chunk_id, profile), CONSTRAINT ck_copilot_embeddings_dimensions CHECK (embedding_dimensions BETWEEN 64 AND 3072), CONSTRAINT ck_copilot_embeddings_vector CHECK (vector_dims(embedding) = embedding_dimensions AND vector_norm(embedding) > 0))",
    "CREATE INDEX ix_copilot_embeddings_chunk ON copilot_embeddings (chunk_id)",
    "CREATE INDEX ix_copilot_embeddings_profile ON copilot_embeddings (profile)",
    "CREATE TABLE copilot_conversations (id UUID NOT NULL DEFAULT gen_random_uuid(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), owner_id UUID NOT NULL, CONSTRAINT pk_copilot_conversations PRIMARY KEY (id), CONSTRAINT fk_copilot_conversations_owner FOREIGN KEY (owner_id) REFERENCES users (id) ON DELETE RESTRICT)",
    "CREATE INDEX ix_copilot_conversations_owner ON copilot_conversations (owner_id)",
    "CREATE TABLE copilot_turns (id UUID NOT NULL DEFAULT gen_random_uuid(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), conversation_id UUID NOT NULL, question TEXT NOT NULL, task VARCHAR(40) NOT NULL, retrieval_profile VARCHAR(160) NOT NULL, response JSONB NOT NULL, CONSTRAINT pk_copilot_turns PRIMARY KEY (id), CONSTRAINT fk_copilot_turns_conversation FOREIGN KEY (conversation_id) REFERENCES copilot_conversations (id) ON DELETE RESTRICT, CONSTRAINT ck_copilot_turns_question CHECK (length(question) BETWEEN 1 AND 2000), CONSTRAINT ck_copilot_turns_response CHECK (jsonb_typeof(response) = 'object'))",
    "CREATE INDEX ix_copilot_turns_conversation ON copilot_turns (conversation_id)",
    "CREATE TABLE copilot_turn_sources (id UUID NOT NULL DEFAULT gen_random_uuid(), created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), turn_id UUID NOT NULL, document_id UUID NOT NULL, chunk_id UUID NOT NULL, CONSTRAINT pk_copilot_turn_sources PRIMARY KEY (id), CONSTRAINT fk_copilot_turn_sources_turn FOREIGN KEY (turn_id) REFERENCES copilot_turns (id) ON DELETE RESTRICT, CONSTRAINT fk_copilot_turn_sources_chunk FOREIGN KEY (document_id, chunk_id) REFERENCES document_chunks (document_id, id) ON DELETE RESTRICT, CONSTRAINT uq_copilot_turn_sources_binding UNIQUE (turn_id, chunk_id))",
    "CREATE INDEX ix_copilot_turn_sources_turn ON copilot_turn_sources (turn_id)",
    "CREATE INDEX ix_copilot_turn_sources_chunk ON copilot_turn_sources (document_id, chunk_id)",
    "REVOKE UPDATE, DELETE ON copilot_embeddings FROM risklens_app",
    "REVOKE UPDATE, DELETE ON copilot_conversations FROM risklens_app",
    "REVOKE UPDATE, DELETE ON copilot_turns FROM risklens_app",
    "REVOKE UPDATE, DELETE ON copilot_turn_sources FROM risklens_app",
    "GRANT UPDATE (updated_at) ON copilot_conversations TO risklens_app",
    "REVOKE ALL ON copilot_conversations FROM risklens_reader",
    "REVOKE ALL ON copilot_turns FROM risklens_reader",
    "REVOKE ALL ON copilot_turn_sources FROM risklens_reader",
)


def upgrade():
    for sql in DDL:
        op.execute(sql)


def downgrade():
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM compliance_documents WHERE ingestion_version IS NOT NULL)
           OR EXISTS (SELECT 1 FROM copilot_conversations)
           OR EXISTS (SELECT 1 FROM copilot_embeddings) THEN
            RAISE EXCEPTION 'Copilot provenance/history requires a reviewed retention plan';
        END IF;
    END $$""")
    for table in (
        "copilot_turn_sources",
        "copilot_turns",
        "copilot_conversations",
        "copilot_embeddings",
    ):
        op.execute(f"DROP TABLE {table}")
    op.execute("ALTER TABLE document_chunks DROP CONSTRAINT ck_document_chunks_source_offsets")
    op.execute("ALTER TABLE document_chunks DROP CONSTRAINT uq_document_chunks_document_id")
    for column in ("char_end", "char_start", "section", "page_number"):
        op.execute(f"ALTER TABLE document_chunks DROP COLUMN {column}")
    op.execute(
        "ALTER TABLE compliance_documents DROP CONSTRAINT ck_compliance_documents_external_classification"
    )
    op.execute(
        "ALTER TABLE compliance_documents DROP CONSTRAINT ck_compliance_documents_copilot_context"
    )
    op.execute("DROP INDEX ix_compliance_documents_department")
    op.execute(
        "ALTER TABLE compliance_documents DROP CONSTRAINT fk_compliance_documents_department"
    )
    for column in (
        "ingestion_version",
        "external_allowed",
        "sensitivity",
        "category",
        "ingestion_metadata",
        "original_bytes",
        "media_type",
        "filename",
        "department_id",
    ):
        op.execute(f"ALTER TABLE compliance_documents DROP COLUMN {column}")
