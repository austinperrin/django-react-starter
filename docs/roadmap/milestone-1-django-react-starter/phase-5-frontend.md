# Phase 5: Build the Frontend Baseline

[Docs](../../README.md) > [Roadmap](../README.md) > [Milestone 1](README.md) > Phase 5

## Goal and Prerequisites

**Goal:** A React/Vite TypeScript frontend builds, supports registration and
self-service account management, and lets authorized administrators manage
accounts and access grants through the local API.

**Prerequisites:** [Phase 3](phase-3-backend.md) provides the API boundary and
[Phase 4](phase-4-identity-authorization.md) provides session and permission behavior.

## Delivery Order

Each group delivered a reviewable part of the frontend. The final review covered
complete journeys, including denied access and changed permissions.

| Group | Outcome | Status |
| :--- | :--- | :--- |
| 1. Application foundation | Frontend, API proxy, and session states | Implemented; checks passed |
| 2. Account journeys | Registration, recovery, sign-in, and self-service | Implemented; browser checks passed |
| 3. Security methods | Required enrollment, challenges, and recovery | Implemented; browser checks passed |
| 4. Administration | Account, role, and permission management | Implemented; browser checks passed |
| 5. Verification | Clean setup and complete browser journeys | Complete |

## Development Checklist

### 1. Application foundation

- [x] Add the React/Vite application, package manifest, and lockfile.
- [x] Configure local API access and handle signed-in, signed-out, and denied states.
- [x] Document frontend structure and development commands.

### 2. Account journeys

- [x] Add email-first registration, verification, password recovery, and sign-in.
- [x] Add account settings, deactivation, and verified reactivation. Confirm
  new passwords and explain when an administrator must restore a suspended account.

### 3. Security methods

- [x] Support first-time TOTP enrollment for eligible accounts, authentication
  challenges, security-method listing, and recovery code generation.
- [x] Allow an authenticator app to be added after a security key or passkey,
  using fresh verification from an existing method.
- [x] Let users remove an authenticator after fresh verification, subject to
  the required-security-method policy.
- [x] Allow an existing security key or passkey to complete a sign-in challenge.
- [x] Allow an existing security key or passkey to confirm personal account
  changes, authenticator removal, and recovery-code generation.
- [x] Allow an existing security key or passkey to confirm administrator
  grant changes.
- [x] Allow signed-in users to enroll a security key or passkey after fresh
  confirmation.
- [x] Display security key and passkey names and allow removal after fresh
  confirmation, subject to the required-security-method policy.
- [x] Show usable confirmation methods and select an appropriate default in
  personal and administrator flows. Passkey enrollment, personal account
  changes, security-method removal, authenticator setup, and recovery-code
  generation, and administrator confirmation filter by usable factors and
  unlocked, remaining recovery codes.
- [x] Explain disabled methods and guide users through recovery and replacement;
  verify recovery for a required account with no usable method.
- [x] Encourage users to save recovery codes or add another method after their
  first enrollment.
- [x] Enable and verify account notifications for security-method additions and
  removals, including guidance for unexpected changes.

### 4. Administration

- [x] Add account listing, invitations, username changes, suspension, and
  restoration with backend-enforced access checks.
- [x] List and create roles and assign existing roles to accounts, handling
  session confirmation and concurrent assignment changes.
- [x] Show a selected role’s current permissions by name.
- [x] Edit role names and security-method requirements with stale-data checks.
- [x] Delete eligible roles with confirmation, protected-role checks, and
  stale-data handling.
- [x] Assign permissions to roles with session authorization and stale-data
  handling.
- [x] Grant or remove superuser status for another account with
  explicit confirmation, session authorization, and stale-data checks.
- [x] Manage directly assigned user permissions with authorization, review, and
  stale-data handling; distinguish permissions inherited from roles.

### 5. Verification

- [x] Run focused frontend tests, type checks, lint, and build during development.
- [x] Verify a clean frontend installation with the documented Node version and
  rerun the frontend checks.
- [x] Review registration, email verification, sign-in, password recovery,
  profile changes, and account deactivation and reactivation in the browser.
- [x] Review required enrollment, authenticator and passkey sign-in, recovery
  codes, method changes, notifications, and cancelled or denied actions in the
  browser using test accounts.
- [x] Review administrator account, role, user-permission, and role-permission
  journeys, including expired verification and access changes, using test data.

### Security-method follow-ups

These improvements are recorded for later prioritization and are not Phase 5
exit criteria:

- [ ] Offer a passkey as the first method for an account restricted pending
  required enrollment.
- [ ] Allow users to rename enrolled security keys and passkeys.
- [ ] Decide and document passkey browser support and improve fallback guidance.
- [ ] Explain recovery-code consumption when a subsequent action fails.

### Future browser verification

- [ ] Consider automating critical browser journeys across the frontend and
  backend, including account access and authorization denial. This is a future
  improvement and is not a Phase 5 exit criterion. The browser journeys recorded
  below were verified during the phase.

## Review Checklist

- [x] Verify clean install, development start, tests, type checks, and build.
- [x] Verify the frontend reaches the backend and handles session and CSRF
  behavior without production-only settings.
- [x] Verify management views show the allowed actions and surface API denials
  when access changes during a session.
- [x] Verify self-service forms cannot edit protected role or account-state
  fields, and that email and recovery links complete their intended flows.
- [x] Check dependency and generated-file treatment against repository standards.

## Exit Criteria

- [x] The local application supports registration, verified sign-in, self-service
  account changes, and authorized administrator management through the API.
