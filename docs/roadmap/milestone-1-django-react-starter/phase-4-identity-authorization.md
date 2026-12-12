# Phase 4: Add Identity and Authorization

[Docs](../../README.md) > [Roadmap](../README.md) > [Milestone 1](README.md) > Phase 4

## Goal and Prerequisites

**Goal:** Users can register, verify their email, sign in, recover access, manage
their own account, and request reactivation. Authorized administrators can manage
accounts and grants through APIs that enforce role permissions and a small
attribute policy.

**Prerequisites:** [Phase 3](phase-3-backend.md) provides the PostgreSQL-backed
API and initial user model. The accepted
[identity decision](../../adr/0006-identity-and-authorization.md) defines the
account and authorization boundaries. Follow the accepted
[account security](../../adr/0007-high-assurance-account-security.md) and
[authentication implementation](../../adr/0008-account-authentication-implementation.md)
decisions when implementing the account flows.

## Delivery Order

Each group should leave a testable result and a clear handoff to the next group.
Track tested building blocks separately from published account journeys. Mark a
public journey complete only after its route and security checks work together.
Complete each group before starting the next. Group 3 prepares and verifies the
account flows behind closed routes. Group 4 adds the MFA controls, publishes
those routes, and verifies the public account journeys.

| Order | Result | Depends on |
| :--- | :--- | :--- |
| 1. Decide and prove | Evaluate MFA storage and account-level failure limits, then approve the security and implementation decisions | Phase 3 and ADR-0006 |
| 2. Establish access foundations | Roles, account eligibility, sessions, CSRF, limits, and revocation work against PostgreSQL | Approved decisions |
| 3. Prepare local account lifecycle | Registration, verification, sign-in, recovery, and claim flows pass isolated tests behind closed routes | Access foundations |
| 4. Complete authentication assurance and publish account routes | MFA controls protect the account flow; public account journeys pass with those controls | Prepared account flows and accepted security decisions |
| 5. Complete account management | Self-service, role and attribute authorization, and protected account and grant APIs use the same assurance rules | Published account journeys and authentication assurance |
| 6. Verify Phase 4 | Full user and administrator journeys pass against PostgreSQL, including denied and recovery paths | All preceding groups |

## Development Checklist

### 1. Decide and prove

- [x] Run isolated feasibility probes for TOTP encryption, hash-only recovery,
  headless MFA completion, and persistent PostgreSQL attempt limits. Record
  their limits in the authentication decision.
- [x] Review and accept the account security and authentication implementation
  outcomes. Record the decision owner and approval dates.

### 2. Establish access foundations

- [x] Use Django groups and permissions with explicit role assignments as the
  source of grants. Add four permission-free example roles without selecting
  product roles; require an enabled assignment for account eligibility.
- [x] Implement one same-origin browser session boundary with CSRF, server-side
  idle and overall limits, account-wide revocation, and account-state checks on
  existing sessions.

### 3. Prepare local account lifecycle

- [x] Apply the selected password baseline: long passphrases, common and
  compromised-choice screening, Argon2id for new hashes, and verification of
  earlier supported hashes.
- [x] Add a shared Valkey cache, trusted client-address selection, generic
  claim and recovery request responses, and a persistent password-authenticator
  failure ceiling.
- [x] Build and test one curated browser route set for registration, email
  verification and resend, sign-in and sign-out, password recovery, and
  current-user access. Keep it unmounted until the assurance checks are ready.
- [x] Build and test a distinct claim flow for explicitly claimable accounts
  created without a password. Keep ordinary recovery unavailable to other
  passwordless accounts.
- [x] Finish shared limits for signup, verification, recovery, claim, and
  sign-in, plus local mail tests and configurable production mail delivery.

### 4. Complete authentication assurance and publish account routes

- [x] Encrypt TOTP seeds with versioned keys and store only hashes of
  project-owned, single-use recovery codes. Test rotation, tampering, and
  concurrent redemption against PostgreSQL.
- [x] Check live superuser and enabled-role MFA requirements. Restrict a
  required session without a factor to enrollment routes; require a current,
  account-bound MFA step for protected requests when a factor is enrolled.
- [x] Add unpublished TOTP-only login and reauthentication challenges that
  reject legacy package recovery codes. Enforce a persistent, per-factor
  failure ceiling and test concurrent reservations against PostgreSQL.
- [x] Add unpublished project-owned recovery-code login and reauthentication
  routes. Consume only hash-only codes once and enforce a persistent account
  failure ceiling under concurrent PostgreSQL requests.
- [x] Deliver the factor-encryption key through OpenBao and test startup,
  enrollment, and rotation with the configured runtime secret boundary.
- [x] Add TOTP and passkey enrollment and protected factor management. Issue
  and replace project-owned recovery codes securely. Require recent
  reauthentication for factor changes.
- [x] Enforce the consecutive-failure ceiling for each factor and provide an
  independently verified recovery or rebinding path.
- [x] Record redacted authentication, recovery, account-state, and grant-change
  events without credentials, tokens, or recovery codes.
