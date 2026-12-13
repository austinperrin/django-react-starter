# Phase 6: Integrate Checks and Operations

[Docs](../../README.md) > [Roadmap](../README.md) > [Milestone 1](README.md) > Phase 6

## Goal and Prerequisites

**Goal:** Local tooling, CI, dependency maintenance, and runbooks cover the
delivered backend and frontend together.

**Prerequisites:** [Phase 3](phase-3-backend.md),
[Phase 4](phase-4-identity-authorization.md), and
[Phase 5](phase-5-frontend.md) supply working applications and checks.

## Development Checklist

- [ ] Add backend, frontend, PostgreSQL, account lifecycle, and authorization
  checks to the existing repository suite and CI.
- [ ] Extend Dependabot for the package managers selected in
  [Phase 2](phase-2-stack-decisions.md) after their manifests are introduced.
- [ ] Document clean setup, PostgreSQL, local start, migrations, tests, and build
  operations, including local mail capture and how to run services together or
  independently.
- [ ] Add local agent instructions for backend and frontend only where they
  specialize repository-wide guidance.
- [ ] Review and squash backend migrations into initial baselines for each
  domain before adoption. Account for migration dependencies and any existing
  development databases before replacing migration history.
- [ ] Decide whether baseline seed data belongs in migrations or in separate
  environment-specific seed scripts. Define how required data is provisioned
  and how optional development or test data stays out of other environments.

## Review Checklist

- [ ] Verify local and hosted checks on a pull request.
- [ ] Confirm required GitHub checks match actual job names and settings.
- [ ] Review dependency update coverage and operational instructions.
- [ ] Verify a fresh database builds from the consolidated domain baselines,
  required seed data is available, and any selected development-database
  transition works without unintended data loss.
- [ ] Verify seed provisioning is repeatable where required and keeps each
  environment's data separate according to the chosen approach.

## Exit Criteria

- [ ] One documented command path verifies the repository and both applications.
- [ ] Hosted checks pass on the reviewed changes.

## Progress and Evidence

Planned. Link reviewed pull requests, runs, and settings evidence here.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Repository checks](../../architecture/repository-checks.md) - Existing local checks.
- [Dependency maintenance](../../runbooks/dependency-maintenance.md) - Update procedure.
