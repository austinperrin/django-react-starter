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
- [x] Configure Dependabot for GitHub Actions, backend `uv`, and frontend npm.
- [x] Verify the GitHub Actions Dependabot update job against the default branch.
- [x] Document clean setup, PostgreSQL, local start, migrations, tests, and build
  operations, including local mail capture and how to run services together or
  independently.
- [x] Add local agent instructions for backend and frontend only where they
  specialize repository-wide guidance.
- [x] Review and squash backend migrations into initial baselines for each
  domain before adoption. Account for migration dependencies and any existing
  development databases before replacing migration history.
- [x] Keep identity seed scripts within their domain, separate from migrations.
  Require a default role and provide optional example roles through an explicit
  setup command; tests provision their own examples.

## Review Checklist

- [x] Verify local and hosted checks on a pull request.
- [x] Confirm required GitHub checks match actual job names and settings.
- [x] Review dependency update coverage and operational instructions.
- [x] Review a fresh database built from the consolidated domain baselines and
  confirm required seed data is available.
- [x] Verify seed provisioning is repeatable where required and keeps each
  environment's data separate according to the chosen approach.

## Exit Criteria

- [x] One documented command path verifies the repository and both applications.
- [x] Hosted checks pass on the reviewed changes.

## Progress and Evidence

Phase 6 is complete and was reviewed and merged in
[PR #21](https://github.com/austinperrin/django-react-starter/pull/21).
On 2026-12-15, actionlint
passed for the frontend workflow, and an isolated Ubuntu container using
Node 26.15.0 passed `npm ci`, all 39 frontend tests, lint, type checking, and
the production build. The temporary container was removed afterward. The first
Phase 6 commit was made on 2026-12-15. The combined local command uses
a separate PostgreSQL test database and in-memory cache; shared-cache tests
remain part of backend CI. The pull request, settings, and post-merge evidence
are recorded below.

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

The identity baseline is organized by model area, with MFA protection
following the MFA dependency. Role examples use a domain-owned, explicit seed
command. A fresh PostgreSQL 17 rehearsal passed 199 backend tests, with two
shared-cache tests skipped. The sole development database was backed up and
reset, then rebuilt on PostgreSQL 18 with the new migrations and role seed.
The baseline no longer references the removed migration history.

The identity API now returns a service-unavailable response when the default
role is missing or the database cannot be queried. Liveness remains independent
of identity readiness, and administrator bootstrap reports a missing default.

On pull request [#21](https://github.com/austinperrin/django-react-starter/pull/21),
repository, external, PR-title, backend, and frontend checks passed for commit
`86ace01`. The frontend workflow now uses the checksum-verified official Node.js
archive, which complies with the repository's Actions policy. The active main
ruleset requires those five checks and retains its other protections. A local
repository run and the backend-only command passed; the latter ran 199 tests
with two shared-cache tests skipped. The Node 26 binary on the current Mac
could not start because its C++ runtime lacks a required symbol.

After the merge, the documented combined command passed on Ubuntu 24.04 against
the merged commit `d8b5f1e`, using an isolated checkout and PostgreSQL test
database. It ran the repository suite, backend type check and 199 backend tests
(two shared-cache tests skipped), and all 39 frontend tests, lint, type checking,
and build. The temporary database, role, and checkout were removed afterward.

Dependabot opened frontend npm and backend `uv` update pull requests. A manually
triggered [GitHub Actions update job](https://github.com/austinperrin/django-react-starter/network/updates/1797329327)
completed without errors against the default-branch configuration on 2026-12-16;
it proposed no updates. The weekly schedule itself has not been observed. Version
updates do not cover the custom Node.js archive pin or other artifact-manifest
entries.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Repository checks](../../architecture/repository-checks.md) - Existing local checks.
- [Dependency maintenance](../../runbooks/dependency-maintenance.md) - Update procedure.
