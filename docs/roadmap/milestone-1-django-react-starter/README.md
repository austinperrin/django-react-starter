# Milestone 1: Django and React Starter

[Docs](../../README.md) > [Roadmap](../README.md) > Milestone 1

## Milestone Summary

- **Outcome:** A developer can copy this repository, initialize it as their own
  project, start PostgreSQL, run a Django REST Framework API and React/Vite
  TypeScript application, register and verify an account, sign in, recover
  access, manage their account, exercise role and attribute authorization, and
  administer accounts and access grants through the application.
- **Owner and schedule:** [Roadmap schedule](../README.md#schedule).
- **Last review:** 2026-12-22.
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

Phases 1–7 and the milestone's final review and handoff are complete.
The starter includes its repository identity, initialization flow, application
baseline, and integrated checks. The phase records describe the implementation,
review, and verification evidence. The
[initialization runbook](../../runbooks/initialize-repository.md) guides adopters
in recording their own roadmap and decisions.

During planning, the milestone estimate rose from 3–5 to 4–6 and then 7–10
weeks as PostgreSQL, registration, recovery, and authorization entered scope.
Review of the phase checklists raised the Phase 3 estimate to 5–8
working days for the custom user model, PostgreSQL setup, and backend checks;
Phase 4 to 15–25 days for account lifecycle and access controls; Phase 5 to
10–15 days for the frontend flows and tests; and Phases 6 and 7 to 5–8 days
each for integration and adoption verification. Those phases totaled 40–64
working days. Together with the original estimates for the completed phases and
five working days for final review, the milestone estimate became 10–15 weeks.

The original Phase 4–6 targets were 2026-12-07–09, 2026-12-10–16, and
2026-12-17–22. The [revised schedule](../README.md#schedule) moved the Milestone 1
target from 2026-12-22 to 2027-03-02. The revised plan budgeted 7, 20, 13, 7,
and 7 working days for Phases 3–7, respectively, followed by five days for final review and
integration fixes. The dates exclude weekends and the
[observed federal holidays](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/)
on December 25, January 1, January 18, and February 15. They also treat
December 24 and 31 as non-working days for common year-end closures. School and
business calendars vary; the plan assumes no other time away. External identity
providers and account imports remain outside this estimate.

## Milestone Review and Handoff

- [x] Every phase meets its exit criteria and has linked evidence.
- [x] The milestone implementation pull requests are merged and applicable
  checks passed.
- [x] Standards, ADRs, and documentation reflect delivered behavior.
- [x] Accepted follow-ups have an owner and tracking destination.
- [x] The [roadmap schedule](../README.md#schedule) records final dates and status.

Repository maintainers own the following existing items for later review:

- The [security-method improvements](phase-5-frontend.md#security-method-follow-ups)
  were deferred from Phase 5 and await prioritization.
- [Automated browser journeys](phase-5-frontend.md#future-browser-verification)
  are a possible future improvement to frontend verification.
- The [TypeScript update PR #33](https://github.com/austinperrin/django-react-starter/pull/33)
  remains open; its frontend check failed and requires a separate dependency review.

The milestone handoff was reviewed and merged in [PR #35](https://github.com/austinperrin/django-react-starter/pull/35)
on 2026-12-22. A subsequent [adopter rehearsal](phase-7-adoption.md#progress-and-evidence)
initialized and verified a temporary project from the completed starter.
Project-specific settings and product choices remain with each project's maintainers.

## Related Documents

- [Roadmap index](../README.md) - Schedule and delivery rules.
- [Initialization runbook](../../runbooks/initialize-repository.md) - Current adoption procedure.
- [Architecture Decision Records (ADRs) index](../../adr/README.md) - Approved and open choices.
