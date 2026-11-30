# Backend

[Repository Home](../../README.md) > Backend

This Django service owns the API and its PostgreSQL data. The dependency
manifest and lockfile live here; local development uses the repository's root
`.venv`.

## Install Dependencies

Install [Python 3.14](../../docs/adr/0005-django-react-application-baseline.md)
and [`uv`](https://docs.astral.sh/uv/getting-started/installation/). From the
repository root, run:

```sh
UV_PROJECT_ENVIRONMENT="$PWD/.venv" uv sync --project services/backend --locked --inexact
```

The explicit environment path prevents `uv` from creating a second `.venv`
under `services/backend/`. The `--inexact` option preserves unrelated tools in
the shared root environment.

Backend startup also requires a private runtime secrets file and PostgreSQL.
Follow [Configure OpenBao](../../docs/runbooks/configure-openbao.md) for secret
delivery. Local database setup and backend checks are tracked in
[Phase 3](../../docs/roadmap/milestone-1-django-react-starter/phase-3-backend.md).

## Related Documents

- [Application baseline](../../docs/adr/0005-django-react-application-baseline.md) - Selected stack and dependency tools.
- [Configure OpenBao](../../docs/runbooks/configure-openbao.md) - Local secret delivery.
- [Phase 3](../../docs/roadmap/milestone-1-django-react-starter/phase-3-backend.md) - Backend implementation progress.
