package storage

import (
"context"
"database/sql"
"time"
)

type ObservationRecord struct {
CameraID     string
FrameIndex   int
ObservedAt   time.Time
Width        int
Height       int
VehicleCount int
UniqueTotal int
}

type TimescaleStore struct {
db *sql.DB
}

func NewTimescaleStore(db *sql.DB) *TimescaleStore {
return &TimescaleStore{db: db}
}

func (t *TimescaleStore) EnsureSchema(ctx context.Context) error {
query := `
CREATE TABLE IF NOT EXISTS traffic_observations (
camera_id TEXT NOT NULL,
frame_index INTEGER NOT NULL,
observed_at TIMESTAMPTZ NOT NULL,
width INTEGER NOT NULL,
height INTEGER NOT NULL,
vehicle_count INTEGER NOT NULL
)
`
if _, err := t.db.ExecContext(ctx, query); err != nil {
return err
}
_, err := t.db.ExecContext(ctx, "ALTER TABLE traffic_observations ADD COLUMN IF NOT EXISTS unique_total INTEGER NOT NULL DEFAULT 0")
return err
}

func (t *TimescaleStore) InsertObservation(ctx context.Context, rec ObservationRecord) error {
query := `
INSERT INTO traffic_observations
(camera_id, frame_index, observed_at, width, height, vehicle_count, unique_total)
VALUES ($1, $2, $3, $4, $5, $6, $7)
`
_, err := t.db.ExecContext(
ctx,
query,
rec.CameraID,
rec.FrameIndex,
rec.ObservedAt.UTC(),
rec.Width,
rec.Height,
rec.VehicleCount,
rec.UniqueTotal,
)
return err
}
