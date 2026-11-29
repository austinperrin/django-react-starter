# ADR-0006: Identity and Authorization

[Docs](../README.md) > [ADR](README.md) > ADR-0006

* **Status**: Proposed
* **Date**: 2026-11-28
* **Authors**: @austinperrin
* **Deciders**: @austinperrin

## 1. Context and Problem Statement

The application needs public account registration, browser sign-in, self-service
account management, administrator account management, role-based access control
(RBAC), and attribute-based access control (ABAC) before it becomes a reusable
starting point. The implementation must enforce permissions in the API without
preselecting product roles, tenant rules, or an external identity provider.
The [application baseline](0005-django-react-application-baseline.md) owns
service and browser routing; the [secrets decision](0002-secret-management.md)
owns session-signing key supply.

## 2. Decision Drivers

- Make a project-owned user model and its identity field available before the
  first migration.
- Deliver the manager, permissions, account bootstrap, management API, and
  frontend management interface needed around a custom base model.
- Reuse Django's established group and permission behavior where it fits.
- Apply a small attribute policy consistently to detail, list, and create paths.
- Deny access by default and keep the API authoritative over frontend visibility.
- Protect account and access-grant changes from privilege escalation.
- Separate voluntary account deactivation from administrator suspension so a
  suspended user cannot reactivate their own account.
- Verify contact ownership and provide safe password recovery for local accounts.
- Make sign-in and session behavior testable from a clean local setup.
- Leave domain roles and tenant membership open, while preserving a clear path
  for external identity providers and account imports.

## 3. Considered Options

### User Model

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Project-owned `AbstractUser` subclass** | A project that accepts Django's default user fields as a starting point | Retains Django's groups, permissions, and session integration with little setup | Carries username-oriented fields and defaults into projects that may later need a different identity shape |
| **B. Project-owned `AbstractBaseUser` with `PermissionsMixin`** | A reusable application foundation with its own explicit identity contract | Lets the project define its initial identifier and fields while keeping Django's permission framework available | Requires a custom manager, bootstrap path, management endpoints, and more tests before use |
| **C. Built-in `User` directly** | A project that accepts Django's default identity permanently | Least initial code | Replacing it after dependent migrations and data is difficult |

