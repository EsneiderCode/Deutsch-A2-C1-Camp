.DEFAULT_GOAL := help
SHELL := /bin/bash
UV := uv run --project backend

help: ## Muestra los comandos disponibles
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[33m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Instala backend (uv + spaCy), frontend (npm), imágenes y compila la UI
	cd backend && uv sync
	cd frontend && npm install
	$(UV) python scripts/fetch_images.py
	cd frontend && npm run build
	@test -f .env || cp .env.example .env
	@echo ""
	@echo "✓ Listo. Arranca con: make start   (diccionario completo opcional: make dict)"

dict: ## Descarga el Wiktionary alemán (kaikki.org, CC BY-SA) y crea data/dictionary.db (~4 min)
	$(UV) python scripts/build_dictionary.py

starter-dict: ## Regenera content/dictionary/starter.jsonl a partir de data/dictionary.db
	$(UV) python scripts/build_starter_dictionary.py

images: ## Descarga las ilustraciones de dominio público que faltan
	$(UV) python scripts/fetch_images.py

start: ## Compila la UI si hace falta y abre la app en http://127.0.0.1:8001
	@test -d frontend/dist || (cd frontend && npm run build)
	@(sleep 2 && (open http://127.0.0.1:8001 2>/dev/null || xdg-open http://127.0.0.1:8001 2>/dev/null || true)) &
	cd backend && uv run deutsch-hub

dev: ## Modo desarrollo: API en :8001 + Vite con recarga en :5173
	@trap 'kill 0' EXIT; (cd backend && uv run uvicorn deutsch_hub.main:app --host 127.0.0.1 --port 8001 --reload) & (cd frontend && npm run dev)

validate: ## Valida /content (esquemas, IDs, soluciones, artículos, licencias)
	$(UV) validate-content

test: ## Ejecuta los tests del backend
	cd backend && uv run pytest -q

check: validate test ## Validación + tests + typecheck y build del frontend
	cd frontend && npm run build

clean: ## Borra cachés (no toca tu progreso)
	rm -rf data/cache frontend/dist

.PHONY: help install dict starter-dict images start dev validate test check clean
