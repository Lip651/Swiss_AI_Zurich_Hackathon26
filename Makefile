.PHONY: help up up-azure down reset-db logs contract sql-project test seed-deals clear-deals

help: ## List commands
	@grep -E '^[a-z-]+:.*## ' Makefile | sed 's/:.*## /\t/'

up: ## Start the stack with a local SQL Server 2025 (schema created at startup)
	docker compose --profile local-db up --build --renew-anon-volumes

up-azure: ## Start the stack against the DEV Azure SQL database (DATABASE_SERVER + DATABASE_NAME in .env)
	DATABASE_CREATE_SCHEMA=0 docker compose up --build --renew-anon-volumes backend frontend

down: ## Stop everything
	docker compose --profile local-db down

reset-db: ## Delete the local database (after a change to models.py; `make up` recreates it)
	docker compose --profile local-db down --volumes

logs: ## Follow backend logs
	docker compose logs -f backend

contract: ## Regenerate contracts/openapi.json and frontend types (run after any API change)
	docker compose run --rm --no-deps backend python -m app.scripts.export_openapi /contracts/openapi.json
	docker compose run --rm --no-deps frontend npm run gen:api

sql-project: ## Regenerate the SQL database project in database/ (run after any change to models.py)
	docker compose run --rm --no-deps backend python -m app.scripts.export_sql_project /database/reinsurance-db

test: ## Backend tests + frontend lint/build
	docker compose run --rm --no-deps backend pytest -q
	docker compose run --rm --no-deps frontend sh -c 'npm run lint && npm run build'

seed-deals: ## (Re)create the SYNTHETIC reinsurance demo deals
	docker compose exec backend python -m app.scripts.seed_deals

clear-deals: ## Remove the synthetic demo deals (deals people created are untouched)
	docker compose exec backend python -m app.scripts.seed_deals --clear
