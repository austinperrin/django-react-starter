# Phase 3: Build the Backend Baseline

[Docs](../../README.md) > [Roadmap](../README.md) > [Milestone 1](README.md) > Phase 3

## Goal and Prerequisites

**Goal:** A Django REST Framework backend uses PostgreSQL locally and in CI,
runs independently of the frontend, and has repeatable backend checks.

**Prerequisites:** [Phase 2](phase-2-stack-decisions.md) approves runtime,
dependency, database, user-model, and local configuration choices.

## Development Checklist

- [x] Add the Django project, package metadata, resolved dependencies, and a
  narrow API endpoint that proves the backend is running.
- [x] Add the approved project-owned `AbstractBaseUser` and `PermissionsMixin`
  model in its app's first migration, before running any project migration.
  Include the selected identifier, manager, and a one-time command for creating
  the first privileged account without a seeded credential.
- [x] Add PostgreSQL-backed local setup, migration commands, and CI tests without
  product models or a production database service.
- [x] Implement the [secrets decision](../../adr/0002-secret-management.md)
  with OpenBao Agent delivery for the signing key and PostgreSQL credentials.
  Keep provider-specific setup at the runtime boundary, use isolated CI test
  values, and fail clearly when access or delivery fails. Verify a live local
  agent and backend startup before checking this item.
- [x] Add backend tests and quality checks for the delivered endpoint and setup.
- [x] Document backend structure and local operations in their canonical pages.

## Review Checklist

- [x] Verify a clean backend install, PostgreSQL migration with the user model,
  start, and test run.
- [x] Verify normal user creation and first privileged-account bootstrap against
  the selected user model; confirm group permissions work without Django admin.
- [x] Check that runtime configuration matches the approved secrets decision.
- [x] Verify OpenBao access is scoped, local restart preserves the signing
  key, and an unavailable manager or missing secret fails safely.
- [x] Review package update coverage and license/security findings.

## Exit Criteria

- [x] The API responds locally and backend checks pass against PostgreSQL from a
  clean checkout.
- [x] No source-specific domain behavior is required to use the starter.

## Progress and Evidence

In Progress. Backend scaffolding, locked dependencies, the custom user model,
its first migration, typed backend checks, the first administrator bootstrap
command, and the API liveness endpoint are committed. Local PostgreSQL setup,
PostgreSQL-backed identity tests, and the Linux backend job are in
[PR #9](https://github.com/austinperrin/django-react-starter/pull/9). The
[hosted backend checks](https://github.com/austinperrin/django-react-starter/actions/runs/47581162886)
passed a locked install, migration, tests, and type checks against the CI
PostgreSQL service; the matching
[repository checks](https://github.com/austinperrin/django-react-starter/actions/runs/47581162932)
also passed.
On 2026-12-05, local OpenBao Agent rendered the backend settings with a scoped
read-only token and owner-only file permissions. The token could not read an
unrelated path; an Agent restart rendered identical settings; a missing runtime
file stopped Django startup. Using verified TLS to the local PostgreSQL server,
`manage.py check` and migrations passed, `identity.0001_initial` was applied,
and all 13 backend tests passed. The running API returned a successful liveness
response. The temporary Agent token was revoked and its rendered file removed
after verification. Final Phase 3 review and the closing pull request remain.

The backend `uv` project is covered by weekly Dependabot updates. On
2026-12-05, `uv audit --project services/backend --locked` found no known
vulnerabilities in the 17 third-party packages it checked. Package license
metadata was reviewed. The transitive Django dependency
[`sqlparse`](https://pypi.org/project/sqlparse/) has ended maintenance;
maintainers should monitor Django's response and future advisories during
dependency reviews. The audit is a current advisory check, not a guarantee
against undisclosed issues.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Stack decisions](phase-2-stack-decisions.md) - Prerequisites.
- [Dependency management](../../standards/dependencies.md) - Package rules.
- [Secret management](../../adr/0002-secret-management.md) - Local and CI credential supply.
- [Set Up Local PostgreSQL](../../runbooks/setup-postgresql.md) - Local database procedure.
