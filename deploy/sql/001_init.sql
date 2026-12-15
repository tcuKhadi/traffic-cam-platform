CREATE TABLE IF NOT EXISTS traffic_observations (
    id BIGSERIAL PRIMARY KEY,
    camera_id TEXT NOT NULL,
    frame_index BIGINT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    width INTEGER NOT NULL,
    height INTEGER NOT NULL,
    vehicle_count INTEGER NOT NULL DEFAULT 0,
    received_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_traffic_observations_camera_time
    ON traffic_observations (camera_id, observed_at DESC);
