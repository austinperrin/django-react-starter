# Recover an Account After Total MFA Loss

[Docs](../README.md) > [Runbooks](README.md) > Recover MFA Access

Use this controlled operator path only when an account has lost every enrolled
factor and saved recovery code. The [account security decision](../adr/0007-high-assurance-account-security.md)
requires identity verification independent of the account's email and password.
This procedure does not treat access to email, a password, or an old session as
proof that a factor should be reset.

## Prerequisites and Access

- Use a maintainer account with authorized access to the backend management
  command and its PostgreSQL database. Run it in a private interactive terminal.
- Open a restricted case record with an opaque case ID. Record the account UUID,
  the operator, the reason, and the verification method. Keep identity evidence
  in the approved restricted case system, not in repository files or command
  arguments.
- Independently establish the person's identity using a project-approved
  source or channel that was established before the lockout. A current account
  email inbox, password, or session alone is insufficient. Have another
  authorized maintainer review the evidence when the project can support two
  operators. If the project has no defensible independent proof, stop: access
  cannot be restored through this procedure.
- Confirm that the account still has an enrolled TOTP or WebAuthn factor in the
  database. An account with no enrolled factor follows its ordinary enrollment
  policy instead.

## Procedure

1. Record the independent verification outcome and reviewer, if applicable, in
   the restricted case. Confirm that the account UUID belongs to the requester.
2. Start a private terminal on a trusted backend host. Run
   `python manage.py recover_mfa --user-id ACCOUNT_UUID --case-id CASE_ID`.
   Use an opaque case ID with letters, digits, dots, dashes, or underscores.
   Do not run the command in CI, pipe its
   output, or include a recovery code in the case record.
3. Read the account UUID printed in the confirmation prompt. Enter that UUID
   only after comparing it with the verified case. The command then replaces
   earlier saved codes, clears the recovery-code failure lock, and revokes all
   account sessions. It displays two new single-use codes: one for login and
   one for fresh reauthentication.
4. Send both codes through the independently verified channel. Treat terminal
   history as sensitive and clear it after delivery. The requester signs in
   with the usual password step and the login code, then uses the second code
   for fresh reauthentication before enrolling a replacement factor. The factor
   change revokes sessions. They should sign in with the new factor and generate
   a new personal set of recovery codes.

## Verification and Evidence

Confirm that the requester enrolled a new factor and that old sessions and
earlier codes no longer work. Record the completion time and result in the
restricted case without recording code values. The command logs the account
UUID and opaque case ID, never the codes.

## Recovery and Escalation

If verification fails or the terminal is observed by an unauthorized person,
stop before issuing a code. If a displayed code may have been exposed, run the
procedure again after reviewing the incident; the new issuance invalidates the
previous codes. Escalate uncertainty about identity to the project's security
owner. Do not fall back to email or password recovery as MFA proof.

## Related Documents

- [Account security and MFA baseline](../adr/0007-high-assurance-account-security.md) - Recovery requirements.
- [Phase 4 identity and authorization](../roadmap/milestone-1-django-react-starter/phase-4-identity-authorization.md) - Delivery and verification status.
- [Security policy](../../SECURITY.md) - Security reporting and escalation.
