# Architecture Decision Records (ADRs)

[Docs](../README.md) > ADR

This index lists proposed and recorded architectural decisions. The
[Architecture Decision Record (ADR) standards](../standards/architecture-decisions.md)
define their structure, numbering, review, and status lifecycle.

## Contents

- [Decision log](#decision-log)
- [Create a record](#create-a-record)
- [Related documents](#related-documents)

## Decision Log

| ID | Title | Status | Date | Summary |
| :--- | :--- | :--- | :--- | :--- |
| [ADR-0001](0001-adopt-google-documentation-style.md) | Adopt Google Developer Documentation Style | Accepted | 2026-11-07 | Use Google's guide as the editorial baseline. |
| [ADR-0002](0002-secret-management.md) | Secret Management | Accepted | 2026-11-07 | Use OpenBao as the working reference for managed secrets; permit a reviewed replacement. |
| [ADR-0003](0003-enforce-repository-quality-checks.md) | Enforce Repository Quality Checks | Accepted | 2026-11-08 | Use shared repository checks with focused linters. |
| [ADR-0004](0004-release-versioning.md) | Release Versioning | Proposed | 2026-11-09 | Compare release identifiers and leave the policy and implementation to the project. |
| [ADR-0005](0005-django-react-application-baseline.md) | Django and React Application Baseline | Accepted | 2026-11-28 | Use separate services, PostgreSQL, same-origin API routing, and locked dependencies. |
| [ADR-0006](0006-identity-and-authorization.md) | Identity and Authorization | Superseded in part by [ADR-0010](0010-session-scoped-sensitive-action-verification.md) | 2026-11-28 | Use an `AbstractBaseUser` model, registration and recovery, RBAC/ABAC, and application-owned account management. |
| [ADR-0007](0007-high-assurance-account-security.md) | Account Security and MFA Baseline | Superseded in part by [ADR-0010](0010-session-scoped-sensitive-action-verification.md) | 2026-12-08 | Require MFA for superusers by default, with configurable role policy, protected factors, and recovery. |
| [ADR-0008](0008-account-authentication-implementation.md) | Account Authentication Implementation | Superseded in part by [ADR-0009](0009-email-first-registration.md) | 2026-12-08 | Use django-allauth headless with a durable failure ceiling and project-owned hash-only recovery codes. |
| [ADR-0009](0009-email-first-registration.md) | Email-First Account Registration | Accepted | 2026-12-12 | Verify email before choosing a password and completing registration. |
| [ADR-0010](0010-session-scoped-sensitive-action-verification.md) | Session-Scoped Sensitive Action Verification | Accepted | 2026-12-12 | Bound grant authorization to each session and require single-use confirmation for personal security actions. |

## Create a Record

Copy the [Architecture Decision Record (ADR) template](template.md) and complete it
following the [ADR standards](../standards/architecture-decisions.md).
You can also create a numbered draft using the
[ADR generator](../../scripts/README.md#adr-generation).
Register the record in the decision log and update its status when the responsible
decision maker approves an outcome.

## Related Documents

- [Architecture Decision Record (ADR) standards](../standards/architecture-decisions.md) - Required content and lifecycle.
- [Documentation standards](../standards/documentation.md) - Writing, formatting, and navigation rules.
