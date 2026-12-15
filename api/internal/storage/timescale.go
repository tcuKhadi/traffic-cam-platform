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
}

type TimescaleStore struct {
	db *sql.DB
}

func NewTimescaleStore(db *sql.DB) *TimescaleStore {
	return &TimescaleStore{db: db}
}

func (t *TimescaleStore) InsertObservation(ctx context.Context, rec ObservationRecord) error {
	query := `
		INSERT INTO traffic_observations
			(camera_id, frame_index, observed_at, width, height, vehicle_count)
		VALUES ($1, $2, $3, $4, $5, $6)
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
	)
	return err
}
