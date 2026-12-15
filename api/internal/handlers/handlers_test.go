package handlers

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/tcuKhadi/traffic-cam-platform/api/internal/auth"
)

func TestRegisterAndPostGetObservations(t *testing.T) {
	reg := auth.NewRegistry()
	devHandler := NewDeviceHandler(reg)
	obsStore := NewStore(nil, reg)

	regBody, _ := json.Marshal(map[string]string{
		"camera_id": "cam-1",
		"label":     "Intersection 1",
	})
	regReq := httptest.NewRequest(http.MethodPost, "/devices/register", bytes.NewReader(regBody))
	regRec := httptest.NewRecorder()
	devHandler.HandleRegister(regRec, regReq)

	if regRec.Code != http.StatusCreated {
		t.Fatalf("expected 201, got %d: %s", regRec.Code, regRec.Body.String())
	}

	var dev auth.Device
	if err := json.Unmarshal(regRec.Body.Bytes(), &dev); err != nil {
		t.Fatalf("failed to decode device: %v", err)
	}
	if dev.Token == "" {
		t.Fatal("expected token in register response")
	}

	obsBody, _ := json.Marshal(map[string]any{
		"camera_id":     "cam-1",
		"frame_index":   1,
		"timestamp":     1734270000.0,
		"width":         640,
		"height":        480,
		"vehicle_count": 3,
	})
	unauthReq := httptest.NewRequest(http.MethodPost, "/observations", bytes.NewReader(obsBody))
	unauthRec := httptest.NewRecorder()
	obsStore.HandleObservations(unauthRec, unauthReq)
	if unauthRec.Code != http.StatusUnauthorized {
		t.Fatalf("expected 401 without token, got %d", unauthRec.Code)
	}

	authReq := httptest.NewRequest(http.MethodPost, "/observations", bytes.NewReader(obsBody))
	authReq.Header.Set("Authorization", "Bearer "+dev.Token)
	authRec := httptest.NewRecorder()
	obsStore.HandleObservations(authRec, authReq)
	if authRec.Code != http.StatusAccepted {
		t.Fatalf("expected 202 with valid token, got %d: %s", authRec.Code, authRec.Body.String())
	}

	getReq := httptest.NewRequest(http.MethodGet, "/observations", nil)
	getRec := httptest.NewRecorder()
	obsStore.HandleObservations(getRec, getReq)
	if getRec.Code != http.StatusOK {
		t.Fatalf("expected 200 on GET, got %d", getRec.Code)
	}

	var list []Observation
	if err := json.Unmarshal(getRec.Body.Bytes(), &list); err != nil {
		t.Fatalf("failed to decode list: %v", err)
	}
	if len(list) != 1 || list[0].VehicleCount != 3 {
		t.Fatalf("expected 1 observation with 3 vehicles, got %+v", list)
	}
}
