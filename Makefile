.PHONY: up down logs ps test

COMPOSE_ENV := DOCKER_BUILDKIT=1 COMPOSE_BAKE=false

up:
	$(COMPOSE_ENV) docker compose -f deploy/docker-compose.yml --env-file .env up -d --build

down:
	$(COMPOSE_ENV) docker compose -f deploy/docker-compose.yml down -v

logs:
	$(COMPOSE_ENV) docker compose -f deploy/docker-compose.yml logs -f

ps:
	$(COMPOSE_ENV) docker compose -f deploy/docker-compose.yml ps

test:
	@if [ -f api/go.mod ]; then (cd api && go vet ./... && go test -race ./...); else echo "No api/go.mod yet"; fi
	@if [ -d worker/tests ] && [ -n "$$(ls -A worker/tests 2>/dev/null)" ]; then (cd worker && pytest); else echo "No worker tests yet"; fi
