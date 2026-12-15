package main

import (
	"encoding/json"
	"log"
	"net/http"
	"os"

	"github.com/tcuKhadi/traffic-cam-platform/api/internal/auth"
	"github.com/tcuKhadi/traffic-cam-platform/api/internal/handlers"
)

func main() {
	addr := os.Getenv("API_ADDR")
	if addr == "" {
		addr = ":8080"
	}

	registry := auth.NewRegistry()
	store := handlers.NewStore(nil, registry)
	deviceHandler := handlers.NewDeviceHandler(registry)

	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_ = json.NewEncoder(w).Encode(map[string]string{"status": "ok"})
	})
	mux.HandleFunc("/devices/register", deviceHandler.HandleRegister)
	mux.HandleFunc("/observations", store.HandleObservations)

	log.Printf("traffic-cam api listening on %s", addr)
	if err := http.ListenAndServe(addr, mux); err != nil {
		log.Fatal(err)
	}
}
