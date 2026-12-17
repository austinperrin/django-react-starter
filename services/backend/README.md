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

Run the backend type check from the repository root after installing the
development dependencies:

```sh
python3 scripts/ci/check-backend-types.py
```

The check supplies disposable test values outside the repository so the Django
typing plugin can load settings. It does not connect to PostgreSQL or OpenBao.

For the repository and application test path, including PostgreSQL test-database
and cache isolation, see [combined project checks](../../docs/architecture/repository-checks.md#combined-project-checks).
Use its `--backend-only` option to check this service without Node.js.

`GET /api/health/live/` returns `{"status":"ok"}` when the Django process can
serve requests. It does not check PostgreSQL or OpenBao readiness.
The curated browser account routes are available under `/api/auth/`; the
backend does not mount the package's full account URL configuration. Account
owners can view and update their safe profile field, change a password or
verified email address, and use voluntary deactivation and verified reactivation
through these routes. The [identity decision](../../docs/adr/0006-identity-and-authorization.md)
defines the account-state and authorization boundaries.
The account-management routes use a dedicated permission and target-attribute
checks. They can create a pending account for the existing claim flow and permit
safe account lookup and username updates. Account deletion is not exposed.
Protected suspension and restoration use the same account-management policy.
System administrators can manage Django-backed roles, their
permissions, account role assignments, direct permissions, and superuser status
through protected routes. Grant changes record the actor and revoke affected
sessions. The [sensitive-action decision](../../docs/adr/0010-session-scoped-sensitive-action-verification.md)
defines session-scoped grant authorization and personal confirmation.

## Service Layout

- `config/` contains Django entry points, routing, runtime secret loading, and
  settings shared by deployments.
- `apps/identity/` owns the custom user model and its first migration. Follow
  the [backend domain boundaries](../../docs/standards/backend-domains.md)
  when adding other apps.
- `apps/system/` owns service-level operational endpoints, including liveness.
- `tests/` holds backend-wide checks; app behavior can have tests beside its app.

Backend startup also requires a private runtime secrets file, PostgreSQL, and
a shared authentication cache.
For the full startup sequence and local account mail, use the
[local development runbook](../../docs/runbooks/local-development.md).
Follow [Configure OpenBao](../../docs/runbooks/configure-openbao.md) for secret
delivery and [Set Up Local PostgreSQL](../../docs/runbooks/setup-postgresql.md)
for the database, migrations, and backend tests. Follow
[Configure the authentication cache](../../docs/runbooks/configure-authentication-cache.md)
for shared request limits. When a gateway fronts the backend, follow
[Configure trusted proxy addresses](../../docs/runbooks/configure-trusted-proxies.md).
Follow [Configure MFA keys](../../docs/runbooks/configure-mfa-keys.md) before
TOTP enrollment. Implementation progress is tracked in the
[roadmap](../../docs/roadmap/README.md).

## Example Roles

After migrations, run `../../.venv/bin/python manage.py seed_identity` from
`services/backend/` to create four permission-free example roles: Viewer (the
default), Contributor, Manager, and System Administrator. Account creation
requires one default role. The command can be run again without changing an
existing default, role settings, or permissions. Projects can instead provision
their own roles and choose a default. The seed implementation lives in
`apps/identity/seeds/`. Their names suggest potential
application responsibilities, but they do not grant access to product data or
administration on their own. Signed-in users can manage their own accounts.

A project can define permissions for its own resources and assign them to
roles. Viewer could read permitted data; Contributor could create or update it;
Manager could oversee permitted work. System Administrator is a role name, not
a superuser grant. The `is_superuser` flag is managed separately and controls
the privileged administration routes described in the
[identity decision](../../docs/adr/0006-identity-and-authorization.md).
Role assignments are global: tenant, organizational, and resource scopes are
not implemented. Projects that need isolation must design and enforce it in
the backend. Roles do not automatically inherit permissions from other roles.

The API returns a service-unavailable response while no default role exists or
the database cannot be reached. The liveness endpoint remains available to
indicate that the process is running; it does not indicate identity readiness.
If the account service is unavailable after setup, check database access and
whether a default role has been provisioned.

## First Administrator

After configuring runtime secrets, applying database migrations, and setting a
default role as described above, run the one-time command from `services/backend/`:

```sh
../../.venv/bin/python manage.py bootstrap_admin
```

The command prompts for an email and password, then creates the first system
administrator pending email verification. It refuses to create another when a
system administrator already exists. Email verification and sign-in follow the
[identity decision](../../docs/adr/0006-identity-and-authorization.md).

For a disposable local development account, enable backend debug mode and pass
`--skip-email-verification`. This activates the account without marking its
email as verified. The flag is rejected when debug mode is off; never enable
debug mode in a deployed environment. Django's `createsuperuser` remains
available and always creates an account pending verification.

## Related Documents

- [Application baseline](../../docs/adr/0005-django-react-application-baseline.md) - Selected stack and dependency tools.
- [Backend domain boundaries](../../docs/standards/backend-domains.md) - App ownership and layout.
- [Configure OpenBao](../../docs/runbooks/configure-openbao.md) - Local secret delivery.
- [Set Up Local PostgreSQL](../../docs/runbooks/setup-postgresql.md) - Local database setup and checks.
- [Configure the authentication cache](../../docs/runbooks/configure-authentication-cache.md) - Shared rate-limit cache.
- [Configure trusted proxy addresses](../../docs/runbooks/configure-trusted-proxies.md) - Client-address handling.
- [Configure MFA keys](../../docs/runbooks/configure-mfa-keys.md) - TOTP key delivery and rotation.
- [Roadmap](../../docs/roadmap/README.md) - Backend implementation progress.
- [Identity and authorization](../../docs/adr/0006-identity-and-authorization.md) - Account verification and sign-in requirements.
