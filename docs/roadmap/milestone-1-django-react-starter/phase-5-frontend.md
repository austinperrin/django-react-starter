# Phase 5: Build the Frontend Baseline

[Docs](../../README.md) > [Roadmap](../README.md) > [Milestone 1](README.md) > Phase 5

## Goal and Prerequisites

**Goal:** A React/Vite TypeScript frontend builds, supports registration and
self-service account management, and lets authorized administrators manage
accounts and access grants through the local API.

**Prerequisites:** [Phase 3](phase-3-backend.md) provides the API boundary and
[Phase 4](phase-4-identity-authorization.md) provides session and permission behavior.

## Development Checklist

- [ ] Add the React/Vite application, package manifest, committed lockfile,
  and a minimal replaceable starter view.
- [ ] Configure local API access according to the approved architecture.
- [ ] Add sign-in, sign-out, current-user, and denied-access states. Use frontend
  permission hints for navigation while the API remains the authority.
- [ ] Add registration, email-verification, password-recovery, account settings,
  voluntary deactivation, and verified reactivation flows. Explain when an
  administrator must restore a suspended account without disclosing account
  existence through public responses.
- [ ] Add management views for users, groups, and permission assignments. Show
  administrator suspension and restoration. Show actions according to
  API-provided capabilities and handle denied or stale permissions without
  exposing protected data.
- [ ] Add focused frontend tests, type checks, linting, and build verification.
- [ ] Document frontend structure and development commands.

## Review Checklist

- [ ] Verify clean install, development start, tests, type checks, and build.
- [ ] Verify the frontend reaches the backend and handles session and CSRF
  behavior without production-only settings.
- [ ] Verify management views show the allowed actions and surface API denials
  when access changes during a session.
- [ ] Verify self-service forms cannot edit protected role or account-state
  fields, and that email and recovery links complete their intended flows.
- [ ] Check dependency and generated-file treatment against repository standards.

## Exit Criteria

- [ ] The local application supports registration, verified sign-in, self-service
  account changes, and authorized administrator management through the API.
- [ ] Frontend checks pass from a clean checkout.

## Progress and Evidence

Started 2026-12-11 on the frontend baseline branch. The React/Vite application,
local API proxy, session and MFA challenge screens, email-first registration,
email verification, password recovery, account settings, identity confirmation,
deactivation, and reactivation are implemented on the branch. Email-first
registration replaces the prior password-first signup flow as recorded in
[ADR-0009](../../adr/0009-email-first-registration.md). Administrator
role editing, permission management, broader factor management, and phase-level
verification remain. Administrators can list and create roles with an optional
security-method requirement; new roles start without permissions. The seed data
uses four domain-neutral example roles, with Viewer as the default. The current
work also supports assigning existing roles to
accounts with a server-side check against concurrent changes. The account
management screen also supports listing, invitations, username updates,
suspension, and restoration. Grant changes use session-scoped authorization
from [ADR-0010](../../adr/0010-session-scoped-sensitive-action-verification.md);
personal security actions request separate confirmation.
The current work adds first-time authenticator enrollment for accounts restricted
until they establish a required security method, plus recovery-code generation
for eligible signed-in accounts. The phase is not complete until its exit
criteria are reviewed and supported by evidence.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Backend baseline](phase-3-backend.md) - API dependency.
- [Identity and authorization](phase-4-identity-authorization.md) - Session and permission behavior.
- [Dependency management](../../standards/dependencies.md) - Package rules.
