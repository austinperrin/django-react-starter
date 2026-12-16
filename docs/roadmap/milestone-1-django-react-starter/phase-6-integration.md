# Phase 6: Integrate Checks and Operations

[Docs](../../README.md) > [Roadmap](../README.md) > [Milestone 1](README.md) > Phase 6

## Goal and Prerequisites

**Goal:** Local tooling, CI, dependency maintenance, and runbooks cover the
delivered backend and frontend together.

**Prerequisites:** [Phase 3](phase-3-backend.md),
[Phase 4](phase-4-identity-authorization.md), and
[Phase 5](phase-5-frontend.md) supply working applications and checks.

## Development Checklist

- [x] Run PostgreSQL-backed account lifecycle and authorization tests in backend CI.
- [x] Define a frontend CI workflow for the locked install, tests, lint, types,
  and build; verify it on a pull request before requiring it.
- [x] Integrate repository, backend, and frontend checks into one local command path.
- [x] Configure Dependabot for GitHub Actions, backend `uv`, and frontend npm;
  verify its update jobs after the configuration reaches the default branch.
- [x] Document clean setup, PostgreSQL, local start, migrations, tests, and build
  operations, including local mail capture and how to run services together or
  independently.
- [x] Add local agent instructions for backend and frontend only where they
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

Phase 6 work has started on the integration branch. On 2026-12-15, actionlint
passed for the frontend workflow, and an isolated Ubuntu container using
Node 26.15.0 passed `npm ci`, all 39 frontend tests, lint, type checking, and
the production build. The temporary container was removed afterward. The
workflow and npm update configuration still need hosted verification and review.
The first Phase 6 commit was made on 2026-12-15. The combined local command uses
a separate PostgreSQL test database and in-memory cache; shared-cache tests
remain part of backend CI. Link pull requests, runs, and settings evidence as
they become available.

An isolated Ubuntu run of the combined command passed the repository suite
(five optional tool integrations skipped), backend type checks and 194 backend
tests (two shared-cache tests skipped), and all 39 frontend tests, lint, types,
and build. This run used PostgreSQL 16 and Node 26.15.0. The temporary test
database was removed and the separate development database remained empty;
the container was removed afterward. PostgreSQL 18 and Valkey remain covered by
backend CI.

The backend-only mode passed the type check and 194 backend tests using a
disposable local PostgreSQL 17 instance; two shared-cache tests were skipped.
It did not require Node.js. The local development runbook now covers starting
either service, account mail, and the isolated test paths. Remote PostgreSQL
guidance includes the generated test-database names.

An isolated migration experiment split the identity history into two
replacement migrations: the initial user-side schema and a later part that
depends on the MFA app. A single initial replacement would create a circular
dependency because MFA also depends on the user model. With the current role
seed behavior retained for the experiment, a fresh PostgreSQL 17 database passed
194 backend tests (two shared-cache tests skipped). Fully migrated and partially
migrated disposable databases also retained their synthetic account or role data
through the replacement transition. No development database was changed. Role
provisioning and the final migration layout remain decisions to review.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Repository checks](../../architecture/repository-checks.md) - Existing local checks.
- [Dependency maintenance](../../runbooks/dependency-maintenance.md) - Update procedure.
