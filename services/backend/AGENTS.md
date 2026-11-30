# Backend Agent Guidelines

[Repository Home](../../README.md) > Backend Agent Guidelines

These instructions apply under `services/backend/` alongside the
[repository-wide guidelines](../../AGENTS.md).

- Follow the [application baseline](../../docs/adr/0005-django-react-application-baseline.md)
  for runtime, database, and dependency choices.
- Follow the [secret-management decision](../../docs/adr/0002-secret-management.md)
  for credential delivery. Keep actual values outside the repository and
  avoid logging them in tests or startup errors.
- Follow the [backend domain boundaries](../../docs/standards/backend-domains.md)
  when adding apps, models, services, or cross-domain behavior.
- Use four-space indentation for Python as configured in
  [`.editorconfig`](../../.editorconfig). Use brief module docstrings for normal
  Python files and comments where intent is unclear. Reserve prominent section
  dividers for `config/settings.py`, where they make configuration groups easier
  to scan.
- Run backend checks from the root `.venv` and document their prerequisites
  when introducing them.

## Related Documents

- [Application baseline](../../docs/adr/0005-django-react-application-baseline.md) - Backend stack decisions.
- [Secret management](../../docs/adr/0002-secret-management.md) - Runtime credential boundary.
- [Backend domain boundaries](../../docs/standards/backend-domains.md) - App ownership and layout.
