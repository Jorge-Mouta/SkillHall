# Diff Regression Checklist

## High-Signal Diff Patterns
- **Signature drift:** Reordered arguments, removed optional kwargs, or changed default values break callers silently.
- **Swallowed errors:** Bare `except:` / `except Exception: return None` turns loud bugs into silent data corruption.
- **Deleted guards:** Removed bounds checks, auth checks, or null checks inside `-` lines.
- **Code-without-tests:** Logic changes in `src/` or `lib/` with zero changes in `tests/` or `fixtures/`.
