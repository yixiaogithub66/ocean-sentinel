# Ocean Sentinel / 海温智测 — engineering rules

## Product mandate
Build a local-first, Chinese-language sea-surface-temperature monitoring, anomaly analysis, forecasting and natural-language SQL application. Use Python, PostgreSQL and public real ocean data. DeepSeek is the configured language-model provider. Never fabricate observations, successful model calls, benchmark results or forecasts. Clearly distinguish NOAA gridded analysis cells from physical measuring stations.

## Team and boundaries
- The lead integrates architecture, infrastructure, AI SQL security, documentation and release verification.
- Delegate agents use `gpt-6.1-sol` with `ultra` reasoning, as explicitly requested by the user.
- Read `docs/architecture.md` and `docs/api-contract.md` before implementation. Respect assigned file ownership; request a contract change before changing shared interfaces.
- Use focused commits and a feature branch. Only the lead commits/pushes shared working-tree changes. Never reset or discard another contributor's work.
- No secrets, personal data, local database files, downloaded caches or build outputs in Git. Store credentials in the ignored `.env`.
- Keep requirements traceable to implementation, meaningful tests and evidence. A passing test is not evidence that an untested external service works.

## Engineering standards
- Typed Python, FastAPI, SQLAlchemy 2, Alembic migrations, Pydantic validation; React and TypeScript frontend.
- PostgreSQL is the authoritative store. No SQLite production fallback. Foreign keys, CHECK/UNIQUE constraints, transaction boundaries and suitable indexes belong in the schema.
- Test security boundaries, database integration, time-series leakage, import idempotency and primary workflows. Use synthetic data only in explicitly labelled test fixtures.
- AI SQL: explicit semantic-view allowlist, AST validation, database read-only role/transaction, statement timeout, row limit and query audit. Never send passwords or unrestricted user tables to a model.
- Provide loading, empty, error and stale-data states; accessible controls; dates/source labels; honest forecasts and evaluation metrics.
- Reports describe implemented and measured behavior; keep unimplemented ideas in a separate backlog.

## Useful commands
Commands and setup procedures are maintained in README.md. Run Python checks from `backend/`, UI checks from `frontend/`.
