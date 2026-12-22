# Frontend

[Repository Home](../../README.md) > Frontend

This React/Vite TypeScript service owns the browser application. It has its own
package manifest and lockfile and can run separately from the Django backend.

## Local Development

Use Node.js 26 and npm. If using `nvm`, run `nvm use` from
`services/frontend/`. Then run:

```sh
npm ci
npm run dev
```

The local Vite server forwards `/api/` requests to Django at
`http://127.0.0.1:8000`. Start the backend separately using its
[service instructions](../backend/README.md). Use the frontend origin for
browser testing so session cookies and CSRF requests share one origin.
Open `http://localhost:5173` for local development. Security keys and passkeys
require a valid relying-party domain; the numeric loopback address cannot be
used as that domain. Browser sessions are scoped to their host, and passkeys
are tied to their relying-party domain. Sign in again when switching from
`127.0.0.1` to `localhost`.
The proxy only configures local development; deployment routing remains a
project decision.
The [local development runbook](../../docs/runbooks/local-development.md) covers
starting both services and finding account mail.

## Checks

Run these commands from `services/frontend/`:

```sh
npm run lint
npm test
npm run build
```

The build includes type checking. Run `npm run typecheck` separately when you
want to check types without building. The `npm run build:assets` command builds
without type checking; CI runs the type check explicitly before that command.

The app handles browser sessions, registration, email verification, password
recovery, invitation and legacy-account setup, TOTP and recovery challenges,
and self-service account settings.
Eligible signed-in accounts can list, enroll, and remove authenticator apps and
security keys or passkeys after verification. First-time authenticator
enrollment is also available when a required method blocks access. Enrolled
methods can be used for sign-in and sensitive-action confirmation. Accounts
with an enrolled factor can generate and replace one-time recovery codes.
Signed-in navigation separates profile and security
settings; authorized users can also view, invite, and update accounts.
System administrators can list and create roles, edit their names and security
requirements, inspect and assign permissions, delete eligible roles, and assign
roles to accounts. They can also grant or remove superuser access
for another account and manage user permissions assigned directly to an account separately from role
permissions. Permission changes are reviewed before saving, and identity
verification is requested when the grant-authorization window has expired.
Changes to a role can sign out accounts assigned to it. New roles start without
permissions. Remaining review work is tracked in the
[roadmap](../../docs/roadmap/README.md).

## Layout

- `src/` contains browser application code. `src/index.css` owns theme tokens,
  and `src/App.css` owns shared layout and control styles.
- `tests/` checks the browser-to-API session boundary.
- `vite.config.ts` owns the local server and API proxy configuration.
- `package.json` and `package-lock.json` own direct and resolved dependencies.

## Related Documents

- [Backend](../backend/README.md) - API startup and prerequisites.
- [Application baseline](../../docs/adr/0005-django-react-application-baseline.md) - Selected runtime and service boundaries.
- [Roadmap](../../docs/roadmap/README.md) - Frontend delivery and verification.
