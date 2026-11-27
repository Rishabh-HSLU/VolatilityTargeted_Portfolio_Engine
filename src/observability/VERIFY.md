# Verification: `src/observability/`

Pieces 1–4 are complete; automated tests and AST lints are the permanent
verification record. Their completed falsification matrices and exit
checklists have been retired. Use `make verify-observability` for local checks
or `make verify` for repository-wide checks.

## Shared static checks

- `.run/` remains git-ignored.
- No hardcoded `/tmp` or absolute home-directory paths in this module.
- No bare `print()` calls in `src/observability/` or `src/data/`.

## Dynamic falsification matrix

| Rule | Falsification check |
| --- | --- |
| [OBS-17] | `test_every_event_has_utc_iso8601_timestamp_including_schema_hook` emits a direct event and a schema-validation hook event, then asserts every `events.jsonl` record has a non-empty ISO-8601 timestamp that parses as timezone-aware UTC (offset `0`). |
