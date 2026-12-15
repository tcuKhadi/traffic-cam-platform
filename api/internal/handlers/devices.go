package handlers

import (
	"encoding/json"
	"net/http"

	"github.com/tcuKhadi/traffic-cam-platform/api/internal/auth"
)

type DeviceHandler struct {
	registry *auth.Registry
}

type registerRequest struct {
	CameraID string `json:"camera_id"`
	Label    string `json:"label"`
}

func NewDeviceHandler(registry *auth.Registry) *DeviceHandler {
	return &DeviceHandler{registry: registry}
}

func (h *DeviceHandler) HandleRegister(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	if r.Method != http.MethodPost {
		w.WriteHeader(http.StatusMethodNotAllowed)
		return
	}

	var req registerRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		w.WriteHeader(http.StatusBadRequest)
		_ = json.NewEncoder(w).Encode(map[string]string{"error": "invalid json"})
		return
	}

	dev, err := h.registry.RegisterDevice(req.CameraID, req.Label)
	if err != nil {
		w.WriteHeader(http.StatusBadRequest)
		_ = json.NewEncoder(w).Encode(map[string]string{"error": err.Error()})
		return
	}

	w.WriteHeader(http.StatusCreated)
	_ = json.NewEncoder(w).Encode(dev)
}
