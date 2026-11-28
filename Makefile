up:        ; docker compose up --build
down:      ; docker compose down -v
test:      ; cd backend && mvn -B verify && cd ../ai-service && python -m pytest -q
demo:      ; python scripts/demo_scenarios.py
load:      ; python scripts/load_test.py --calls 50 --concurrency 10
