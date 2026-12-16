# ADR-0010: Session-Scoped Sensitive Action Verification

[Docs](../README.md) > [ADR](README.md) > ADR-0010

* **Status**: Accepted
* **Date**: 2026-12-12
* **Authors**: Repository maintainers
* **Deciders**: @austinperrin
* **Approval Date**: 2026-12-12

## 1. Context and Problem Statement

Administrators need to make multiple access-grant changes without repeatedly
confirming their identity immediately after a fully authenticated sign-in.
Personal security changes warrant a separate confirmation for each action.
These requirements replace the recent-authentication policy in ADR-0006 and
ADR-0007; their other identity, MFA, and session decisions remain in effect.

## 2. Decision Drivers

- Limit elevated access to the authenticated browser session and a fixed window.
- Avoid repeated confirmation during routine authorized work.
- Require a fresh, single-use confirmation for each personal security action.
- Preserve current permission checks, MFA requirements, and session expiry.

## 3. Considered Options

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| Session only | Lower-risk changes | Minimal interruption | A stolen session can change grants until it expires |
| Confirm every grant change | Highly sensitive grants | Limits use of an unattended session | Interrupts batches of administrative work |
| Time-limited session authorization | Administrative grant changes | Supports a bounded batch after sign-in | A compromised session can use the remaining window |

## 4. Decision Outcome

Select time-limited session authorization for grant changes. A completed sign-in,
including required MFA, starts a fixed one-hour authorization window in that
session. After it expires, an administrator confirms their identity to start a
new one-hour window. Other sessions do not gain authorization. The server still
checks current permissions and account state on every request. The window is
configurable and never extends the underlying session's idle or overall limits.

Require a fresh confirmation for each personal password, email, MFA, recovery
code, and voluntary deactivation action. A confirmation is single-use across
concurrent requests. Routine account management uses the signed-in session and
current permissions. The other options were declined for grant changes because
they either leave too broad a window or interrupt common administrative work.

## 5. Consequences and Trade-offs

- **Benefits**: Administrators can perform a bounded series of changes while
  personal security actions require independent confirmation.
- **Costs and risks**: A stolen active session can exercise grant authority for
  the remainder of its window. Single-use proofs require durable storage and
  cleanup. Stronger authentication methods can reduce phishing risk.
- **Reconsideration triggers**: A deployment needs a shorter window, different
  role-specific policy, stronger transaction binding, or a different risk model.

## 6. Implementation and Verification

Maintain server-side session and permission enforcement. Verify login and
confirmation windows, separation between sessions, factor and account changes,
expiry, and concurrent use of a personal confirmation. Review the frontend
confirmation flows alongside the API behavior before release.

## Related Documents

- [Identity and authorization](0006-identity-and-authorization.md) - Account and grant boundaries.
- [Account security and MFA baseline](0007-high-assurance-account-security.md) - MFA and session requirements.
- [Architecture Decision Record (ADR) standards](../standards/architecture-decisions.md) - Decision lifecycle.
