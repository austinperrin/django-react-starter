# ADR-0008: Account Authentication Implementation

[Docs](../README.md) > [ADR](README.md) > ADR-0008

* **Status**: Superseded in part by [ADR-0009](0009-email-first-registration.md)
* **Date**: 2026-12-08
* **Authors**: Repository maintainers
* **Deciders**: @austinperrin
* **Approval Date**: 2026-12-08

## 1. Context and Problem Statement

The accepted [identity decision](0006-identity-and-authorization.md) supplies
the custom user, account states, role assignments, and browser-session boundary.
The accepted [security baseline](0007-high-assurance-account-security.md)
defines the factor, recovery, and abuse-control requirements. This record
chooses one owner for local account flows and the controls that protect their
public routes. External single sign-on and automatic account linking remain
outside this baseline.

## 2. Decision Drivers

- Preserve the custom user's email identity, account states, verified address,
  default role, session revocation, and authorization checks.
- Use same-origin Django sessions and CSRF protection for browser requests.
- Provide registration, verification, sign-in, recovery, and reauthentication
  without separate project-owned token flows for each action.
- Limit repeated attempts by account and client address across backend workers.
  Meet the consecutive-failure bound in the security baseline across time
  windows and process restarts.
- Cover signup, verification mail, recovery, and MFA challenges as well as
  password sign-in. Keep public responses from revealing account existence.
- Keep account routes, libraries, and migrations focused on one owner.

## 3. Considered Options

### Account-Flow Ownership

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Project-owned Django and DRF flows** | Projects with unusual lifecycle rules | Direct control of every route and token | Owns verification, recovery, reauthentication, and security regression work |
| **B. django-allauth headless with identity-domain adapters** | Browser projects with local accounts | One maintained account lifecycle and browser API using Django sessions | Needs adapters and tests for custom state, email records, role eligibility, and MFA |
| **C. dj-rest-auth with django-allauth registration** | DRF projects wanting its serializers | Configurable DRF endpoints | Registration still needs django-allauth, creating overlapping ownership |

