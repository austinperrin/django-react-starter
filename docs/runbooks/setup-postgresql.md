# Set Up Local PostgreSQL for the Backend

[Docs](../README.md) > [Runbooks](README.md) > Set Up Local PostgreSQL

## Objective and Triggers

Prepare a local PostgreSQL 18 database for backend development and database
tests. The [application baseline](../adr/0005-django-react-application-baseline.md)
selects PostgreSQL for both local development and CI.

## Prerequisites and Access

- Install and start PostgreSQL 18 using the [package or installer for your
  platform](https://www.postgresql.org/download/). Confirm that `psql` can
  connect to the development server. Installation and service commands depend
  on the selected package.
- Have a PostgreSQL cluster administrator create the local role and database.
  Use separate credentials for each developer; do not use production credentials.
- Install the backend dependencies as described in the [backend README](../../services/backend/README.md).

## Procedure

1. Connect to the local `postgres` maintenance database as a cluster
   administrator. Replace `project_backend_dev` below with a role and database
   name unique to this local project. Run these commands in the interactive
   `psql` session:

   ```sql
   CREATE ROLE project_backend_dev LOGIN CREATEDB;
   \password project_backend_dev
   CREATE DATABASE project_backend_dev OWNER project_backend_dev;
   ```

   `\password` prompts for the password without putting it in SQL history.
   `CREATEDB` lets Django create and remove a separate test database. Grant it
   only to the local development role, not a deployed application role.
2. Check the new role's connection from a shell. Enter the password at the
   prompt; do not put it in a command argument or a tracked file:

   ```sh
   psql -h 127.0.0.1 -U project_backend_dev -d project_backend_dev -W -c 'SELECT current_database();'
   ```

   If PostgreSQL runs on another host, set `POSTGRES_HOST` and, if needed,
   `POSTGRES_PORT` before starting Django. Supply a trusted public CA or server
   certificate outside the repository through `PGSSLROOTCERT`. The hostname or
   IP address in `POSTGRES_HOST` must match the certificate. Django requires
   `verify-full` TLS for non-local hosts; it will fail rather than fall back to
   an unverified connection. Set `PGSSLMODE=verify-full` for `psql` checks too.
   For example, replace the placeholders and then verify the connection:

   ```sh
   export POSTGRES_HOST=YOUR_DATABASE_HOST
   export PGSSLROOTCERT=/ABSOLUTE/PATH/TO/TRUSTED_CA_OR_CERT.crt
   export PGSSLMODE=verify-full
   psql -h "$POSTGRES_HOST" -U project_backend_dev -d project_backend_dev -W -c 'SELECT current_database();'
   ```

   Allow the developer's exact client address through the firewall and a
   `hostssl` rule in `pg_hba.conf` for the development database and the `postgres`
   maintenance database. The isolated project checks generate a different test
   database name on each run. PostgreSQL 18 supports a database-name regular
   expression; for example, replace the role and client IP in this rule:

   ```text
   hostssl "/^test_local_[0-9a-f]{24}$" project_backend_dev YOUR_CLIENT_IP/32 scram-sha-256
   ```

   Limit each rule to the development role and use `scram-sha-256`; do not
   broaden access for a deployed application role. Allowing the maintenance
   database avoids Django's fallback warning when creating test databases.
3. Put the role name, database name, and password into the local OpenBao record
   through its protected interface. Follow [Configure OpenBao](configure-openbao.md)
   to start Agent and set `BACKEND_SECRETS_FILE`. Do not copy the password into a
   dotenv file or a shell variable.
4. From `services/backend/`, with PostgreSQL, the shared authentication cache,
   and OpenBao Agent running, apply the project migrations:

   ```sh
   ../../.venv/bin/python manage.py migrate --noinput
   ../../.venv/bin/python manage.py seed_identity
   ```

   The second command provisions example roles and a default for accounts.
   Projects can instead configure their own default role; see
   [Example Roles](../../services/backend/README.md#example-roles).

   Then run the isolated backend tests from the repository root:

   ```sh
   python3 scripts/ci/verify-project.py --backend-only
   ```

   Django uses the configured PostgreSQL role to create a separate test
   database. The test runner removes that database when it finishes normally.
   The command replaces the cache and mailer for the test process. Running
   `manage.py test` directly with development settings can clear the configured
   authentication cache; use it only with separately isolated test services.

## Verification and Evidence

- Confirm `psql` connects as the local role, migrations complete, and backend
  tests pass against PostgreSQL. Record the result in the relevant project work
  item linked from the [roadmap](../roadmap/README.md), without recording
  credentials.
- Run `../../.venv/bin/python manage.py showmigrations` from
  `services/backend/` to confirm the identity migration is applied.

## Recovery and Escalation

- If authentication fails, check the PostgreSQL role, host authentication
  settings, and the OpenBao record. Update the manager record through its
  protected interface; do not print the rendered runtime file.
- If test database creation fails, confirm the local role has `CREATEDB` and
  can connect to the `postgres` maintenance database. Do not grant database
  creation to a deployed application role to make local tests pass.
- Stop on migration errors. Review the migration and database state before
  retrying; do not delete a database that contains work you need to preserve.

## Related Documents

- [Application baseline](../adr/0005-django-react-application-baseline.md) - Database selection.
- [Configure OpenBao](configure-openbao.md) - Private runtime credential delivery.
- [Backend](../../services/backend/README.md) - Dependency installation and service layout.
- [Roadmap](../roadmap/README.md) - Project progress and verification work.
