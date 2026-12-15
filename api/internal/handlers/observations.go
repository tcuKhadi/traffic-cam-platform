package handlers

import (
	"encoding/json"
	"net/http"
	"sync"
	"time"
)

type Observation struct {
	CameraID     string    `json:"camera_id"`
	FrameIndex   int       `json:"frame_index"`
	Timestamp    float64   `json:"timestamp"`
	Width        int       `json:"width"`
	Height       int       `json:"height"`
	VehicleCount int       `json:"vehicle_count"`
	ReceivedAt   time.Time `json:"received_at"`
}

type Store struct {
	mu           sync.RWMutex
	observations []Observation
}

func NewStore() *Store {
	return &Store{
		observations: make([]Observation, 0, 256),
	}
}

func (s *Store) Add(obs Observation) {
	obs.ReceivedAt = time.Now().UTC()
	s.mu.Lock()
	defer s.mu.Unlock()
	s.observations = append(s.observations, obs)
	if len(s.observations) > 1000 {
		s.observations = s.observations[len(s.observations)-1000:]
	}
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
		var obs Observation
		if err := json.NewDecoder(r.Body).Decode(&obs); err != nil {
			w.WriteHeader(http.StatusBadRequest)
			_ = json.NewEncoder(w).Encode(map[string]string{"error": "invalid json"})
			return
		}
		if obs.CameraID == "" {
			obs.CameraID = "cam-1"
		}
		s.Add(obs)
		w.WriteHeader(http.StatusAccepted)
		_ = json.NewEncoder(w).Encode(map[string]string{"status": "accepted"})
	default:
		w.WriteHeader(http.StatusMethodNotAllowed)
	}
}