[Django documents](https://docs.djangoproject.com/en/6.0/topics/auth/customizing/)
that `AUTH_USER_MODEL` must refer to a model in its app's first migration and
that changing the model later is difficult. Option B is proposed so this
project supplies the custom identity integration before another project builds
on it. `AbstractBaseUser` does not itself improve throughput or make later
schema changes automatic. The initial unique identifier and required fields
still need approval before that first migration.

### Roles and Attribute Policies

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Django Groups and permissions plus small application policy functions** | A project starting with role checks and a few contextual rules | Uses built-in RBAC; keeps ABAC rules near the backend actions they protect | Every list, create, and object path needs explicit review and tests |
| **B. Custom role and policy tables from the outset** | A project whose product defines editable role hierarchies and policies | Policy data can be managed at runtime | Preselects product semantics and adds migrations and administration work |
| **C. External policy engine** | Several services sharing complex policy decisions | Central policy lifecycle and potentially shared decisions | Operational dependency, integration cost, and a new failure mode |

[Django groups](https://docs.djangoproject.com/en/6.0/topics/auth/default/#groups)
can assign permissions to users. [Django REST Framework documents](https://www.django-rest-framework.org/api-guide/permissions/#limitations-of-object-level-permissions)
that object checks do not automatically filter list responses or authorize
creation. The proposed ABAC example uses user and account attributes to
demonstrate one policy without inventing a product resource or tenant model.

### Account Management Surface

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Django admin site** | Internal staff willing to use Django's built-in interface | Fast to configure for model administration | Creates a separate management experience and still needs careful access design |
| **B. React management interface backed by protected API endpoints** | A project that wants account management within its application | One interface and one API authorization boundary for users, groups, and grants | Requires frontend screens, API validation, privilege-escalation controls, and end-to-end tests |
| **C. External identity and administration service** | A project with an existing identity platform | Delegates account lifecycle and some access workflows | Adds provider-specific configuration and may not cover application attributes or permissions |

Option B is proposed. The backend defines and enforces management permissions;
the frontend shows eligible actions but never grants authority by hiding or
showing controls. A user can view and edit their own permitted profile fields,
change their password, deactivate their account, and request reactivation through
an identity-verifying flow. Public registration creates an unprivileged account
that cannot sign in until its email address is verified. Authorized administrators
can view and manage accounts, suspend and restore accounts, and manage groups and
permission assignments. A user cannot undo an administrator suspension. Neither
the public nor self-service API can assign roles, permissions, or protected
account-state fields. ABAC rules remain in reviewed backend code; management
endpoints validate any account attributes those rules consume. No Django admin
site is part of the baseline.

### Account Lifecycle and Future Sources

Keep registration, email verification, password recovery, voluntary
deactivation, and administrator suspension as distinct transitions with explicit
authorization. A self-deactivated account may request reactivation through a
verified recovery flow; a suspended account requires an authorized administrator
to restore it. Account deletion and data retention are product decisions, not
implicit consequences of deactivation. Public account-lookup responses must not
disclose whether an identifier exists, and public endpoints need abuse controls.
[OWASP's authentication guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
covers generic responses and account enumeration; its
[email guidance](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html)
covers verification and identifier consistency.

Keep a stable local account identity and put authentication, account
provisioning, and authorization behind separate backend boundaries. A future
project can connect an external provider, directory, or scheduled import to the
local account while retaining backend RBAC/ABAC checks. Such an integration may
need account-mapping tables and a migration. Decide how external subjects map to
local accounts, which system owns each field and account state, and how
conflicting or removed records are handled. Google, LDAP, SAML, Entra, and CSV
imports are extension examples, not Milestone 1 integrations. Django documents
support for
[other authentication sources](https://docs.djangoproject.com/en/6.0/topics/auth/customizing/#other-authentication-sources).

### Browser Authentication

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Django sessions with CSRF protection** | A browser frontend using the same public origin as its API | Uses Django's established session behavior | Requires a stable signing key, CSRF handling, and deliberate production cookie settings |
| **B. Token or external identity-provider flow** | Mobile clients, separate public origins, or existing enterprise identity | Can serve more client and identity shapes | Requires token lifecycle or provider setup beyond the initial browser baseline |

[DRF describes sessions as appropriate for AJAX clients in the same session context](https://www.django-rest-framework.org/api-guide/authentication/#sessionauthentication)
and requires CSRF tokens for unsafe session-authenticated requests. The
baseline therefore proposes sessions; another client or hosting arrangement
can add an approved authentication scheme later.

## 4. Decision Outcome

**Pending approval.** Propose a project-owned `AbstractBaseUser` model with
`PermissionsMixin`, created in its app's first migration. Supply its manager,
unique `USERNAME_FIELD`, required fields, and explicit account states as part of
the baseline. Provide a one-time command to create the first privileged account
without a seeded password. Provide public registration with email verification,
password recovery for local accounts, self-service account management, and
administrator management without Django admin. Use Django Groups and permissions
for RBAC, a small deny-by-default server-side attribute policy for ABAC, and
same-origin browser sessions with CSRF protection. Provide protected API
endpoints and a React interface for managing users, groups, and permission
assignments. Keep ABAC policy rules in backend code. Use a local development
mail backend and a configurable delivery boundary; do not select a production
mail provider in this decision.

No fixed product roles, tenant schema, organization model, SSO provider, or
browser-only authorization rule is selected. Review the exact account actions,
grant boundaries, login identifier, required fields, and account-state model
before accepting this record. The identifier, fields, and states are part of the
initial schema and cannot be left to implementation.

## 5. Consequences and Trade-offs

- **Expected benefits:** Working access controls and an explicit identity
  contract that projects can extend without first building Django integration.
- **Accepted costs if approved:** More initial user-model code, registration and
  recovery flows, email delivery configuration, management API and interface
  maintenance, session and CSRF setup, and permission testing on every API path.
- **Reconsideration triggers:** External clients, cross-origin deployment,
  product-defined roles or tenants, or policy complexity shared by more services.

## 6. Implementation and Verification

Create the user model and manager before the first backend migration. Verify
first-account bootstrap, group permissions, and registration against the selected
identifier. Implement session, lifecycle, management API, and authorization
behavior after the PostgreSQL backend exists, following the
[roadmap](../roadmap/README.md). Tests must exercise sign-in and sign-out,
session continuity across process restarts, CSRF rejection, role and attribute
allow/deny paths, list filtering, registration and email verification, password
recovery, self-service edits, voluntary deactivation and verified reactivation,
administrator suspension and restoration, and management grant changes. Include
tests for account enumeration, abuse controls, privilege escalation, self-lockout,
and changes to the last privileged account. The frontend may use permission hints
for navigation, but API checks decide access. Recheck the decision and tests
when a project adds domain resources or another identity scheme.

## Related Documents

- [Architecture Decision Records (ADRs) index](README.md) - Decision status.
- [Application baseline](0005-django-react-application-baseline.md) - Database and service boundaries.
- [Secret management](0002-secret-management.md) - Signing-key supply.
- [Roadmap](../roadmap/README.md) - Implementation progress and verification.
