CREATE UNIQUE INDEX uq_sessions_active_tablet
    ON sessions (tablet_id)
    WHERE ended_at IS NULL;
