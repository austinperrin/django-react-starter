# Phase 7: Verify Adoption

[Docs](../../README.md) > [Roadmap](../README.md) > [Milestone 1](README.md) > Phase 7

## Goal and Prerequisites

**Goal:** A clean copy of this starter becomes an independent project through
the documented initialization flow and runs its own checks.

**Prerequisites:** [Phase 6](phase-6-integration.md) completes the integrated
checks and runbooks.

## Development Checklist

- [x] Provide initialization steps and helper support for replacing starter
  identity and contacts and reviewing example application material.
- [x] Collapse starter-specific roadmap history into the new project's starting
  baseline while preserving reusable standards, decisions, and runbooks.
- [x] Test the cleanup preview, apply, rollback, and refusal cases in a copy.
- [x] Record which GitHub controls must be activated in each new repository.

## Review Checklist

- [x] Start from a clean template copy with a distinct remote and identity.
- [ ] Follow the runbook as an adopter, then run local and hosted checks.
- [x] Search active files for starter-only identity and broken links.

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

A separate private rehearsal repository was created from the template with a
distinct identity, fictional contacts, and simulated milestone completion. Its
draft setup PR passed hosted repository, title, backend, and frontend workflows
after cleanup. The temporary repository is intended to be deleted after review.
Searches of retained tracked files found no source-repository or starter-only
references; historical ADR authorship and license attribution were preserved.
The combined command also passed on the rehearsal branch in an isolated Ubuntu
checkout: the repository suite (five optional integrations skipped), backend
type check and 199 backend tests (two shared-cache tests skipped), and 39
frontend tests, lint, type checking, and build. Temporary test files, database,
and database role were removed. With a Node 26 production build, a Django test
server, synthetic mail, and a disposable PostgreSQL test database, browser checks
passed for registration, verification, password reset, deactivation, reactivation,
MFA sign-in, role management, member access, and profile updates.

The private rehearsal branch also started the normal Django development server
and Vite server on Ubuntu 24.04 after applying migrations and seeding roles.
The frontend served the project title, and proxied liveness and session requests
reached the backend. This used a temporary PostgreSQL database, a separate local
Redis-compatible cache, and a synthetic runtime settings file; the test did not
initially exercise OpenBao authentication or full browser journeys through the
development servers. A subsequent read-only Agent rehearsal authenticated to the
existing OpenBao instance over verified TLS and rendered the adopted template to
an owner-only file; it did not establish a new adopter identity or secret record.

The development-server browser rehearsal exposed a backend-origin reactivation
link; email-change messages used the same link construction. With the proposed
development-origin fix applied in a temporary checkout, registration, password
reset, reactivation, and email-change journeys passed. The browser reached the
remote test server through a local tunnel, so the test rewrote the emitted
frontend URLs for that transport.
The full backend check passed 201 tests with two shared-cache tests skipped. The
temporary servers, database, role, test mail, and files were removed afterward.

The reviewed development-origin fix was then applied to the private rehearsal
branch. Its hosted repository, pull request title, backend, and frontend checks
passed. The combined project checks also passed in a fresh isolated Ubuntu
checkout of that branch, including the backend and frontend suites. The test
database, role, and checkout were removed afterward. The local checks continue
to skip shared-cache concurrency tests, which the backend workflow exercises.

A fresh simulated adoption from the updated Phase 7 branch previewed and
applied configuration and cleanup, changed the project identity, and passed
the combined project checks on Ubuntu. It used fictional contacts and simulated
completion dates; it did not repeat the hosted setup or browser journeys in that
copy. The temporary checkout, database, and role were removed.

An independent OpenBao rehearsal created a temporary userpass identity, policy,
KV mount, and synthetic backend record. The identity authenticated over verified
TLS, could not read the existing backend record, and rendered its own record to
an owner-only file through Agent. The template used the temporary mount path; the
identity, policy, mounts, token, and temporary files were removed afterward.

The private repository's Actions token defaults to read-only, but its default
merge methods and action allowance differ from the source repository. GitHub
reported that branch protection and rulesets require a plan upgrade or public
visibility for this private repository. It remains private; required checks and
review controls could not be activated or verified there. The fictional contacts
are not monitored and the repository is retained only for review.

Dependabot opened five separate backend and frontend update PRs during the
rehearsal. The initialization runbook now directs maintainers to review these
proposals and coordinate accepted updates with the setup PR; it does not treat
passing checks or the presence of a proposal as a requirement to merge it.

The repository protection gap requires a supported GitHub plan or another
repository where those controls can be verified; do not treat the private
rehearsal's passing workflows as proof of required checks or reviews.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Initialization runbook](../../runbooks/initialize-repository.md) - Adoption path.
- [Documentation standards](../../standards/documentation.md) - Navigation and ownership.
