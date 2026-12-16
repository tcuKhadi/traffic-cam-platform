package handlers

import (
	"context"
	"encoding/json"
	"net/http"
	"sync"
	"time"

	"github.com/tcuKhadi/traffic-cam-platform/api/internal/auth"
	"github.com/tcuKhadi/traffic-cam-platform/api/internal/storage"
)

type Observation struct {
	CameraID     string    `json:"camera_id"`
	FrameIndex   int       `json:"frame_index"`
	Timestamp    float64   `json:"timestamp"`
	Width        int       `json:"width"`
	Height       int       `json:"height"`
	VehicleCount int       `json:"vehicle_count"`
	UniqueTotal  int       `json:"unique_total"`
	ReceivedAt   time.Time `json:"received_at"`
}

type Store struct {
	mu           sync.RWMutex
	observations []Observation
	ts           *storage.TimescaleStore
	registry     *auth.Registry
}

func NewStore(ts *storage.TimescaleStore, registry *auth.Registry) *Store {
	return &Store{
		observations: make([]Observation, 0, 256),
		ts:           ts,
		registry:     registry,
	}
}

func (s *Store) Add(ctx context.Context, obs Observation) error {
	obs.ReceivedAt = time.Now().UTC()
	observedAt := obs.ReceivedAt
	if obs.Timestamp > 0 {
		sec := int64(obs.Timestamp)
		nsec := int64((obs.Timestamp - float64(sec)) * 1e9)
		observedAt = time.Unix(sec, nsec).UTC()
	}

	if s.ts != nil {
		if err := s.ts.InsertObservation(ctx, storage.ObservationRecord{
			CameraID:     obs.CameraID,
			FrameIndex:   obs.FrameIndex,
			ObservedAt:   observedAt,
			Width:        obs.Width,
			Height:       obs.Height,
			VehicleCount: obs.VehicleCount,
				UniqueTotal:  obs.UniqueTotal,
		}); err != nil {
			return err
		}
	}

	s.mu.Lock()
	defer s.mu.Unlock()
	s.observations = append(s.observations, obs)
	if len(s.observations) > 1000 {
		s.observations = s.observations[len(s.observations)-1000:]
	}
	return nil
}

func (s *Store) List() []Observation {
	s.mu.RLock()
	defer s.mu.RUnlock()
	out := make([]Observation, len(s.observations))
	copy(out, s.observations)
	return out
}

func (s *Store) HandleObservations(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	switch r.Method {
	case http.MethodGet:
		_ = json.NewEncoder(w).Encode(s.List())
	case http.MethodPost:
		if s.registry != nil {
			camID, ok := s.registry.Authorize(r.Header.Get("Authorization"))
			if !ok {
				w.WriteHeader(http.StatusUnauthorized)
				_ = json.NewEncoder(w).Encode(map[string]string{"error": "unauthorized"})
				return
			}
			var obs Observation
			if err := json.NewDecoder(r.Body).Decode(&obs); err != nil {
				w.WriteHeader(http.StatusBadRequest)
				_ = json.NewEncoder(w).Encode(map[string]string{"error": "invalid json"})
				return
			}
			if obs.CameraID == "" {
				obs.CameraID = camID
			}
			if obs.CameraID != camID {
				w.WriteHeader(http.StatusForbidden)
				_ = json.NewEncoder(w).Encode(map[string]string{"error": "camera token mismatch"})
				return
			}
			if err := s.Add(r.Context(), obs); err != nil {
				w.WriteHeader(http.StatusInternalServerError)
				_ = json.NewEncoder(w).Encode(map[string]string{"error": "failed to persist observation"})
				return
			}
			w.WriteHeader(http.StatusAccepted)
			_ = json.NewEncoder(w).Encode(map[string]string{"status": "accepted"})
			return
		}

		var obs Observation
		if err := json.NewDecoder(r.Body).Decode(&obs); err != nil {
			w.WriteHeader(http.StatusBadRequest)
			_ = json.NewEncoder(w).Encode(map[string]string{"error": "invalid json"})
			return
		}
		if obs.CameraID == "" {
			obs.CameraID = "cam-1"
		}
		if err := s.Add(r.Context(), obs); err != nil {
			w.WriteHeader(http.StatusInternalServerError)
			_ = json.NewEncoder(w).Encode(map[string]string{"error": "failed to persist observation"})
			return
		}
		w.WriteHeader(http.StatusAccepted)
		_ = json.NewEncoder(w).Encode(map[string]string{"status": "accepted"})
	default:
		w.WriteHeader(http.StatusMethodNotAllowed)
	}
}