- [x] Prove TOTP, passkey, and project-owned recovery routes with the custom
  user and every account completion path. Exclude legacy package recovery codes;
  password reset and email ownership alone cannot remove or satisfy MFA.
- [x] Mount and verify the complete account journeys, including MFA gates and
  denied paths, against PostgreSQL.

### 5. Complete account management

- [x] Add self-service profile, email and password changes, voluntary
  deactivation, and verified reactivation. Require recent reauthentication for
  email and password changes; keep administrator suspension separate.
- [x] Add an account-level attribute-policy example. Enforce role and attribute
  checks in detail, list, create, update, and delete paths where applicable.
- [x] Add protected user, group, and grant-management APIs with delegated-manager
  target limits, superuser-only grant control, self-lockout prevention, and
  last-superuser safeguards. Enforce session-scoped grant authorization and actor
  attribution for grant changes, and keep authorization in the API.

### 6. Verify Phase 4

- [x] Test complete registration, verification, sign-in, recovery, self-service,
  and administrator journeys against PostgreSQL.
- [x] Test anonymous, permitted, and denied requests, including CSRF, account
  enumeration, session restart and revocation, MFA recovery and role changes,
  list filtering, and unauthorized grant attempts. Deny sessions for suspended
  accounts and accounts without roles.
- [x] Confirm each public account action has one implementation and no alternate
  route bypasses its limits, session checks, or MFA gate.

## Review Checklist

- [x] Confirm the decision log and dependency manifest match the implementation.
- [x] Review cache capacity and concurrency, trusted proxy settings, mail
  delivery, factor storage, and security-event redaction.
- [x] Verify changes to an account, role, or factor take effect in existing
  sessions and cannot elevate a password-only session.
- [x] Review user-model migrations, test isolation, and behavior from a clean
  checkout with PostgreSQL.

## Exit Criteria

- [x] A developer can register, verify, sign in, manage and deactivate an
  account, and use a verified reactivation path. Authorized administrators can
  suspend and restore accounts and manage grants through the API.
- [x] Tests show unauthorized data and actions are denied by the API without
  relying on frontend controls or product-specific models.
- [x] The approved account and security decisions describe the delivered
  behavior, with one public implementation for each account action and no
  redundant authentication dependency.

## Progress and Evidence

**Last review:** 2026-12-11. **Status:** Completed. Groups 1 through 6, the
review checklist, and the exit criteria are verified. PR #14 passed its hosted
checks and merged on 2026-12-11.

