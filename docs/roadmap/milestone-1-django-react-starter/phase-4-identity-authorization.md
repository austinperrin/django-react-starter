# Phase 4: Add Identity and Authorization

[Docs](../../README.md) > [Roadmap](../README.md) > [Milestone 1](README.md) > Phase 4

## Goal and Prerequisites

**Goal:** Users can register, verify their email, sign in, recover access, manage
their own account, and request reactivation. Authorized administrators can manage
accounts and access grants through APIs that enforce role permissions and a small
attribute policy.

**Prerequisites:** [Phase 3](phase-3-backend.md) provides the PostgreSQL-backed
API and the initial user model. [Phase 2](phase-2-stack-decisions.md) approves
the identity and authorization decision before this phase implements it. The
[account security proposal](../../adr/0007-high-assurance-account-security.md)
describes the included MFA baseline and the policy choices left for the project.

## Development Checklist

- [ ] Implement session-based sign-in, sign-out, and current-user API behavior
  using the model established in Phase 3.
- [ ] Add server-enforced idle and overall session limits, session revocation,
  and recent reauthentication for sensitive account and grant changes.
- [ ] Add abuse controls for sign-in and account recovery, with generic public
  responses and tests for repeated attempts and account enumeration.
- [ ] Offer passkeys, TOTP, and single-use recovery codes. Require MFA for
  administrators and superusers by default while leaving it optional for regular
  users. Provide a separate system requirement setting for each account type.
  When a type's requirement is off, let its members choose whether to enroll.
  Enforce an enrolled factor at sign-in and sensitive actions, and keep
  password-only sessions distinguishable.
- [ ] Record security events for authentication, recovery, account state, and
  grant changes without recording credentials, tokens, or recovery codes.
- [ ] Add public registration, email verification, and password recovery with
  time-limited single-use credentials, generic public responses, and abuse
  controls. Keep delivery configurable and verify the local mail path.
- [ ] Add self-service profile and password changes, voluntary deactivation, and
  verified reactivation. Keep administrator suspension separate so users cannot
  reverse it themselves.
- [ ] Use the user model's `PermissionsMixin` and Django groups and permissions
  for role-based access without defining product-specific roles in the starter.
- [ ] Add a small server-side attribute policy with an account-level example;
  keep future domain rules in the adopting project's own modules.
- [ ] Provide protected API endpoints for managing users, groups, and permission
  assignments, including administrator suspension and restoration. Keep ABAC
  rules in code and apply the access boundaries in the
  [identity decision](../../adr/0006-identity-and-authorization.md). Prevent
  privilege escalation through grant changes.
- [ ] Enforce access in detail, list, create, update, and delete paths where
  applicable. Keep frontend visibility checks separate from API enforcement.
- [ ] Add tests for anonymous, permitted, and denied requests, including CSRF,
  registration, verification, recovery, state transitions, permission changes,
  delegated-manager target limits, reauthentication for grant changes,
  self-lockout, and last-superuser safeguards.

## Review Checklist

- [ ] Verify sessions survive process restarts with the approved local key supply.
- [ ] Verify session limits and revocation are enforced by the backend, including
  when the browser is idle or an account is suspended.
- [ ] Verify password reset cannot silently remove an enrolled factor, and
  account recovery does not grant access from email control alone.
- [ ] Verify all combinations of the three MFA requirement settings, restricted
  first-superuser enrollment, administrator and superuser promotion, and denial
  when a required factor is removed or absent.
- [ ] Confirm object checks, list filtering, and creation checks are each applied
  where needed; none follows automatically from the others.
- [ ] Confirm management endpoints enforce the same RBAC and ABAC decisions as
  other account endpoints and reject unauthorized grants.
- [ ] Confirm suspended users cannot sign in or self-reactivate, and that
  public responses do not reveal whether an account exists.
- [ ] Review access defaults, user-model migrations, and test isolation.

## Exit Criteria

- [ ] A developer can register, verify, sign in, manage and deactivate their
  account, and use a verified reactivation path. Administrators can suspend and
  restore accounts through the API against PostgreSQL.
- [ ] Tests prove that unauthorized data and actions are denied without relying
  on frontend controls or product-specific models.

## Progress and Evidence

Planned. Link approved decisions, reviewed pull requests, and checks here.
Reassess the Phase 4 estimate and milestone target for the expanded account
security work.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Stack decisions](phase-2-stack-decisions.md) - Identity and API prerequisites.
- [Backend baseline](phase-3-backend.md) - Database and API foundation.
- [Architecture Decision Records (ADRs) index](../../adr/README.md) - Decision status.
- [Identity and authorization](../../adr/0006-identity-and-authorization.md) - Approved account and access boundaries.
- [High-assurance account security](../../adr/0007-high-assurance-account-security.md) - Proposed MFA, session, recovery, and audit controls.
