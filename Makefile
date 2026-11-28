SHELL := /bin/bash

.PHONY: validate compile doctor seed run test chaos bench

validate:
	python3 -c 'import json, pathlib; reqs = list(pathlib.Path("requests").glob("*.json")); assert len(reqs) >= 3; [json.loads(p.read_text()) for p in reqs]'

compile:
	python3 scripts/compile_segments.py

doctor:
	python3 scripts/preflight.py

seed:
	python3 scripts/seed_ipv6_estate.py

run:
	AWS_ENDPOINT_URL=http://localhost:4566 \
	OPA_URL=http://localhost:8181 \
	IPV6_AUDIT_BUCKET=enterprise-ipv6-migration-audit \
	WEBHOOK_HMAC_SECRET=local-dev-ipv6-migration-secret \
	uvicorn src.ipv6ctl.server:app --host 0.0.0.0 --port 8080

test:
	python3 -m unittest discover -s tests -p "test_*.py" -v

chaos:
	python3 -m unittest tests/test_ipv6_plan.py -k test_chaos_stale_token_rejected_after_failover -v

bench:
	python3 -m unittest tests/test_ipv6_plan.py -k test_bench_lease_and_audit -v
