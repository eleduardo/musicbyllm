.PHONY: pedal-test pedal-check backend-build backend-test spa-dev spa-build help

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

pedal-test: ## Run pedal Python tests
	cd pedal && .venv/bin/pytest tests/ -v

pedal-check: ## Run pedal lint, typecheck, and tests
	cd pedal && $(MAKE) check

backend-build: ## Build the Go backend binary
	cd backend && go build -o bin/backend ./...

backend-test: ## Run Go backend tests
	cd backend && go test ./...

spa-dev: ## Start the SPA dev server
	cd spa && pnpm dev

spa-build: ## Build the SPA for production
	cd spa && pnpm build
