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
- [x] Approve the managed-secret requirements for PostgreSQL credentials and
  a stable Django signing key in the
  [secrets decision](../../adr/0002-secret-management.md). Use OpenBao as the
  working reference and allow adopters to replace it after review.
- [x] Identify choices that stay with adopters, including product models, domain
  roles and attributes, tenancy, external identity and provisioning integrations,
  production mail delivery, hosting, any replacement secrets manager, and release
  versioning.
- [x] Define dependency-resolution files and update coverage for both ecosystems.

## Review Checklist

- [x] Check choices against current upstream documentation and support windows.
- [x] Keep the ADR index aligned with approved and Proposed records.
- [x] Review consequences for local setup, CI, authorization, and future adoption.

## Exit Criteria

- [x] The baseline's required implementation choices are approved.
- [x] Unresolved project choices are explicit. Baseline CI uses isolated test
  values; local setup uses the OpenBao reference. An adopter may choose another
  manager after documenting and testing the replacement.

## Progress and Evidence

Completed. Work began on 2026-11-28. The [application baseline](../../adr/0005-django-react-application-baseline.md),
[secret-delivery contract](../../adr/0002-secret-management.md), and
[identity and authorization design](../../adr/0006-identity-and-authorization.md)
are accepted. Their upstream references and support windows were reviewed on
2026-11-29. The decision log matches their status; release versioning remains
Proposed. Local setup uses the OpenBao reference, while baseline CI uses
isolated test values. The local repository suite and prose check passed,
and [PR #5](https://github.com/austinperrin/django-react-starter/pull/5)
merged on 2026-11-29 after the required Linux checks passed. The
[roadmap schedule](../README.md#schedule) records completion two days before the
planned end. Application implementation and integration checks belong to later
phases.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Architecture Decision Records (ADRs) index](../../adr/README.md) - Decision status.
- [Authentication and authorization phase](phase-4-identity-authorization.md) - Planned implementation and verification.
- [Dependency management](../../standards/dependencies.md) - Selection and update rules.
- [Secret management](../../adr/0002-secret-management.md) - Credential source and delivery decision.
