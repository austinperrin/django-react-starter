# Phase 7: Verify Adoption

[Docs](../../README.md) > [Roadmap](../README.md) > [Milestone 1](README.md) > Phase 7

## Goal and Prerequisites

**Goal:** A clean copy of this starter becomes an independent project through
the documented initialization flow and runs its own checks.

**Prerequisites:** [Phase 6](phase-6-integration.md) completes the integrated
checks and runbooks.

## Development Checklist

- [ ] Adapt the initialization runbook and helper to replace starter identity,
  contacts, and example UI/API material with project-owned content.
- [x] Collapse starter-specific roadmap history into the new project's starting
  baseline while preserving reusable standards, decisions, and runbooks.
- [x] Test the cleanup preview, apply, rollback, and refusal cases in a copy.
- [ ] Record which GitHub controls must be activated in each new repository.

## Review Checklist

- [ ] Start from a clean template copy with a distinct remote and identity.
- [ ] Follow the runbook as an adopter, then run local and hosted checks.
- [ ] Search active files for starter-only identity and broken links.

## Exit Criteria

- [ ] The adopted copy reads as its own project and starts PostgreSQL and both
  applications with registration, local email verification, recovery, sign-in,
  self-service account management, and authorization.
- [ ] The new project's checks pass and remaining project choices are explicit.

## Progress and Evidence

An initial local rehearsal used a disposable clone with a fictitious destination
and simulated completed milestone dates. Configuration and cleanup previews
and applies succeeded; the source-only records and helper were removed, and a
project baseline was created. Retained source author and license attribution
remained intact. This rehearsal did not create a GitHub repository, activate
repository controls, or exercise the full application adoption journey.

After the Phase 6 closeout merged, a second simulated adoption used a clean
Ubuntu checkout, a fictitious GitHub destination, and simulated milestone
completion. After initialization and cleanup, the combined project command
passed: the repository suite (five optional integrations skipped), backend type
check and 199 backend tests (two shared-cache tests skipped), and 39 frontend
tests, lint, type checking, and build. Its temporary database, role, and checkout
were removed. The 17 initialization regression tests also passed against the
Phase 7 branch, including refusal and rollback cases. This did not verify hosted
checks or authenticated browser journeys in an actual adopted repository.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Initialization runbook](../../runbooks/initialize-repository.md) - Adoption path.
- [Documentation standards](../../standards/documentation.md) - Navigation and ownership.
