# Frontend Agent Guidelines

[Repository Home](../../README.md) > Frontend Agent Guidelines

These instructions apply under `services/frontend/` alongside the
[repository-wide guidelines](../../AGENTS.md).

- Follow the [application baseline](../../docs/adr/0005-django-react-application-baseline.md)
  for the React, Vite, TypeScript, Node, npm, and browser-to-API boundaries.
- Keep browser-facing authorization hints separate from API enforcement. Follow
  the [identity decision](../../docs/adr/0006-identity-and-authorization.md)
  when adding account journeys or management views.
- Keep dependencies in this service's manifest and lockfile. Run its test, lint,
  type, and build checks after changing application code.
- Keep service instructions here; place shared conventions in their canonical
  standards and link to them.

## Related Documents

- [Repository-wide agent guidelines](../../AGENTS.md) - Shared workflow and review rules.
- [Application baseline](../../docs/adr/0005-django-react-application-baseline.md) - Frontend stack and API boundary.
- [Identity and authorization](../../docs/adr/0006-identity-and-authorization.md) - Account and permission behavior.
