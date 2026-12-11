# Identity Security Events

[Docs](../README.md) > [Architecture](README.md) > Identity Security Events

The identity app writes selected account security actions to its `SecurityEvent`
table. Event rows contain an allowlisted action name, a timestamp, and, when
known, a subject account UUID, management actor UUID, or role ID. They have no
field for an email address, password, recovery code, token, request body, or
unrestricted metadata.

## Event Sources

| Source | Recorded action |
| :--- | :--- |
| Django and account signals | Password steps and failures, completed sessions, password reset and change, account creation and state changes |
| Curated MFA routes and factor signals | TOTP, WebAuthn, and project recovery-code proofs and known-factor failures; factor enrollment and removal |
| Recovery services and operator command | Saved-code replacement, failed code use, account claim, and operator recovery issuance |
| Role assignments and Django group permissions | Assignment creation, update, and removal; role permission changes from either relation direction |
| Protected management operations | Role creation, changes, and removal; account grants and role permission changes with an actor UUID |

An anonymous password reset request records only that a request happened. It
does not record whether the submitted address belongs to an account. Operator
recovery records the account UUID in the table; its opaque case ID stays in
the operator log and restricted case system.

Model save and delete signals record state and assignment changes. Bulk
`QuerySet.update()` and raw SQL bypass those signals. Protected management
operations explicitly record the actor's UUID in the same transaction as the
change and suppress duplicate signal events. Other signal-driven events have no
actor unless a reviewed domain operation supplies one. Account grant changes
revoke existing sessions so the new authority is checked on the next request.

This table provides an application event record. It does not itself provide
tamper-proof storage, retention policy, or a regulated audit claim. A deployment
must set access, retention, and export controls for its risk and legal needs.

## Related Documents

- [Account security and MFA baseline](../adr/0007-high-assurance-account-security.md) - Event requirements.
- [Phase 4 identity and authorization](../roadmap/milestone-1-django-react-starter/phase-4-identity-authorization.md) - Delivery and verification status.
- [Recover MFA access](../runbooks/recover-mfa-access.md) - Case and operator procedure.