- [x] Frontend checks pass from a clean checkout.

## Progress and Evidence

Phase 5 is complete and was reviewed and merged in
[PR #19](https://github.com/austinperrin/django-react-starter/pull/19) on
2026-12-15 after the final pull request checks passed. Work started on
2026-12-11. The React/Vite application,
local API proxy, session and MFA challenge screens, email-first registration,
email verification, password recovery, account settings, identity confirmation,
deactivation, and reactivation were delivered in this phase. Email-first
registration replaces the prior password-first signup flow as recorded in
[ADR-0009](../../adr/0009-email-first-registration.md). Administrators can list
and create roles with an optional
security-method requirement, edit those fields, inspect current permissions,
assign permissions, and delete eligible roles; new roles
start without permissions. The seed data
uses four domain-neutral example roles, with Viewer as the default. The frontend
also supports assigning existing roles to
accounts with a server-side check against concurrent changes. The account
management screen also supports listing, invitations, username updates,
suspension, and restoration. Grant changes use session-scoped authorization
from [ADR-0010](../../adr/0010-session-scoped-sensitive-action-verification.md);
personal security actions request separate confirmation.
Authenticator enrollment is available to eligible signed-in accounts, including
those with a passkey, and to accounts restricted until they establish a required method.
Signed-in accounts can list their methods and generate recovery codes when eligible.
An existing passkey or security key can complete a sign-in challenge in a
compatible browser. Personal account security actions and administrator grant
changes also accept passkey confirmation. Signed-in users can enroll and remove
named security keys and passkeys. The security-method review improvements in
this phase are implemented; optional follow-ups are listed separately. Focused
frontend checks and backend identity tests have passed during development. On
2026-12-13, a fresh dependency install
and all frontend checks passed in an isolated service copy using Node 24, which
is outside the declared Node 26 range. The frontend and its local account proxy
responded, and the repository did not track frontend dependency or build
directories. The development Mac runs macOS 12.7.6 and cannot run the official
Node 26 binary, which requires macOS 13.5 or later.

On 2026-12-14, a clean copy of the committed frontend at `ca6109b` was installed
in an isolated Ubuntu container with Node 26.15.0 and npm 11.21.3. `npm ci`,
all 38 frontend tests, lint, type checking, and the production build passed.
The temporary container was removed after verification.

Also on 2026-12-14, a clean repository checkout at `e5adbb9` was copied into an
isolated Ubuntu container. Under Node 26.15.0, `npm ci`, all 38 frontend tests,
lint, type checking, and the production build passed. The checkout remained
clean, and the temporary container was removed. The repository suite also
passed from a clean checkout on the development Mac with five integration tests
skipped. External linters and hosted CI were not part of that suite.

The first hosted backend check on the Phase 5 pull request failed because a
passkey-to-authenticator test relied on an MFA encryption key outside its own
fixture. The fixture was isolated and the final hosted backend checks passed.

Subsequent isolated browser checks covered registration and email verification,
password reset, deactivation and reactivation, profile changes, administrator
role dialogs, and member access restrictions. A virtual authenticator was used
to exercise passkey enrollment, sign-in and removal, recovery codes, and security
notifications. These checks use synthetic accounts. They exposed an
incompatibility between passkeys and the
numeric loopback address; local development now uses `localhost` and warns
before verification on the numeric address. The latest frontend changes passed
checks on Node 24.

On 2026-12-14, the committed checkout at `0e2e4fc` passed `npm ci`, all 39
frontend tests, lint, type checking, and the production build under Node 26.15.0
and npm 11.21.3 in an isolated Ubuntu container. The checkout remained clean,
and the temporary container was removed afterward.

On 2026-12-15, an isolated Chrome journey using synthetic accounts and a
temporary local PostgreSQL instance exercised administrator role creation,
role-permission changes, role assignment, direct user-permission changes, and
member access restrictions. The resulting role, assignment, and direct
permissions were checked in the test database. A second journey used a shortened
verification timeout to check expiration, cancellation without creating a role,
and recovery-code confirmation. Another administrator removed the first account's
superuser access; its existing session returned to sign-in on reload. Both
journeys used synthetic accounts and a disposable local PostgreSQL instance.
An additional isolated browser journey verified that a superuser without a
required security method could not access the profile API, completed first-time
authenticator enrollment with the displayed QR setup, and signed in using the
new authenticator. An attempt to remove the only required method was denied and
the method remained enrolled.

Further browser checks covered administrator-created accounts and setup email,
username edits, suspension and restoration, and canceled and completed role
deletion. A separate journey completed an email change through its link and
signed in with the new address. Twenty self-service and account-management
policy tests passed using a disposable PostgreSQL instance. These browser
journeys used synthetic accounts; test mail was captured locally. Dependency and
build directories are ignored and the frontend lockfile is tracked.

An isolated browser check also changed a synthetic administrator's access
directly in the test database while keeping its session open. The backend denied
subsequent role and account management requests, and the frontend displayed the
corresponding messages and removed those navigation options. No denied role was
created. The test deliberately retained the session to exercise the denial path;
normal administrator access changes also revoke affected sessions.

On 2026-12-14, the local frontend proxy returned a CSRF token to an anonymous
client and denied anonymous access to the profile, security-method,
recovery-code, and role endpoints. This is a read-only smoke check; it does
not replace authenticated browser journeys or clean-install verification.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Backend baseline](phase-3-backend.md) - API dependency.
- [Identity and authorization](phase-4-identity-authorization.md) - Session and permission behavior.
- [Dependency management](../../standards/dependencies.md) - Package rules.
