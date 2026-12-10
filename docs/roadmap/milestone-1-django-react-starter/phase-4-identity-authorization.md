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
Complete public account journeys before marking their checklist items done.

| Order | Result | Depends on |
| :--- | :--- | :--- |
| 1. Decide and prove | Evaluate MFA storage and account-level failure limits, then approve the security and implementation decisions | Phase 3 and ADR-0006 |
| 2. Establish access foundations | Roles, account eligibility, sessions, CSRF, limits, and revocation work against PostgreSQL | Approved decisions |
| 3. Complete local account lifecycle | One public registration, verification, sign-in, recovery, and account-claim path with shared abuse controls | Access foundations |
| 4. Complete authentication assurance | Passkeys, TOTP, recovery codes, restricted enrollment, recent reauthentication, and security events protect the account flow | Lifecycle and MFA proof |
| 5. Complete account management | Self-service, role and attribute authorization, and protected account and grant APIs use the same assurance rules | Authentication assurance |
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

### 3. Complete local account lifecycle

- [ ] Expose one tested path each for registration, email verification and
  resend, sign-in and sign-out, password recovery, and current-user access.
  Preserve the accepted email, account-state, and default-role rules.
- [ ] Add a distinct claim flow for explicitly claimable accounts created without
  a password. Do not make every passwordless account claimable.
- [ ] Apply the selected shared abuse controls and generic public responses to
  sign-in, signup, verification, recovery, and claim requests. Verify the
  consecutive-failure bound for account authenticators and local mail
  delivery and keep production delivery configurable.
- [x] Apply the selected password baseline: long passphrases, common and
  compromised-choice screening, Argon2id for new hashes, and verification of
  earlier supported hashes.

### 4. Complete authentication assurance

- [ ] Prove the selected factor integration with the custom user, every account
  completion path, and the consecutive-failure policy. Revise the decisions if
  the implementation cannot meet them.
- [ ] Offer passkeys, TOTP, and single-use recovery codes. Require MFA for
  superusers by default, honor role requirements, and allow optional enrollment
  where no role requires MFA.
- [ ] Restrict accounts that require MFA but have no enrolled factor to enrollment
  and sign-out. Check current grants and factor state on protected requests.
- [ ] Require recent reauthentication for sensitive account and grant changes.
  Ensure password reset and email ownership alone cannot remove or satisfy MFA.
- [ ] Record redacted authentication, recovery, account-state, and grant-change
  events without credentials, tokens, or recovery codes.

### 5. Complete account management

- [ ] Add self-service profile, email and password changes, voluntary
  deactivation, and verified reactivation. Keep administrator suspension separate.
- [ ] Add an account-level attribute-policy example. Enforce role and attribute
  checks in detail, list, create, update, and delete paths where applicable.
- [ ] Add protected user, group, and grant-management APIs with delegated-manager
  target limits, superuser-only grant control, self-lockout prevention, and
  last-superuser safeguards. Keep authorization in the API.

### 6. Verify Phase 4

- [ ] Test complete registration, verification, sign-in, recovery, self-service,
  and administrator journeys against PostgreSQL.
- [ ] Test anonymous, permitted, and denied requests, including CSRF, account
  enumeration, session restart and revocation, MFA recovery and role changes,
  list filtering, and unauthorized grant attempts. Deny sessions for suspended
  accounts and accounts without roles.
- [ ] Confirm each public account action has one implementation and no alternate
  route bypasses its limits, session checks, or MFA gate.

## Review Checklist

- [ ] Confirm the decision log and dependency manifest match the implementation.
- [ ] Review cache capacity and concurrency, trusted proxy settings, mail
  delivery, factor storage, and security-event redaction.
- [ ] Verify changes to an account, role, or factor take effect in existing
  sessions and cannot elevate a password-only session.
- [ ] Review user-model migrations, test isolation, and behavior from a clean
  checkout with PostgreSQL.

## Exit Criteria

- [ ] A developer can register, verify, sign in, manage and deactivate an
  account, and use a verified reactivation path. Authorized administrators can
  suspend and restore accounts and manage grants through the API.
- [ ] Tests show unauthorized data and actions are denied by the API without
  relying on frontend controls or product-specific models.
- [ ] The approved account and security decisions describe the delivered
  behavior, with one public implementation for each account action and no
  redundant authentication dependency.

## Progress and Evidence

