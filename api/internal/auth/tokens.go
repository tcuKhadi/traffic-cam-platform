package auth

import (
	"crypto/rand"
	"encoding/hex"
	"errors"
	"strings"
	"sync"
	"time"
)

type Device struct {
	CameraID  string    `json:"camera_id"`
	Label     string    `json:"label"`
	Token     string    `json:"token"`
	CreatedAt time.Time `json:"created_at"`
}

type Registry struct {
	mu      sync.RWMutex
	devices map[string]Device // key: camera_id
	byToken map[string]string // token -> camera_id
}

func NewRegistry() *Registry {
	return &Registry{
		devices: make(map[string]Device),
		byToken: make(map[string]string),
	}
}

func generateToken() (string, error) {
	buf := make([]byte, 24)
	if _, err := rand.Read(buf); err != nil {
		return "", err
	}
	return "tc_" + hex.EncodeToString(buf), nil
}

func (r *Registry) RegisterDevice(cameraID, label string) (Device, error) {
	cameraID = strings.TrimSpace(cameraID)
	if cameraID == "" {
		return Device{}, errors.New("camera_id is required")
	}

	token, err := generateToken()
	if err != nil {
		return Device{}, err
	}

	r.mu.Lock()
	defer r.mu.Unlock()

	if prev, ok := r.devices[cameraID]; ok {
		delete(r.byToken, prev.Token)
	}

	dev := Device{
		CameraID:  cameraID,
		Label:     strings.TrimSpace(label),
		Token:     token,
		CreatedAt: time.Now().UTC(),
	}
	r.devices[cameraID] = dev
	r.byToken[token] = cameraID
	return dev, nil
}

func (r *Registry) Authorize(authHeader string) (string, bool) {
	token := strings.TrimSpace(strings.TrimPrefix(authHeader, "Bearer "))
	if token == "" || token == authHeader {
		return "", false
	}

	r.mu.RLock()
	defer r.mu.RUnlock()

	camID, ok := r.byToken[token]
	return camID, ok
}
