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
- [x] Rehearse the runbook as an adopter, run local and hosted checks, and
  record the remaining verification limits.
- [x] Search active files for starter-only identity and broken links.

## Exit Criteria

- [x] The adopted copy reads as its own project and starts PostgreSQL and both
  applications with registration, local email verification, recovery, sign-in,
  self-service account management, and authorization.
- [x] The new project's checks pass and remaining project choices are explicit.

## Progress and Evidence

Phase 7 was reviewed and merged in [PR #26](https://github.com/austinperrin/django-react-starter/pull/26)
on 2026-12-18. After the completed starter reached the default branch, an adopter
created a temporary project from the GitHub template and completed initialization
and cleanup. Its repository, backend, frontend, and pull request title checks
passed. In an isolated Linux environment, the combined checks, database migrations,
role provisioning, and OpenBao Agent delivery with a scoped token passed. Browser
checks covered registration and email verification, sign-in, profile updates,
password reset, and denial of administrative access to an ordinary account.
Temporary resources and the project repository were deleted afterward.

Documentation clarifications from the rehearsal were merged in
[PR #37](https://github.com/austinperrin/django-react-starter/pull/37), and later
check improvements were verified in [PR #38](https://github.com/austinperrin/django-react-starter/pull/38).
Each adopter remains responsible for their own project settings and choices.

### Earlier Phase 7 rehearsals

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

A separate rehearsal repository was created privately from the template with a
distinct identity, fictional contacts, and simulated milestone completion. Its
draft setup PR passed hosted repository, title, backend, and frontend workflows
after cleanup. The temporary repository was deleted after review.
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

The rehearsal branch also started the normal Django development server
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

The reviewed development-origin fix was then applied to the rehearsal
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

PostgreSQL startup was also checked separately on Ubuntu: a temporary instance
initialized, started on a private Unix socket, accepted a query, and stopped.
The application rehearsals used an existing PostgreSQL server with a disposable
database. The temporary instance and files were removed afterward.

An independent OpenBao rehearsal created a temporary username and password
identity, policy, KV mount, and synthetic backend record. The identity
authenticated over verified TLS, could not read the existing backend record, and
rendered its own record to an owner-only file through Agent. The template used
the temporary mount path; the identity, policy, mounts, token, and temporary files
were removed afterward.

The rehearsal repository's Actions token defaulted to read-only. GitHub did not
allow branch protections or rulesets while the repository was private on its
current plan. After reviewing its content and history, the maintainer authorized
making it public for this verification. Its description identified it as a
temporary, unmonitored rehearsal; its fictional contacts were not monitored.

The public rehearsal had an active main-branch ruleset with no bypass actors,
five required Actions checks, pull requests, resolved review conversations, and
deletion and force-push protection. Squash was the only allowed merge method, and
the Actions policy required full commit SHA pins and allowed the reviewed checkout
action. A representative pull request with an invalid title failed the title
check and showed a blocked merge state; restoring the title passed the check and
returned the PR to a clean merge state. The single-maintainer rehearsal required
no pull request approvals, so it did not verify independent approval or CODEOWNERS
enforcement. Repository owners must verify their own settings and reporting
contacts; the temporary repository was deleted after review.
A rerun of the setup PR's workflows passed under the stricter Actions policy.
The external-check job first failed during a tool download when its TLS handshake
timed out; a retry passed. A contribution from an external fork was not tested.
A manual dispatch of the default-branch credential scan passed its full-history
checkout, scanner installation, redacted scan, and checkout-cleanliness steps;
this does not verify that a scheduled event has run.

Dependabot opened five separate backend and frontend update PRs during the
rehearsal. The initialization runbook now directs maintainers to review these
proposals and coordinate accepted updates with the setup PR; it does not treat
passing checks or the presence of a proposal as a requirement to merge it.

## Related Documents

- [Milestone 1](README.md) - Outcome and phase order.
- [Initialization runbook](../../runbooks/initialize-repository.md) - Adoption path.
- [Documentation standards](../../standards/documentation.md) - Navigation and ownership.
