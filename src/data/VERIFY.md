# Data module verification

The canonical schema implementation and its verifier suite are recorded as
complete in `PROGRESS.md`. The automated tests and AST lints are the ongoing
verification record; the original red-before-green setup procedure is retired.

- Contract and invariants: [CONSTRAINTS.md](CONSTRAINTS.md)
- Local verifier: `lint_data.py` and `test_schema.py`
- Run the local checks with `make verify-data`; run repository-wide checks with
  `make verify`.
