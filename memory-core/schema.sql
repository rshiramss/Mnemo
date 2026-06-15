-- Mnemo memory-core schema (Person B)
-- Ports cntxt's knowledge_chunks schema essentially unchanged.
-- Scope = repo (replaces cntxt's workspace/KB scoping) — deterministic, the proxy knows the repo.
--
-- FROZEN PARAMETERS (port verbatim from cntxt, do NOT re-tune):
--   embeddings 384 dims (all-MiniLM-L6-v2; was 1536 for OpenAI text-embedding-3-small)
--   hybrid RRF constant k = 60, top-K ~= 8
--   min_vector_similarity 0.20 applied ONLY when no chunk_type filter
--   vector index HNSW (m=16, ef_construction=64, vector_cosine_ops) -- NEVER IVFFlat (silently returns 0 on small data)
--   BM25 via GIN on content_tsv (English)
--   dedup session-aware 0.95 within-session / 0.97 cross-session
--   bi-temporal valid_from/valid_to, recall filters status='active'
--   optimize recall over precision (the model is the final filter)

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;  -- gen_random_uuid()

-- ---------------------------------------------------------------------------
-- knowledge_chunks
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),

    -- scope: the access + retrieval boundary. Repo is the FLOOR (provenance-based).
    repo               text        NOT NULL,

    -- payload
    content            text        NOT NULL,
    chunk_type         text        NOT NULL,           -- decision|finding|convention|state|question|reference|context|tried_and_failed
    topic_tags         text[]      NOT NULL DEFAULT '{}',
    topic_key          text,                            -- only ~77% reliably emitted by the LLM; never depend on it alone

    -- relationships (Pass 2 context chunks link to Pass 1 parents)
    related_chunk_ids  uuid[]      NOT NULL DEFAULT '{}',
    supersedes         uuid,
    superseded_by      uuid,

    -- provenance / authorship
    source_type        text        NOT NULL DEFAULT 'session',  -- session|document|seed|coverage_verification
    created_by         text,
    session_id         text,

    -- lifecycle (bi-temporal supersession)
    status             text        NOT NULL DEFAULT 'active',    -- active|superseded
    valid_from         timestamptz NOT NULL DEFAULT now(),
    valid_to           timestamptz,
    created_at         timestamptz NOT NULL DEFAULT now(),

    -- retrieval substrate
    embedding          vector(384),
    content_tsv        tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED
);

-- ---------------------------------------------------------------------------
-- Indexes (frozen)
-- ---------------------------------------------------------------------------
-- HNSW vector index — NEVER IVFFlat (IVFFlat silently returns 0 rows on small data, which is exactly our demo regime)
CREATE INDEX IF NOT EXISTS knowledge_chunks_embedding_hnsw
    ON knowledge_chunks USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- BM25 lexical arm
CREATE INDEX IF NOT EXISTS knowledge_chunks_content_tsv_gin
    ON knowledge_chunks USING gin (content_tsv);

-- scope + lifecycle filter (every recall filters repo + status='active')
CREATE INDEX IF NOT EXISTS knowledge_chunks_repo_status
    ON knowledge_chunks (repo, status);

-- tag lookups
CREATE INDEX IF NOT EXISTS knowledge_chunks_topic_tags_gin
    ON knowledge_chunks USING gin (topic_tags);

-- topic_key conflict detection (supersession path)
CREATE INDEX IF NOT EXISTS knowledge_chunks_topic_key
    ON knowledge_chunks (repo, topic_key) WHERE topic_key IS NOT NULL;

