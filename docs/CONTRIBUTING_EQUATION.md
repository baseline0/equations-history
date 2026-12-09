# Contributing an Equation

Each equation module lives in `src/equations_history/equations/<topic>.py` and must provide:

1. A SymPy expression assigned to a module-level name.
2. A `NARRATIVE` dict with `title`, `context`, `citations` (list), `usage`.
3. A test in `tests/unit/test_<topic>.py` asserting the expression evaluates and the narrative keys exist.

## Checklist

- [ ] SymPy expression defined and exported via `__all__`
- [ ] Narrative with title/context/citations/usage
- [ ] Unit test added and passing (`just test-unit`)
- [ ] CLI exposes via `learn <topic>` (auto-discovered by registry)
- [ ] `pyright` clean (no new baseline entries)
