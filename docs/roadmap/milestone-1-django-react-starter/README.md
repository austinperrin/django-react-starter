# Milestone 1: Django and React Starter

[Docs](../../README.md) > [Roadmap](../README.md) > Milestone 1

## Milestone Summary

- **Outcome:** A developer can copy this repository, initialize it as their own
  project, start PostgreSQL, run a Django REST Framework API and React/Vite
  TypeScript application, register and verify an account, sign in, recover
  access, manage their account, exercise role and attribute authorization, and
  administer accounts and access grants through the application.
- **Owner and schedule:** [Roadmap schedule](../README.md#schedule).
- **Last review:** 2026-11-29.
- **Dependencies:** The completed [repository baseline](../milestone-0-repository-scaffolding.md),
  the [decision log](../../adr/README.md), and the
  [initialization runbook](../../runbooks/initialize-repository.md).
- **Scope:** Starter identity, stack decisions, backend and frontend structure,
  PostgreSQL, registration, verification, recovery, authentication,
  authorization, application-owned management, local development, automated
  checks, and a tested adoption path.

This milestone establishes a reusable application starting point. Product models,
domain roles and attribute rules, tenancy, external identity and provisioning
integrations, production mail delivery, hosting, and infrastructure remain
project-specific choices. Backend and frontend
services have separate build and runtime boundaries so they can be operated
together or separately after deployment decisions are made.

## Milestone Readiness

- [x] The outcome and phase order are clear.
- [x] Required decisions and dependencies are identified and reviewed.
- [x] Phase owners and reviewable work are identified in the roadmap grid.
- [x] Verification and exit criteria are defined before implementation starts.

## Phase Index

| Phase | Outcome |
| :--- | :--- |
| [Phase 1: Own the starter identity](phase-1-starter-identity.md) | The repository and reusable initialization flow identify this starter. |
| [Phase 2: Record stack decisions](phase-2-stack-decisions.md) | Required application choices are approved; adopter choices remain explicit. |
| [Phase 3: Build the backend baseline](phase-3-backend.md) | A Django REST Framework API uses PostgreSQL and passes backend checks. |
| [Phase 4: Add identity and authorization](phase-4-identity-authorization.md) | Registration, recovery, account states, role permissions, attribute policy, and protected management work in the API. |
| [Phase 5: Build the frontend baseline](phase-5-frontend.md) | A React/Vite TypeScript app supports self-service and authorized administrator management. |
| [Phase 6: Integrate checks and operations](phase-6-integration.md) | Repository checks, dependency updates, and runbooks cover both applications. |
| [Phase 7: Verify adoption](phase-7-adoption.md) | A clean copy becomes an independent project and passes its own checks. |

## Progress and Changes

Phases 1 and 2 are complete. The repository identity, Milestone 0 summary, and
future adopter's initialization flow are in place. The required application
decisions were approved before packages or runtime configuration were introduced.
The proposed PostgreSQL and authorization scope added Phase 4 and changed the
milestone estimate from 3–5 to 4–6 weeks. Registration, email verification,
recovery, account-state rules, and two levels of account management now expand
the estimate to 7–10 weeks. The original
Phase 4–6 targets were 2026-12-07–09, 2026-12-10–16, and 2026-12-17–22;
their replacement dates remain open after the Phase 2 review. The Milestone 1
target remains 2026-12-22 and is at risk. Review the expanded scope and agree on
replacement dates before Phase 3 starts rather than presenting an unapproved
delivery date. External
identity providers and account imports are extension paths outside this estimate.

## Milestone Review and Handoff

- [ ] Every phase meets its exit criteria and has linked evidence.
- [ ] The reviewed pull requests are merged and applicable checks pass.
- [ ] Standards, ADRs, and documentation reflect delivered behavior.
- [ ] Accepted follow-ups have an owner and tracking destination.
- [ ] The [roadmap schedule](../README.md#schedule) records final dates and status.

## Related Documents

- [Roadmap index](../README.md) - Schedule and delivery rules.
- [Initialization runbook](../../runbooks/initialize-repository.md) - Current adoption procedure.
- [Architecture Decision Records (ADRs) index](../../adr/README.md) - Approved and open choices.
