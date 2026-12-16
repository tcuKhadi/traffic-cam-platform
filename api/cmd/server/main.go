package main

import (
"context"
"database/sql"
"encoding/json"
"log"
"net/http"
"os"
"time"

_ "github.com/lib/pq"

"github.com/tcuKhadi/traffic-cam-platform/api/internal/auth"
"github.com/tcuKhadi/traffic-cam-platform/api/internal/handlers"
"github.com/tcuKhadi/traffic-cam-platform/api/internal/storage"
)

func main() {
addr := os.Getenv("API_ADDR")
if addr == "" {
addr = ":8080"
}

var tsStore *storage.TimescaleStore
if dbURL := os.Getenv("DATABASE_URL"); dbURL != "" {
db, err := sql.Open("postgres", dbURL)
if err != nil {
log.Fatalf("failed to open database: %v", err)
}
defer db.Close()

ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
defer cancel()
if err := db.PingContext(ctx); err != nil {
log.Fatalf("timescaledb ping failed: %v", err)
} else {
storeCandidate := storage.NewTimescaleStore(db)
if err := storeCandidate.EnsureSchema(ctx); err != nil {
log.Fatalf("failed ensuring schema: %v", err)
} else {
tsStore = storeCandidate
log.Println("connected to timescaledb and verified schema")
}
}
}

registry := auth.NewRegistry()
store := handlers.NewStore(tsStore, registry)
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