-- ---------------------------------------------------------------------------
-- find_similar(repo, query_embedding, types[], match_count)
--   Pure vector similarity. Used by the guard (types = {tried_and_failed, decision})
--   and by capture-time dedup. When `types` is non-empty we do NOT apply the
--   min_vector_similarity floor (the type filter is the constraint).
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION find_similar(
    p_repo            text,
    p_query_embedding vector(384),
    p_types           text[] DEFAULT NULL,
    p_match_count     int    DEFAULT 8,
    p_min_similarity  float8 DEFAULT 0.0
)
RETURNS TABLE (
    id          uuid,
    content     text,
    chunk_type  text,
    session_id  text,
    similarity  float8
)
LANGUAGE sql STABLE AS $$
    SELECT
        kc.id,
        kc.content,
        kc.chunk_type,
        kc.session_id,
        (1.0 - (kc.embedding <=> p_query_embedding))::float8 AS similarity
    FROM knowledge_chunks kc
    WHERE kc.repo = p_repo
      AND kc.status = 'active'
      AND kc.embedding IS NOT NULL
      AND (p_types IS NULL OR kc.chunk_type = ANY (p_types))
      AND (1.0 - (kc.embedding <=> p_query_embedding)) >= p_min_similarity
    ORDER BY kc.embedding <=> p_query_embedding
    LIMIT GREATEST(p_match_count, 1);
$$;

-- ---------------------------------------------------------------------------
-- hybrid_recall(repo, query_embedding, query_text, match_count)
--   Reciprocal Rank Fusion of the vector arm and the BM25 arm (RRF k = 60).
--   No chunk_type filter -> retrieve broadly (the auto-filter regressed cntxt
--   66%->56%). min_vector_similarity 0.20 floors the vector arm here.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION hybrid_recall(
    p_repo            text,
    p_query_embedding vector(384),
    p_query_text      text,
    p_match_count     int    DEFAULT 8,
    p_rrf_k           int    DEFAULT 60,
    p_min_vector_sim  float8 DEFAULT 0.20
)
RETURNS TABLE (
    id          uuid,
    content     text,
    chunk_type  text,
    topic_tags  text[],
    session_id  text,
    created_at  timestamptz,
    score       float8
)
LANGUAGE sql STABLE AS $$
    WITH base AS (
        SELECT kc.*
        FROM knowledge_chunks kc
        WHERE kc.repo = p_repo
          AND kc.status = 'active'
    ),
    vector_arm AS (
        SELECT b.id,
               row_number() OVER (
                   ORDER BY b.embedding <=> p_query_embedding
               ) AS rank
        FROM base b
        WHERE b.embedding IS NOT NULL
          AND (1.0 - (b.embedding <=> p_query_embedding)) >= p_min_vector_sim
        ORDER BY b.embedding <=> p_query_embedding
        LIMIT 50
    ),
    -- OR-semantics: convert plainto's AND query (a & b & c) to (a | b | c) so any
    -- term overlap ranks. plainto AND-matching was too strict for "recall over precision".
    q AS (
        SELECT NULLIF(
                   replace(plainto_tsquery('english', COALESCE(p_query_text, ''))::text, ' & ', ' | '),
                   '')::tsquery AS tsq
    ),
    text_arm AS (
        SELECT b.id,
               row_number() OVER (
                   ORDER BY ts_rank(b.content_tsv, q.tsq) DESC
               ) AS rank
        FROM base b, q
        WHERE q.tsq IS NOT NULL
          AND b.content_tsv @@ q.tsq
        LIMIT 50
    ),
    fused AS (
        SELECT COALESCE(v.id, t.id) AS id,
               COALESCE(1.0 / (p_rrf_k + v.rank), 0.0)
             + COALESCE(1.0 / (p_rrf_k + t.rank), 0.0) AS score
        FROM vector_arm v
        FULL OUTER JOIN text_arm t ON v.id = t.id
    )
    SELECT b.id, b.content, b.chunk_type, b.topic_tags, b.session_id, b.created_at, f.score
    FROM fused f
    JOIN base b ON b.id = f.id
    ORDER BY f.score DESC
    LIMIT GREATEST(p_match_count, 1);
$$;

-- ---------------------------------------------------------------------------
-- supersede_chunk(old_id, new_id) — bi-temporal supersession helper.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION supersede_chunk(p_old uuid, p_new uuid)
RETURNS void
LANGUAGE sql AS $$
    UPDATE knowledge_chunks
       SET status = 'superseded', superseded_by = p_new, valid_to = now()
     WHERE id = p_old AND status = 'active';
    UPDATE knowledge_chunks
       SET supersedes = p_old
     WHERE id = p_new;
$$;
