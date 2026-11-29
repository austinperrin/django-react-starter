# Phase 2: Record Stack Decisions

[Docs](../../README.md) > [Roadmap](../README.md) > [Milestone 1](README.md) > Phase 2

## Goal and Prerequisites

**Goal:** Approve a PostgreSQL-backed Django REST Framework and React/Vite
TypeScript baseline, including the authentication and authorization foundation
needed to run and verify it.

**Prerequisites:** [Phase 1](phase-1-starter-identity.md) identifies this
repository. Follow the [ADR standard](../../standards/architecture-decisions.md)
and [dependency standard](../../standards/dependencies.md).

## Development Checklist

- [x] Record the stack, `services/` layout, PostgreSQL baseline, supported
  runtime versions, package managers, and browser-to-API boundary in an ADR.
- [x] Record the `AbstractBaseUser` model, unique login identifier, required
  fields, manager, privileged-account bootstrap, public registration, email
  verification, recovery, account-state transitions, session, RBAC, ABAC, and
  application-owned management approach in a separate ADR; define which
  permission behavior the starter demonstrates and tests.
- [x] Approve the provider-neutral secret-delivery contract for PostgreSQL
  credentials and a stable Django signing key in the
  [secrets decision](../../adr/0002-secret-management.md). Leave manager
  selection and deployment integration to the project using this baseline.
- [x] Identify choices that stay with adopters, including product models, domain
  roles and attributes, tenancy, external identity and provisioning integrations,
  production mail delivery, hosting, secret-manager provider, and release
  versioning.
- [x] Define dependency-resolution files and update coverage for both ecosystems.

## Review Checklist

- [ ] Check choices against current upstream documentation and support windows.
- [ ] Keep the ADR index aligned with approved and Proposed records.
- [ ] Review consequences for local setup, CI, authorization, and future adoption.

## Exit Criteria

- [ ] The baseline's required implementation choices are approved.
- [ ] Unresolved project choices are explicit and do not block baseline setup.

## Progress and Evidence

In Progress since 2026-11-28. The application baseline, provider-neutral
secret-delivery contract, and identity and authorization design are accepted.
Confirm the Phase 2 review and exit criteria before marking this phase complete.
The 2026-12-01 planned end remains at risk until that review is finished. Link
reviewed decisions and evidence here.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Architecture Decision Records (ADRs) index](../../adr/README.md) - Decision status.
- [Authentication and authorization phase](phase-4-identity-authorization.md) - Planned implementation and verification.
- [Dependency management](../../standards/dependencies.md) - Selection and update rules.
- [Secret management](../../adr/0002-secret-management.md) - Credential source and delivery decision.
