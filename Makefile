.PHONY: up down logs ps test

up:
	docker compose -f deploy/docker-compose.yml --env-file .env up -d --build

down:
	docker compose -f deploy/docker-compose.yml down -v

logs:
	docker compose -f deploy/docker-compose.yml logs -f

ps:
	docker compose -f deploy/docker-compose.yml ps

test:
	@if [ -f api/go.mod ]; then (cd api && go vet ./... && go test -race ./...); else echo "No api/go.mod yet"; fi
	@if [ -d worker/tests ] && [ -n "$$(ls -A worker/tests 2>/dev/null)" ]; then (cd worker && pytest); else echo "No worker tests yet"; fi
