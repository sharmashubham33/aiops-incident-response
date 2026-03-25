-- Incident storage schema.
-- SQLite for demo; production would use PostgreSQL.

CREATE TABLE IF NOT EXISTS incidents (
    incident_id TEXT PRIMARY KEY,

    -- Alert metadata
    alertname TEXT NOT NULL,
    severity TEXT NOT NULL CHECK(severity IN ('critical', 'warning', 'info')),
    instance TEXT,
    job TEXT,
    description TEXT,
    summary TEXT,
    labels TEXT,       -- JSON object
    annotations TEXT,  -- JSON object

    -- Incident status
    status TEXT NOT NULL DEFAULT 'open'
        CHECK(status IN ('open', 'investigating', 'mitigating', 'resolved')),

    -- AI diagnosis
    root_cause TEXT,
    confidence REAL CHECK(confidence >= 0 AND confidence <= 1),
    remediation_steps TEXT,  -- JSON array of steps
    runbook_sources TEXT,    -- JSON array of source filenames
    reasoning TEXT,

    -- Approval
    approved_by TEXT,

    -- Correlation
    correlated_incidents TEXT,  -- JSON array of incident IDs

    -- Postmortem
    postmortem TEXT,

    -- Timestamps
    created_at TEXT NOT NULL,
    resolved_at TEXT
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_incidents_alertname ON incidents(alertname);
CREATE INDEX IF NOT EXISTS idx_incidents_created_at ON incidents(created_at);
CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
CREATE INDEX IF NOT EXISTS idx_incidents_severity ON incidents(severity);
