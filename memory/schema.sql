-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Episodic memory: what happened in the past
CREATE TABLE episodic_memory (
    id SERIAL PRIMARY KEY,
    goal TEXT NOT NULL,
    summary TEXT NOT NULL,
    outcome TEXT, -- 'success', 'failure', 'partial_success', 'consolidated'
    details JSONB, -- Full action/result data
    embedding vector(384), -- For semantic similarity search (all-MiniLM-L6-v2 uses 384 dims)
    created_at TIMESTAMP DEFAULT NOW()
);

-- Index for fast similarity search
CREATE INDEX idx_episodic_embedding
ON episodic_memory
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);

-- Procedural memory: saved playbooks that work
CREATE TABLE procedures (
    id SERIAL PRIMARY KEY,
    action_type TEXT NOT NULL,
    description TEXT NOT NULL,
    action_params JSONB,
    success_count INTEGER DEFAULT 0,
    fail_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (action_type, description)
);

-- Semantic memory: knowledge about the system
CREATE TABLE semantic_memory (
    id SERIAL PRIMARY KEY,
    topic TEXT NOT NULL,
    knowledge TEXT NOT NULL,
    embedding vector(384),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Full audit log: every single action ever taken
CREATE TABLE audit_log (
    id SERIAL PRIMARY KEY,
    action_type TEXT NOT NULL,
    target TEXT,
    params JSONB,
    result TEXT,
    snapshot_id TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);
