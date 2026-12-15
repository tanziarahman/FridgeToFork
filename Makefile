.PHONY: up down test shell logs reset ps

up:
	docker compose up --build -d

down:
	docker compose down

test:
	docker compose --profile test run --rm test

shell:
	docker compose exec app bash

logs:
	docker compose logs -f app

reset:
	docker compose --profile test down -v --remove-orphans

ps:
	docker compose ps