In Progress. Work began on 2026-12-08 with drafts of the security and
authentication decisions. Isolated tests showed that stock django-allauth
65.23.1 recovery codes and rolling limits do not meet the accepted storage and
consecutive-failure requirements. A real encryption adapter, a project-owned
hash-only recovery route, and PostgreSQL atomic attempt reservations passed
focused feasibility probes. The
[authentication implementation evaluation](../../adr/0008-account-authentication-implementation.md#initial-integration-evaluation)
records the evidence and limits. The identity adapter preserves submitted
email spelling and enters the mandatory verification stage without activating
the account. A curated browser account route module now has isolated signup,
code verification and resend, case-insensitive sign-in, sign-out, recovery,
CSRF, and account-state tests. It is not mounted in the production URL
configuration; factor models and shared abuse controls remain pending. The
role foundation now seeds four permission-free example roles, assigns the
default role to new accounts, and requires an enabled role for sign-in and
group permissions. Its migrations and session revocation hash passed a
disposable PostgreSQL schema check; that schema was removed. An
isolated PostgreSQL run also confirmed idle and overall expiry, role-change
revocation, suspension, and CSRF behavior; its schema was removed. Role
assignment changes now revoke existing sessions so a disable and reenable
sequence cannot restore access before the next request. New passwords use
Argon2id and the 15-character minimum; signup and reset reject known breached
choices through a padded partial-hash query. Tests confirm legacy PBKDF2
verification, long passphrases, and fail-closed behavior when the lookup is
unavailable. A live lookup rejected the public test word `password`. A
draft claim route now handles only explicitly claimable passwordless
accounts: a one-hour link proves email control, sets the first password,
activates the account, and does not sign it in. Ordinary password recovery
rejects passwordless accounts, including direct reset-token completion.
Focused tests cover generic request responses, expiry, replay, claim-flag
changes, rate limits, CSRF, and the recovery boundary. The route remains
unmounted until the remaining public-route controls are ready. The
selected django-allauth headless and MFA extras now resolve in the backend
lockfile. A dry run matched the updated lockfile to the root `.venv`, and an
OSV audit found no known vulnerabilities in the locked dependency set. Account
routes remain closed while their adapters and controls are built.

A PostgreSQL password failure counter now reserves attempts before password
checks and disables that authenticator after 100 consecutive failures.
The unpublished login route returns the same denial as an unknown account, and a
completed sign-in clears earlier failures. A disposable PostgreSQL schema
confirmed that 120 concurrent reservations allow exactly 100; the schema was
removed. Factor-specific limits and an independently verified unlock path remain
pending before the account routes are published. A Valkey-backed shared cache
now reads its connection from the private runtime file, with a Linux CI service
and cross-process checks. Local validation covers settings and secret handling;
its cross-process and atomic-add tests passed against a live operator-managed
service. The Linux CI integration has not yet run. The
[cache runbook](../../runbooks/configure-authentication-cache.md) records its
no-eviction and capacity requirements. A draft address selector trusts forwarded
client addresses only from configured proxy peers. Focused tests cover direct
header spoofing, proxy chains, and missing or invalid forwarding data; the
[proxy runbook](../../runbooks/configure-trusted-proxies.md) records its
deployment requirements.

A draft MFA storage group now uses a versioned AES-GCM adapter for TOTP seeds
and a hash-only table for single-use recovery codes. Tests exercised the real
django-allauth TOTP storage hook, key rotation, tamper rejection, code
replacement, and one-time redemption. Twelve concurrent PostgreSQL redemption
attempts accepted one code exactly once; Django removed the disposable test
database afterward. The [MFA key runbook](../../runbooks/configure-mfa-keys.md)
records private delivery and rotation before an old key can be retired. Live
key delivery, factor routes, factor failure limits, and account notifications
remain pending.

A draft MFA session gate now checks live superuser and enabled-role requirements.
Superusers require MFA by default; `IDENTITY_SUPERUSER_MFA_REQUIRED` lets a
project change that setting. A required account without an enrolled factor can
reach only enrollment, session, CSRF, and liveness routes. An account with an
enrolled factor cannot reach protected views until its session contains a
current, account-bound MFA step. A legacy package recovery-code record does
not satisfy the gate; only a future project-owned recovery route may record
that step. Eight focused tests and the full 75-test backend suite passed
against a disposable PostgreSQL test database. The factor routes and recovery
completion are still unpublished, so the gate is not a completed public MFA
journey.

The decision owner accepted the security policy and implementation boundary
on 2026-12-08. Next, implement and verify the full account journeys, key
delivery, factor routes and checks, and bypass prevention.
The current Phase 4 target remains at risk until that work is delivered.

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
