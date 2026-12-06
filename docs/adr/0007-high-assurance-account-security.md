# ADR-0007: High-Assurance Account Security

[Docs](../README.md) > [ADR](README.md) > ADR-0007

* **Status**: Proposed
* **Date**: 2026-12-06
* **Authors**: Repository maintainers
* **Deciders**: Pending assignment by the project

## 1. Context and Problem Statement

The accepted [identity decision](0006-identity-and-authorization.md) establishes
local accounts, same-origin Django sessions, and protected account management.
This record extends that foundation with choices about multi-factor
authentication (MFA), sessions, recovery, and audit controls. The included
implementation is planned with separate MFA requirements for regular users,
delegated administrators, and superusers. The project's maintainers must review
those defaults against their own risks and record their decision here.

## 2. Decision Drivers

- Keep ordinary account access usable while requiring stronger authentication
  for privileged access by default.
- Reduce the risk of stolen passwords, stolen sessions, account recovery abuse,
  and unauthorized grant changes without overstating protection for accounts
  that have not enabled MFA.
- Make server-side access checks authoritative and revoke access when account
  state or credentials change.
- Make failed attempts, account recovery, and access changes observable without
  exposing secrets or unnecessary personal information.
- Let the project set each account type's MFA requirement independently while
  allowing individual enrollment wherever MFA is optional.

## 3. Considered Options

### Multi-Factor Authentication (MFA) Policy

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. One requirement for all accounts** | Products with one assurance level | Smallest policy surface | Cannot make MFA optional for regular users while requiring it for privileged accounts |
| **B. Named policy modes** | Products that need a few fixed combinations | Easy to choose a predefined policy | Cannot express every combination of requirements without adding more modes |
| **C. Independent requirements by account type** | Products with different needs for regular users, delegated administrators, and superusers | Each type has its own requirement; optional types retain individual choice | Requires classification checks and tests for all setting combinations and role changes |

Option C is the planned implementation. Each system setting is a boolean:

| Account type | System setting | Default | When false |
| :--- | :--- | :--- | :--- |
| Regular user | `MFA_REQUIRED_FOR_REGULAR_USERS` | `False` | The user may choose to enroll. |
| Delegated administrator | `MFA_REQUIRED_FOR_ADMINISTRATORS` | `True` | The administrator may choose to enroll. |
| Superuser | `MFA_REQUIRED_FOR_SUPERUSERS` | `True` | The superuser may choose to enroll. |

A superuser has Django's `is_superuser` flag; an administrator is a
non-superuser with delegated account or grant management authority. Neither
group is identified by `is_staff` alone. Classify an account by its current,
highest authority: superuser, then delegated administrator, then regular user.
The matching system setting determines whether enrollment is required. When it
is false, the account owner may opt in. While a factor is enrolled, it is
required at sign-in and for sensitive actions regardless of the setting. An
account may remove its last factor only after recent MFA verification and only
if its current account type does not require MFA. A password-only administrator
or superuser can meet only a password reauthentication requirement; they do not
gain multi-factor assurance.

When the matching system setting requires MFA, an account without an eligible
factor may receive only a restricted enrollment session after password sign-in.
This includes a first superuser, a newly promoted administrator or superuser,
and a regular user when the project requires MFA for regular users. Until a
factor is bound and verified, the session can access enrollment and sign-out,
but no other protected API. Reevaluate current authority and settings on every
protected request so a promotion or policy change cannot leave an old
password-only session authorized. Do not allow removal of the last required
factor without an approved replacement. The development email-verification
override must not bypass required MFA.

### Authenticators

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Passkeys with time-based one-time password (TOTP) and single-use recovery codes** | Browser users with different device capabilities | Offers a phishing-resistant option and an accessible fallback | Needs WebAuthn origin validation, secure factor binding, recovery, and more integration tests |
| **B. TOTP and single-use recovery codes** | Teams seeking a smaller initial implementation | Common authenticator-app flow with no external provider | TOTP can be phished and does not provide the phishing-resistant option recommended for higher assurance |
| **C. External identity provider only** | Projects with an existing managed identity service | Delegates authenticator lifecycle | Adds a provider dependency and does not cover local accounts without an integration |

