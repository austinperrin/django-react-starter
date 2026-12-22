# Run the Application Locally

[Docs](../README.md) > [Runbooks](README.md) > Run the Application Locally

## Objective and Prerequisites

Use this procedure to start the backend and frontend together or work on either
service separately. It assumes a development checkout and development-only
credentials. Install Git, Python 3.14, `uv`, Node.js 26, and npm as described in
the [backend](../../services/backend/README.md) and
[frontend](../../services/frontend/README.md) instructions.

For backend or full-stack work, prepare PostgreSQL and a development role using
the [PostgreSQL runbook](setup-postgresql.md), a shared authentication cache using
the [cache runbook](configure-authentication-cache.md), and the private runtime
settings file using the [OpenBao runbook](configure-openbao.md). Configure the
[MFA keys](configure-mfa-keys.md) before authenticator enrollment. These services
can be local or separate development servers; use the connection and trust
settings appropriate to those servers.

## Install and Start

For frontend-only work, start at step 3. For backend-only work, complete steps
1 and 2; the backend does not require Vite.

1. From the repository root, install backend dependencies:

   ```sh
   UV_PROJECT_ENVIRONMENT="$PWD/.venv" uv sync --project services/backend --locked --inexact
   ```

2. In the terminal that will run Django, configure `BACKEND_SECRETS_FILE` and
   `BACKEND_DEBUG=1` using the [OpenBao procedure](configure-openbao.md). If the
   database is remote, also configure `POSTGRES_HOST`, `POSTGRES_PORT` when
   needed, and `PGSSLROOTCERT` as described in the
   [PostgreSQL procedure](setup-postgresql.md). With the development services
   available, apply migrations and start the backend:

   ```sh
   cd services/backend
   ../../.venv/bin/python manage.py migrate --noinput
   ../../.venv/bin/python manage.py seed_identity
   ../../.venv/bin/python manage.py runserver 127.0.0.1:8000
   ```

   The seed command provides example roles and a default for new accounts;
   see [Example Roles](../../services/backend/README.md#example-roles) for
   customization. Keep this terminal open. To create the first administrator, follow the
   [backend bootstrap instructions](../../services/backend/README.md#first-administrator)
   in a separate terminal with the same runtime settings and database variables.
3. In a second terminal, select Node.js 26. If using `nvm`, run `nvm use` from
   `services/frontend/`. Then install the frontend dependencies and start Vite:

   ```sh
   cd services/frontend
   npm ci
   npm run dev
   ```

   Open `http://localhost:5173`. Vite forwards `/api/` requests to the backend.
   The frontend can start without Django for layout work, but account features
   require the backend. Django can run without Vite for backend work.

## Mail and Verification

With `BACKEND_DEBUG=1` and no SMTP settings in the runtime record, account mail
is printed in the Django terminal. Registration, verification, recovery, and
email-change messages include the links or codes needed for their flows. If
SMTP settings are present, mail goes to the configured server instead. Treat
messages and links as private; do not paste them into issues or shared logs.
Console messages can use quoted-printable encoding, which wraps a long link
with an equals sign at the end of a line. Remove the soft line break and its
equals sign when copying the link, or decode the message before opening it.

Use the [combined project checks](../architecture/repository-checks.md#combined-project-checks)
for a full local verification, or its `--backend-only` mode to test Django
without Node.js. The [frontend instructions](../../services/frontend/README.md#checks)
list standalone frontend checks. The test command uses a separate database and
in-memory cache and mailer; its shared-cache limitations are documented there.

## Recovery

- If Django reports that `BACKEND_SECRETS_FILE` is missing, set it in the same
  terminal as the server or test command and confirm Agent has rendered the file.
- If a remote PostgreSQL TLS connection fails, confirm `PGSSLROOTCERT` names the
  trusted public CA or server certificate and the server address matches it.
- If the frontend reports the account service is unavailable, check that Django
  is listening on port 8000 and inspect its terminal for startup errors.
- Stop each development server in its own terminal. Follow the OpenBao runbook
  when stopping Agent and removing its private runtime file.

## Related Documents

- [Backend](../../services/backend/README.md) - Backend dependencies and administrator setup.
- [Frontend](../../services/frontend/README.md) - Frontend commands and structure.
- [Set up local PostgreSQL](setup-postgresql.md) - Database access, migrations, and tests.
- [Configure OpenBao](configure-openbao.md) - Private runtime settings delivery.
