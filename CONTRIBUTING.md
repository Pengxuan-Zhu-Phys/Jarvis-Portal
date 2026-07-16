# Contributing

Jarvis-Portal is the format adapter and registry package for Jarvis IO. Keep changes focused on adapter registration, format-specific reads/writes, and package integration points.

Jarvis-HEP remains responsible for YAML IO block parsing, runtime path markers, expression evaluation, sample context construction, artifact policy, logging integration, and deciding which variables are read or written.

## Workflow

1. Create a branch for the change.
2. Install development dependencies:

   ```bash
   python -m pip install -e ".[dev]"
   ```

   Core format libraries (`pyslha`, `xslha`) install with the package. No separate HEP extras are required.

3. Make the smallest practical change.
4. Add or update tests for behavior changes.
5. Run the checks that apply:

   ```bash
   ruff check .
   python -m pytest
   python -m build
   ```

## Coding Style

- Follow the existing small-module style.
- Keep adapters independent from Jarvis-HEP runtime classes.
- Use `IOContext` for paths, logging hooks, and blocking work.
- Prefer lazy imports for heavy format libraries so importing `jarvis_portal` stays light.
- Prefer clear exceptions with installation hints when a format library is missing at call time.
- Do not implement sample save/copy/archive inside adapters; that policy stays in Jarvis-HEP.
- Register formats on the correct product surface (`v1` vs `v2`) and keep `EXPOSED_FORMATS` in sync.
- Avoid broad framework additions unless a concrete adapter or integration needs them.

## Testing Expectations

- Use `pytest`.
- Use `tmp_path` for file IO tests.
- Test async adapter methods with `asyncio.run` unless the suite adopts an async pytest plugin.
- Pin V1 vs V2 factories when asserting default registry contents.
- Add adapter tests for registration, supported directions, successful reads/writes, and missing-dependency behavior when applicable.

## Pull Request Checklist

- The change fits Jarvis-Portal ownership.
- README or docs are updated when public behavior changes.
- Tests cover new or changed adapter behavior.
- Surface allow-lists (`EXPOSED_FORMATS`) match intended consumer exposure.
- `ruff check .` passes or the PR explains why it was left to CI.
- `python -m pytest` passes.
- `python -m build` passes for release-facing changes.