The planned implementation uses Option A. Enrollment follows the policy above.
Once an account enrolls a passkey or TOTP authenticator, sign-in and sensitive
account actions must enforce the enrolled factor. A passkey counts as multi-factor
authentication only when the WebAuthn ceremony verifies the user. Prefer this
phishing-resistant method for privileged accounts; TOTP remains an allowed
fallback and can be phished. Store TOTP secrets encrypted using a key supplied
through the approved secret-management boundary, and store only hashes of
single-use recovery codes. A passkey challenge must be bound to the configured
relying-party ID and origin, expire quickly, and be usable only once. Review a
supported WebAuthn library before adding it. Email ownership verification is
not an authentication factor, and password reset must not by itself remove or
satisfy an enrolled second factor. If every factor and recovery code is lost,
the project must not offer an email-only bypass; maintainers must define an
independently verified recovery process.

## 4. Decision Outcome

**Pending project decision.** The planned implementation will keep the accepted
session and identity boundaries in ADR-0006, offer passkeys, TOTP, and single-use
recovery codes, and use the three independent settings above. MFA will be
optional for regular users and required for delegated administrators and
superusers by default. Project maintainers must review each requirement,
record their chosen values and rationale, and add a decision owner and approval
date. They may retain the defaults or change any of the three settings without
replacing the account model. An enrolled factor remains required at sign-in and
for sensitive changes while it is enrolled. Choosing optional MFA for a
privileged type permits password-only administrative actions with lower
assurance.

Enforce session idle and overall limits on the server, support revocation after
credential and account-state changes, and require recent reauthentication for
email, password, factor, and access-grant changes. The proposed defaults are
eight hours overall, 15 minutes idle, and a five-minute window after recent
authentication for sensitive changes. Use shared abuse controls for public
authentication and recovery endpoints, and record redacted security events for
authentication, recovery, and privilege changes.

For password-only accounts, propose a 15-character minimum, support at least
64 characters, reject common or compromised choices, and avoid arbitrary
composition rules or scheduled password changes. Prefer Argon2id for new
password hashes while retaining verification of earlier supported hashes.
These defaults remain subject to implementation and review. Do not present
password-only sessions as multi-factor.

Use the [NIST digital identity guidelines](https://pages.nist.gov/800-63-4/sp800-63b/aal/)
for authentication and session design guidance and the
[OWASP Application Security Verification Standard 5.0](https://asvs.owasp.org/)
for testable application-security requirements. A project must select its own
target requirements and verify the deployed system.

## 5. Consequences and Trade-offs

- **Expected benefits:** Stronger account controls and a visible distinction
  between password-only and multi-factor sessions.
- **Trade-offs for project review:** Optional MFA leaves the affected account
  type exposed to password compromise. TOTP is not phishing resistant.
  Authenticator recovery can become an account takeover path if email or support
  access alone can bypass enrolled factors.
- **Reconsideration triggers:** A product requires uniform MFA, regulated
  identity proofing, external federation, payment authorization, or a specific
  assurance target.

## 6. Implementation and Verification

Implement the Option C baseline and all three independent settings. Record
implementation and schedule evidence in the [roadmap](../roadmap/README.md).
Test failed and successful sign-in, factor enrollment and removal, recovery,
session expiry and revocation, privilege changes, CSRF rejection, and concurrent
requests.
Include negative tests for an attacker with only a password, only an email
account, or an old session. Exercise all combinations of the three settings,
first-superuser enrollment, promotion to administrator and superuser access,
and attempts to remove the last required factor. Verify the integrated browser
flow against the shared PostgreSQL-backed service, then review deployment
settings separately.
Before deployment, maintainers must review this proposal, record their selected
requirements and rationale, and update this record and the decision index to
Accepted. Changed requirements need corresponding policy and recovery tests.

## Related Documents

- [Architecture Decision Records (ADRs) index](README.md) - Decision status.
- [Identity and authorization](0006-identity-and-authorization.md) - Account model, sessions, and access boundaries.
- [Roadmap](../roadmap/README.md) - Implementation progress and evidence.
- [Architecture Decision Record (ADR) standards](../standards/architecture-decisions.md) - Decision lifecycle.