The comparison follows the [django-allauth browser API](https://docs.allauth.org/en/latest/headless/openapi-specification/)
and [account adapter](https://docs.allauth.org/en/latest/account/adapter.html).

### Abuse-Control Ownership

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. django-axes plus separate account-flow limits** | Projects with a Django-owned sign-in view | Established sign-in integration | Adds a dependency and attempt table while other public routes still need limits |
| **B. django-allauth limits with a proven account failure bound** | One django-allauth account flow | Built-in limits cover login, signup, verification, and recovery actions | Needs shared cache, client-address trust, concurrency tests, and a persistent consecutive-failure bound |
| **C. Project-owned or gateway limits** | Custom flows or an identity-aware edge | Full policy control or central enforcement | Adds security and operational work; address-only limits do not replace account limits |

Django-allauth documents its [action limits](https://docs.allauth.org/en/latest/account/rate_limits.html)
and [shared-cache requirements](https://docs.allauth.org/en/dev/common/rate_limits.html).

## 4. Decision Outcome

**Decision: B for account flows and B for abuse controls.** Use django-allauth headless for local registration, email
verification, password sign-in, password recovery, and reauthentication. Keep
the user model, roles, account states, authorization, management APIs, and
session limits in the identity domain. Adapt account events to the canonical
user and verified-email state; package email records do not grant access.
Expose only the headless browser client and one password sign-in path. Disable
social-account, passwordless passkey sign-in, browser-trust, and automatic
email-based account-linking paths in this baseline.

Use django-allauth's action limits with a self-hostable cache shared across
workers. Use Valkey through Django's built-in Redis cache backend as the
self-hostable reference. Supply its connection through the private runtime
settings file. Keep rate-limit entries until their timeout by using a
`noeviction` policy and sufficient capacity; other Redis-compatible services
can replace Valkey without changing the identity domain. Trust a forwarded
client address only when the direct peer is an explicitly configured proxy;
select the nearest untrusted address from the right of its forwarded chain.
A direct client cannot select a rate-limit address with a request header.
Add a PostgreSQL-backed account-authenticator failure ceiling through the
account adapter and MFA request checks; the rolling limits do not preserve a
consecutive count across windows. Disable the affected
authenticator at the ceiling and require the recovery or rebinding procedure in
ADR-0007. Option B does not include django-axes. A gateway may add address
limits without replacing account-key protection.

Use django-allauth MFA for TOTP and WebAuthn, with an MFA adapter that encrypts
TOTP seeds using a distinct key delivered through the approved secret boundary.
Require WebAuthn user verification for a passkey to satisfy MFA. Passkeys
serve as a second factor in this baseline.
Exclude `recovery_codes` from `MFA_SUPPORTED_TYPES` so the package does not
publish or automatically generate its seed-based codes. The identity domain
owns a hash-only recovery-code table and the matching management, authentication,
and reauthentication routes. Mount only the curated identity URL configuration
under `/api/`; it uses the selected headless views without including the package's
full URL configuration. Use subclasses of its headless views to finish the same
pending login and record the MFA step. Do not expose a second login path. This
narrow integration
currently calls the package's internal `record_authentication` function.
The session gate also reads its internal `get_authentication_records` function.
Pin django-allauth and rerun route, session, recovery, and bypass regression
tests when it changes. If that contract stops working, revise this choice
before release.

Accounts provisioned without a password remain outside ordinary password recovery.
Only an account explicitly marked claimable can receive a separate, time-limited
claim link at its email address. The identity domain owns that narrow claim path:
it verifies the address, sets the first password, clears the claim flag, and leaves
the user signed out. A passwordless account without the claim flag has no local
credential-attachment route. The claim request uses generic responses and
action limits alongside the other public account routes.

Project-owned self-service and management endpoints may use the selected flow
for credential checks; the API enforces role and attribute authorization.
Projects that later add an identity provider must review which local routes
remain exposed and how the provider's controls interact with them.

## 5. Consequences and Trade-offs

- **Benefits:** One account library owns common credential and email flows;
  one reviewed limit strategy covers those flows without a second sign-in
  dependency.
- **Costs and risks:** The integration needs adapters, email synchronization,
  a reliable shared cache, correct proxy trust, and tests for every completion
  path. The project owns a recovery-code table and headless route overrides;
  the internal `record_authentication` call creates upgrade risk. Key delivery
  and rotation, factor-counter integration, and factor-route bypass checks
  remain implementation work.
- **Reconsideration triggers:** An account path bypasses state or role checks,
  storage or limit requirements cannot be met, or a future client needs a
  different authentication boundary.

## 6. Implementation and Verification

Before implementing the accepted choices, complete the package and lockfile
review under the [dependency standard](../standards/dependencies.md). The
feasibility probes below support the direction but do not replace product tests.
Implement default-role signup, verification and resend, case-insensitive
duplicate handling, generic recovery, sign-in, sign-out, and recent
reauthentication against PostgreSQL.
Test accounts that are pending, suspended, passwordless, verified, or without
roles. Confirm CSRF, session limits, revocation, and MFA gating on every account
completion path. Confirm password reset does not remove or satisfy an enrolled
factor and email ownership alone cannot attach a local credential.

Test action limits from one account across addresses and one address across
accounts, unknown accounts, concurrent requests, multiple workers, and a trusted
gateway. Verify the account failure bound across time windows and restarts, and
that no alternate route bypasses it. Document cache capacity, retention, and
deployment assumptions in the
[authentication cache runbook](../runbooks/configure-authentication-cache.md).
Follow the
[trusted proxy procedure](../runbooks/configure-trusted-proxies.md) when a gateway
fronts the backend. Keep mail templates replaceable without changing the
frontend API. Initial approval and delivery are recorded in the
[Phase 4 roadmap](../roadmap/milestone-1-django-react-starter/phase-4-identity-authorization.md).

### Initial Integration Evaluation

On 2026-12-08, isolated checks against django-allauth 65.23.1 found that its
default MFA adapter stores TOTP secrets unchanged and its recovery codes are
derived from a stored seed. The default codes are eight decimal digits. Its
documented `MFA_FORMS` override does not replace the headless request inputs;
the headless recovery endpoint calls the package's seed-based flow directly.
The package's default rolling account limit denied a sixth attempt within one
five-minute window but permitted 110 attempts across successive windows.

A real AES-GCM test adapter encrypted a TOTP seed in an in-memory database,
validated the correct code after decryption, and rejected its replay. The test
used a disposable key; production key delivery, versioning, and rotation remain
unimplemented. With `recovery_codes` omitted from `MFA_SUPPORTED_TYPES`, the
native headless management route was absent while the TOTP route remained.
Application routes before the package URLs consumed project-owned recovery
codes, finished a pending headless MFA login and a later reauthentication, and
recorded both MFA steps in the session. The login route returned an error on
replay. These isolated probes used an in-memory database and the internal
`record_authentication` function. At the time of the probes, full
account-completion routes remained implementation work.

Separate probes against the development PostgreSQL 18 server over verified TLS
used uniquely named schemas that were removed after testing. An atomic update
allowed exactly 100 of 120 concurrent account-attempt reservations and denied
the other 20; a new connection observed the disabled state. A 128-bit random
recovery code stored only as a SHA-256 digest was accepted once across 20
concurrent redemption attempts. The account adapter invoked both
`pre_authenticate` and `authentication_failed` for an invalid password and
`pre_authenticate` for a valid password. The probes establish feasible storage
and synchronization primitives, not finished adapter behavior or a complete
account-authenticator failure policy.

The candidate django-allauth release installed with the selected Python
3.14 and Django 6.1 runtime. Package metadata lists MIT for django-allauth,
permissive licenses for FIDO2 and QR-code support, and Apache-2.0 or BSD-3-Clause
for `cryptography`. The MFA extras initially installed locally with
`cryptography` 48.0.1. An exact-version advisory audit reported findings for
that version, so it is not a candidate for the manifest. Version 51.0.1 had no
findings in the audit of the four candidate direct packages. It has no macOS x86-64 wheel, but built
successfully on an Intel Mac against the OpenSSL headers already installed
with local PostgreSQL. The headless and AES-GCM probes also passed with 51.0.1.
The upstream [cryptography changelog](https://cryptography.io/en/stable/changelog/)
records the removal of macOS x86-64 wheels. Document the source-build
prerequisites and review the complete locked dependency tree when adding the
packages. No tracked dependency or application files were changed by the
probes.

Before enabling account routes, test the selected counter and factor paths
against the custom user model, PostgreSQL, a shared cache, CSRF protection,
concurrent workers, and the configured proxy. Prove that package routes cannot
bypass the project recovery-code store or the failure ceiling, including if a
legacy package recovery-code row exists. Confirm password reset cannot clear an
enrolled factor. Review the internal `record_authentication` call on each
django-allauth update. The decision owner approved this direction with those
implementation checks tracked in the roadmap.

## Related Documents

- [Identity and authorization](0006-identity-and-authorization.md) - Custom user and access boundaries.
- [Account security and MFA baseline](0007-high-assurance-account-security.md) - Security requirements.
- [Dependency management](../standards/dependencies.md) - Package review.
- [Configure the authentication cache](../runbooks/configure-authentication-cache.md) - Shared limit-state deployment.
- [Configure trusted proxy addresses](../runbooks/configure-trusted-proxies.md) - Client-address trust.
- [Configure MFA keys](../runbooks/configure-mfa-keys.md) - TOTP key delivery and rotation.
- [Architecture Decision Record (ADR) standards](../standards/architecture-decisions.md) - Decision lifecycle.
