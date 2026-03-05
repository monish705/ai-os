-- Grounded AI-OS Memory Schema

-- Skills table: Stores reusable automation skills with performance stats
CREATE TABLE IF NOT EXISTS skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    user_id TEXT NOT NULL,
    app TEXT,
    category TEXT,
    
    -- Tool performance stats
    tool_stats JSONB NOT NULL DEFAULT '{}'::jsonb,
    /*
    {
      "com": {"success_count": 0, "total_attempts": 0, "avg_duration_ms": 0, "last_success": null},
      "uia": {"success_count": 0, "total_attempts": 0, "avg_duration_ms": 0, "last_success": null},
      ...
    }
    */
    
    -- Tool implementations (the actual code)
    tool_implementations JSONB NOT NULL DEFAULT '{}'::jsonb,
    /*
    {
      "com": {"language": "python", "code": "..."},
      "uia": {"language": "python", "code": "..."}
    }
    */
    
    recommended_tool TEXT,
    
    -- Metadata
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    version INTEGER DEFAULT 1,
    is_public BOOLEAN DEFAULT false,
    usage_count INTEGER DEFAULT 0
);

-- Executions table: History of all agent actions
CREATE TABLE IF NOT EXISTS executions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    skill_id UUID REFERENCES skills(id),
    user_id TEXT NOT NULL,
    
    tool_used TEXT NOT NULL,
    success BOOLEAN NOT NULL,
    duration_ms INTEGER,
    error_message TEXT,
    
    screenshot_before TEXT, -- S3/Storage URL
    screenshot_after TEXT,  -- S3/Storage URL
    
    executed_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_skills_user ON skills(user_id);
CREATE INDEX IF NOT EXISTS idx_skills_app ON skills(app);
CREATE INDEX IF NOT EXISTS idx_executions_skill ON executions(skill_id);
CREATE INDEX IF NOT EXISTS idx_executions_time ON executions(executed_at DESC);

-- Function to update stats on success
CREATE OR REPLACE FUNCTION increment_tool_success(
    skill_id_param UUID,
    tool_param TEXT,
    duration_param INTEGER
) RETURNS VOID AS $$
DECLARE
    current_stats JSONB;
    tool_stat JSONB;
    new_success INTEGER;
    new_total INTEGER;
    new_avg INTEGER;
BEGIN
    -- Get current stats
    SELECT tool_stats INTO current_stats
    FROM skills WHERE id = skill_id_param;
    
    -- Get or initialize tool-specific stats
    tool_stat = COALESCE(current_stats->tool_param, '{"success_count": 0, "total_attempts": 0, "avg_duration_ms": 0}'::jsonb);
    
    -- Calculate new values
    new_success = (tool_stat->>'success_count')::INTEGER + 1;
    new_total = (tool_stat->>'total_attempts')::INTEGER + 1;
    new_avg = ((COALESCE((tool_stat->>'avg_duration_ms')::INTEGER, 0) * (new_total - 1)) + duration_param) / new_total;
    
    -- Update stats
    UPDATE skills
    SET tool_stats = jsonb_set(
        tool_stats,
        ARRAY[tool_param],
        jsonb_build_object(
            'success_count', new_success,
            'total_attempts', new_total,
            'avg_duration_ms', new_avg,
            'last_success', NOW()
        )
    ),
    usage_count = usage_count + 1,
    updated_at = NOW()
    WHERE id = skill_id_param;
END;
$$ LANGUAGE plpgsql;

-- Function to update stats on failure
CREATE OR REPLACE FUNCTION increment_tool_failure(
    skill_id_param UUID,
    tool_param TEXT
) RETURNS VOID AS $$
DECLARE
    current_stats JSONB;
    tool_stat JSONB;
    new_total INTEGER;
BEGIN
    -- Get current stats
    SELECT tool_stats INTO current_stats
    FROM skills WHERE id = skill_id_param;
    
    -- Get or initialize tool-specific stats
    tool_stat = COALESCE(current_stats->tool_param, '{"success_count": 0, "total_attempts": 0, "avg_duration_ms": 0}'::jsonb);
    
    -- Calculate new total
    new_total = (tool_stat->>'total_attempts')::INTEGER + 1;
    
    -- Update stats
    UPDATE skills
    SET tool_stats = jsonb_set(
        tool_stats,
        ARRAY[tool_param],
        tool_stat || jsonb_build_object(
            'total_attempts', new_total,
            'last_failure', NOW()
        )
    ),
    usage_count = usage_count + 1,
    updated_at = NOW()
    WHERE id = skill_id_param;
END;
$$ LANGUAGE plpgsql;
