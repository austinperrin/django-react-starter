# ADR-0008: Account Authentication Implementation

[Docs](../README.md) > [ADR](README.md) > ADR-0008

* **Status**: Proposed
* **Date**: 2026-12-08
* **Authors**: Repository maintainers
* **Deciders**: @austinperrin

## 1. Context and Problem Statement

The accepted [identity decision](0006-identity-and-authorization.md) supplies
the custom user, account states, role assignments, and browser-session boundary.
The proposed [security baseline](0007-high-assurance-account-security.md)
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

**Pending review. Proposed choices: B for account flows and B for abuse
controls.** Use django-allauth headless for local registration, email
verification, password sign-in, password recovery, and reauthentication. Keep
the user model, roles, account states, authorization, management APIs, and
session limits in the identity domain. Adapt account events to the canonical
user and verified-email state; package email records do not grant access.
Expose one password sign-in path. Disable social-account and automatic
email-based account-linking paths.

Use django-allauth's action limits with a self-hostable cache shared across
workers. Trust a forwarded client address only from a configured gateway that
overwrites the header. The default rolling limits alone do not prove the
consecutive-failure requirement in ADR-0007. Before accepting this choice,
prove the bound across time windows or define the account-level control that
provides it. Option B does not include django-axes. A gateway may add address
limits without replacing account-key protection.

Use django-allauth's MFA flow only after proving that factor storage and
recovery satisfy ADR-0007, including encrypted TOTP secrets and hash-only
single-use recovery codes. Review a bounded identity-domain extension for the
storage gap. If the account flow, limit, or MFA integration cannot meet the
requirements, revise this decision before exposing the affected routes. Do not
weaken the security baseline or create a competing public account flow.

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
  path. The proposed MFA storage and consecutive-failure controls need proof.
- **Reconsideration triggers:** An account path bypasses state or role checks,
  storage or limit requirements cannot be met, or a future client needs a
  different authentication boundary.

## 6. Implementation and Verification

Before accepting the proposed choices, review package compatibility under the
[dependency standard](../standards/dependencies.md), prove the MFA storage
extension, and verify the consecutive-failure bound. Then implement default-role
signup, verification and resend, case-insensitive duplicate handling, generic
recovery, sign-in, sign-out, and recent reauthentication against PostgreSQL.
Test accounts that are pending, suspended, passwordless, verified, or without
roles. Confirm CSRF, session limits, revocation, and MFA gating on every account
completion path. Confirm password reset does not remove or satisfy an enrolled
factor and email ownership alone cannot attach a local credential.

Test action limits from one account across addresses and one address across
accounts, unknown accounts, concurrent requests, multiple workers, and a trusted
gateway. Verify the account failure bound across time windows and restarts, and
that no alternate route bypasses it. Document cache capacity, retention, and
deployment assumptions. Keep mail templates replaceable without changing the
frontend API. Record approval and delivery evidence in the
[Phase 4 roadmap](../roadmap/milestone-1-django-react-starter/phase-4-identity-authorization.md).

### Initial Integration Evaluation

On 2026-12-08, isolated checks against the installed django-allauth 65.23.1
showed that its default MFA adapter returns secrets unchanged. A test adapter
using a reversible placeholder transformation confirmed the documented hook
can transform the stored TOTP secret and recovery-code seed. The placeholder
was not encryption. Recovery codes still came from the stored seed, with no
stored code hashes. The default codes were eight decimal digits. Configuration
can change their length, but cannot make this seed-based storage hash-only.
The tested package also has no documented adapter hook for changing its recovery
code storage model. Its authenticator wrapper selects the built-in recovery-code
class directly, so the MFA adapter alone cannot supply hash-only codes.

A separate test of django-allauth's default five-attempt, five-minute account
limit denied a sixth attempt within one window, then permitted 110 attempts
across successive windows without a successful sign-in. The rolling history
therefore cannot establish the consecutive-failure bound on its own.
The account adapter has `pre_authenticate` and `authentication_failed` hooks
that may support a durable account counter, but no counter has been implemented
or tested against concurrent PostgreSQL requests.

These findings leave the MFA recovery storage and durable account failure bound
unproved. Keep this ADR Proposed while evaluating a bounded implementation
that meets both requirements or a different account authentication choice.
The checks used an in-memory database and the package's rate-limit function;
they did not verify the full API, PostgreSQL cache concurrency, or deployed
proxy behavior.

## Related Documents

- [Identity and authorization](0006-identity-and-authorization.md) - Custom user and access boundaries.
- [Account security and MFA baseline](0007-high-assurance-account-security.md) - Security requirements.
- [Dependency management](../standards/dependencies.md) - Package review.
- [Architecture Decision Record (ADR) standards](../standards/architecture-decisions.md) - Decision lifecycle.