**Delivered in this phase:** The accepted security decisions, role assignments,
session limits, account and claim flows, password policy, shared request limits,
trusted proxy selection, production SMTP configuration, encrypted TOTP storage,
hash-only recovery codes, and a live MFA session gate. OpenBao Agent delivered
the first MFA key; Django startup and TOTP enrollment passed with its rendered
file and a disposable PostgreSQL test database. Rotation passed against an
isolated runtime file using the same loader. The curated factor routes require
a fresh account-bound proof for factor changes.
They support TOTP setup, passkey registration, and one-time recovery-code
issuance and replacement with a notification. A required account cannot remove
its last usable factor. Factor changes revoke existing sessions, and removal
of the last optional factor invalidates old recovery codes. Curated WebAuthn
login and reauthentication now count failed proofs against the identified,
account-bound credential, disable it at the persistent ceiling, and require
user verification. A saved project-owned recovery code can give a fresh MFA
proof to a required account and enroll a replacement passkey when its TOTP
factor is disabled. The
[authentication implementation record](../../adr/0008-account-authentication-implementation.md#initial-integration-evaluation)
owns the package feasibility findings; the
[MFA key runbook](../../runbooks/configure-mfa-keys.md) owns key delivery and
rotation steps.

An [operator recovery procedure](../../runbooks/recover-mfa-access.md) now
defines independent identity review before issuing two limited, single-use
codes for accounts that have lost all factors and saved codes. The command
revokes earlier sessions, invalidates older codes, and clears the recovery-code
failure lock. A maintainer must still verify identity using a project-approved
source outside the account's email and password; the command cannot establish
identity by itself.

The [identity security event record](../../architecture/identity-security-events.md)
now stores allowlisted action names, account UUIDs or role IDs, and timestamps.
It records authentication, recovery, account-state, and grant changes without
free-form request data. Protected management operations record the actor's UUID
in the same transaction as the change.

Signed WebAuthn tests now cover enrollment, login, and reauthentication with a
generated key. They reject wrong origin, cross-origin use, an incorrect challenge,
an invalid signature, and missing user verification. The installed FIDO2 server
accepts a cross-origin response by default; the curated registration and
authentication inputs now reject it. Tests also show that email verification,
account claim, and password reset leave pre-enrolled MFA in place. Legacy package
recovery codes cannot satisfy the curated challenge; project-owned codes can.
A malformed credential or one not bound to the account cannot be charged to a
specific factor; the shared account rate limit still applies.

The curated account routes are mounted under `/api/auth/` on the backend's real
URL configuration. Mounted tests cover signup, verification, sign-in, sign-out,
password reset, account claim, a required account's first-factor gate, and an
existing session after its factor is disabled. The root URL configuration does
not include django-allauth's full account URLs, so its legacy recovery-code
route is not public. Adding `tests/__init__.py` also makes the existing
backend-wide checks and these mounted tests part of Django's default test run.

Self-service now exposes only the account owner's safe profile fields. Password
and email changes require fresh reauthentication; a replacement email becomes
the login address only after proof sent to that address. Both changes revoke
existing sessions. Voluntary deactivation also revokes sessions, while a
verified email link can restore only a self-deactivated account. Suspension
cannot be undone through that path, and the last active superuser cannot
self-deactivate. These flows and their denied paths passed against disposable
PostgreSQL in the full backend suite.

An account management policy now combines the dedicated Django permission with
target attributes. A delegated manager can list, inspect, create, and update
ordinary accounts, while superusers and other managers are filtered out of its
list and denied on detail and update. Creation produces a pending, claimable
account without a password or elevated grants. Updates accept only the safe
username field; protected fields are rejected. Account deletion is unavailable
because retention is a later project decision. The policy was tested against
PostgreSQL on the list, detail, create, update, and denied delete paths.

A delegated manager can suspend and restore only ordinary accounts using their
authorized session; restoration returns an unverified local account to pending
verification. Existing sessions are revoked
on state change. The service prevents self-suspension and protects the last
active superuser. It records the manager's UUID alongside the state event in
the same transaction.

The management batch adds superuser-only role, group-permission, direct
permission, role-assignment, and superuser controls. Changes use the
session-scoped authorization in [ADR-0010](../../adr/0010-session-scoped-sensitive-action-verification.md),
record the actor's UUID, and invalidate affected sessions.
The API protects the default role, enabled assignments, and self-grant changes.
The reviewed management batch was committed as `d52dcce`. Its 24 focused
management, account-policy, and MFA-policy tests passed against an isolated
PostgreSQL 17 database. The full backend run passed 157 tests, with two shared
cache tests skipped because that isolated run used an in-process cache; those
two tests passed separately against the configured Valkey service. The local
PostgreSQL cluster and its temporary credentials were removed after the run.

The Backend Checks job on PR #14 passed against PostgreSQL 18.7 and
Valkey 9.1.4 together. It applied the migrations, ran all 158 backend tests
without skips, checked backend types, and left the checkout unchanged. The
isolated PostgreSQL 17 and Valkey runs provided earlier separate coverage.

The Group 6 route audit found 37 published URL patterns with unique paths and
names. The root configuration mounts only the curated identity routes and the
health endpoint; it does not mount django-allauth's alternate account routes.
The mounted-route tests also reject representative legacy account paths. A
separate grant test now checks that removing an account's final enabled role
revokes its existing session and leaves the account ineligible for access.

The WebAuthn baseline now explicitly requires user verification and keeps
passwordless passkey sign-in, passkey signup, and trusted-browser bypasses off.
Django's system check and the resolved django-allauth settings passed; signed
passkey ceremonies are exposed only through the curated routes.

The repository suite initially found seven links to the Phase 4 page after the
one-time initializer removed it. Commit `4e43549` redirects those links to the
completed Milestone 1 record. All 36 local developer-script tests passed, and
the hosted Repository Checks and Pull Request Title workflows passed on that
commit. The accepted decisions and dependency manifest match the delivered
routes and packages; no second authentication package is installed. The cache,
proxy, mail, factor, and security-event controls were reviewed with their
runbooks and regression tests. The hosted backend workflow verified migrations
and tests from a clean checkout. The schedule variance moved from At risk to
On track because these checks passed ahead of the planned Phase 4 end date.

**Closeout:** [PR #14](https://github.com/austinperrin/django-react-starter/pull/14)
merged on 2026-12-11 after Backend Checks, Repository Checks, External Checks,
and Pull Request Title passed on commit `5094d58`. Its merge date is the actual
end date in the roadmap schedule. [Phase 5](phase-5-frontend.md) can begin from
the merged API baseline.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Backend baseline](phase-3-backend.md) - PostgreSQL and API prerequisites.
- [Architecture Decision Records (ADRs) index](../../adr/README.md) - Decision status.
- [Identity and authorization](../../adr/0006-identity-and-authorization.md) - Accepted account and access boundaries.
- [Account security and MFA baseline](../../adr/0007-high-assurance-account-security.md) - Factor and abuse-control requirements.
- [Authentication implementation](../../adr/0008-account-authentication-implementation.md) - Selected account-flow tools.
- [Configure the authentication cache](../../runbooks/configure-authentication-cache.md) - Shared request-limit setup.
- [Configure trusted proxy addresses](../../runbooks/configure-trusted-proxies.md) - Client-address trust setup.
- [Configure MFA keys](../../runbooks/configure-mfa-keys.md) - TOTP key delivery and rotation.
- [Recover MFA access](../../runbooks/recover-mfa-access.md) - Operator verification and limited recovery-code issuance.
- [Identity security events](../../architecture/identity-security-events.md) - Recorded event fields, sources, and limits.
