# ADR-0007: Account Security and MFA Baseline

[Docs](../README.md) > [ADR](README.md) > ADR-0007

* **Status**: Superseded by [ADR-0010](0010-session-scoped-sensitive-action-verification.md) for sensitive-action verification; other decisions remain applicable
* **Date**: 2026-12-08
* **Authors**: Repository maintainers
* **Deciders**: @austinperrin
* **Approval Date**: 2026-12-08

## 1. Context and Problem Statement

The accepted [identity decision](0006-identity-and-authorization.md) defines local
accounts, roles, and browser sessions. This record chooses the security behavior
the project must supply with those accounts. Decide the policy before
privileged account routes are exposed. Project maintainers can revise it later
through a reviewed decision and tests.

## 2. Decision Drivers

- Protect privileged accounts while allowing projects to set requirements for
  their own roles.
- Provide factor enrollment and recovery without making email control alone a
  way around an enrolled factor.
- Keep session and account-state checks effective after credential or grant
  changes.
- Give projects usable defaults that they can configure without replacing the
  account model or authentication system.

## 3. Considered Options

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Password-only accounts** | Low-risk internal applications | Smallest setup | Does not protect a privileged account after password compromise |
| **B. MFA required for every account** | Projects with one assurance level | Uniform policy | Adds enrollment and recovery friction for every user |
| **C. MFA required by authority and enrolled factor** | Projects with varied roles | Protects superusers by default and lets projects set role requirements | Must reevaluate grants and authentication state on protected requests |

**Selected choice: C.** Require MFA for superusers by default. Give each role a
`requires_mfa` flag; the four permission-free example roles default to optional.
An account may enroll when its roles make MFA optional. Once enrolled, the factor
is required at sign-in and for sensitive actions. A project can change the
superuser setting and role flags after reviewing its risks. Renaming or replacing
roles does not require changing the account model.

Offer passkeys, time-based one-time passwords (TOTP), and single-use recovery
codes. A passkey counts as MFA only when user verification succeeds. Encrypt
stored TOTP secrets using the [approved secret boundary](0002-secret-management.md)
and store only hashes of recovery codes. Generate saved recovery codes with at
least 128 bits of randomness, limit failed attempts, invalidate each code after
use, and issue a replacement with an account notification. Bind WebAuthn
challenges to the configured origin and relying-party ID. If every factor and
recovery code is lost, email or password recovery alone must not remove the MFA
requirement; the project's maintainers must define an independently verified
recovery path.

The [account authentication implementation](0008-account-authentication-implementation.md)
selects the account-flow tools. The selected integration must prove factor
storage, recovery, reauthentication, and factor removal meet these requirements
before factor routes are enabled.

## 4. Decision Outcome

**Decision: Option C.** The baseline uses the three factor types above.
Feasibility evidence is recorded in ADR-0008; acceptance of this policy does
not claim that its implementation is complete. A required
account without an eligible factor gets only a restricted enrollment session
after password sign-in. Role assignment, role removal, superuser promotion,
and factor removal must immediately reevaluate protected access. An optional account with
no enrolled factor remains password-only; it does not gain MFA assurance from
email verification or password reentry. The project does not claim a NIST
authentication assurance level for every account or for the deployed system.

Enforce a server-side 15-minute idle session limit and eight-hour overall limit.
Revoke sessions after account suspension and relevant credential changes. Require
recent reauthentication within five minutes for email, password, factor, and
grant changes. Record redacted events for authentication, recovery, account
state, and grant changes without storing credentials, tokens, or recovery codes.
The [authentication implementation](0008-account-authentication-implementation.md)
owns public request limits. Limit consecutive failed attempts against one
authenticator on an account to no more than 100, even across time windows.
Disable an authenticator at that ceiling until independently verified recovery
or rebinding; a rolling-window delay alone is insufficient. Reset its count
only after successful authentication at an appropriate assurance level.
Password validation uses a 15-character minimum, supports long passphrases,
rejects common and compromised choices, and uses Argon2id for new hashes while
verifying earlier supported hashes. Use the Pwned Passwords
partial-hash API for compromised-choice screening without sending the full
password. If the range lookup is unavailable, refuse new password enrollment
and reset with a retry response; existing password sign-in remains available.
A project may replace that check with a maintained local corpus if its
availability requirements differ.

The accepted baseline uses these defaults. Project maintainers may tighten or
change the MFA policy, factor selection, recovery procedure, and assurance target
through review; those changes do not require replacing the custom user or role
assignment model.

## 5. Consequences and Trade-offs

- **Benefits:** One account system can distinguish password-only from MFA
  sessions and protect privileged changes.
- **Costs and risks:** Optional MFA leaves some accounts exposed to password
  compromise. Factor storage, restricted enrollment, and recovery need
  integration tests. TOTP can be phished. The Argon2id default and other
  cryptographic choices need separate review if a deployment requires
  NIST-approved implementations or a formal assurance claim.
- **Reconsideration triggers:** A project needs a regulated assurance target,
  external identity provider, uniform MFA requirement, or different recovery
  process.

## 6. Implementation and Verification

Use [NIST digital identity guidance](https://pages.nist.gov/800-63-4/sp800-63b.html) as
a design reference for passwords, saved recovery codes, rate limiting, sessions,
and authenticator binding. Its authentication assurance levels apply to verified
flows and deployment conditions, not to this decision alone.

This policy was approved separately from the selected package. Prove the
full integration during Phase 4. Supply a distinct factor-encryption key through the approved secret
boundary; do not reuse the Django session-signing key. Test key rotation and
decryption failure before deployment. Test first-superuser enrollment,
promotion to a required role, loss of a required role, concurrent sessions,
factor removal, password reset with an enrolled factor, and attempts using only
email or an old session. Verify session limits across process restarts against
PostgreSQL. Test redaction of security events and denial of privileged routes
before full MFA.
Track delivery in the [Phase 4 roadmap](../roadmap/milestone-1-django-react-starter/phase-4-identity-authorization.md).

## Related Documents

- [Identity and authorization](0006-identity-and-authorization.md) - User, role, and session boundaries.
- [Account authentication implementation](0008-account-authentication-implementation.md) - Account-flow and abuse-control choices.
- [Recover MFA access](../runbooks/recover-mfa-access.md) - Operator procedure after total factor loss.
- [Identity security events](../architecture/identity-security-events.md) - Redacted event fields and limits.
- [Architecture Decision Record (ADR) standards](../standards/architecture-decisions.md) - Decision lifecycle.
