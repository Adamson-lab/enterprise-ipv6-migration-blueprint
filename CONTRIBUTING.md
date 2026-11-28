# Contributing

1. Add or update segment requests under `requests/` and validate with `make validate`.
2. Regenerate `generated/` outputs using `make compile`.
3. Run `make test` and keep unit, chaos, and benchmark checks passing before opening a pull request.
