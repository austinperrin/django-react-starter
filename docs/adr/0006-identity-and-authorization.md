# ADR-0006: Identity and Authorization

[Docs](../README.md) > [ADR](README.md) > ADR-0006

* **Status**: Superseded by [ADR-0010](0010-session-scoped-sensitive-action-verification.md) for sensitive-action verification; other decisions remain applicable
* **Date**: 2026-11-28
* **Authors**: @austinperrin
* **Deciders**: @austinperrin
* **Approval Date**: 2026-11-29

## 1. Context and Problem Statement

The application needs public account registration, browser sign-in, self-service
account management, administrator account management, role-based access control
(RBAC), and attribute-based access control (ABAC) before it becomes a reusable
starting point. The implementation must enforce permissions in the API without
choosing product roles, tenant rules, or an external identity provider.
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

[Django documents](https://docs.djangoproject.com/en/6.1/topics/auth/customizing/)
that `AUTH_USER_MODEL` must refer to a model in its app's first migration and
that changing the model later is difficult. Option B is selected so this
project supplies the custom identity integration before another project builds
on it. `AbstractBaseUser` does not itself improve throughput or make later
schema changes automatic. The selected identifier and required fields must be
implemented before that first migration.

### Login Identifier and Account Fields

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Email as `USERNAME_FIELD`; UUID as the stable account ID; optional username** | Public registration that verifies email and supports local password recovery | One familiar local sign-in identifier, an optional handle, and a stable ID that does not change when either changes | Email comparison and uniqueness need one consistent rule; a provider-only account needs its own authentication backend |
| **B. Username as `USERNAME_FIELD`; email as a separate contact field** | Products where a stable public handle is central | Login does not depend on a changeable address | Adds another required identifier and conflict policy to registration, recovery, and imports |
| **C. Opaque login identifier with a custom authentication backend** | Several identity sources with different identifiers from the outset | Can separate all external identifiers from the local account | Requires additional mapping and authentication code before there is an integration to exercise it |

Option A is selected with the useful part of Option B: keep a distinct,
optional, unique username field that can serve as a public handle without
making it a second sign-in credential in the baseline. Use a UUID primary key
and no required product profile fields. Require an email for local password
accounts and verification before local sign-in or recovery. Permit a null email
in the schema for a future provider-only account; such an account needs
provider authentication and has no local password recovery until it adds a
verified local address. Provider-only accounts must have unusable local
passwords; the local sign-in API rejects blank identifiers. Normalize and
compare non-null emails consistently in registration, sign-in, recovery, and
address changes. Enforce the chosen uniqueness rule in PostgreSQL as well as
API validation. Changing an email requires verification of the new address
before it becomes the login address. The project can later add username sign-in
through an explicit authentication backend and ambiguity policy without
replacing the UUID account key.

### Email Comparison

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Lowercase the domain; preserve local-part case** | A project that must support mail providers with case-sensitive local parts | Avoids silently combining distinct addresses at those providers | Users must enter the local part consistently; equivalent mailboxes may produce separate accounts at other providers |
| **B. Compare the entire address without regard to case** | A project that prioritizes predictable sign-in across common mail providers | `Austin.Perrin` and `austin.perrin` resolve to one account, and case-only duplicates are rejected | May combine distinct local parts at a provider that treats case as significant; the policy must be consistent and verified |
| **C. Apply provider-specific aliases or dot rules** | A product with a known, controlled mail provider | Can treat provider aliases as the same mailbox | Adds provider assumptions and can misidentify accounts when those rules change or are applied elsewhere |

Option B is selected. Compare the entire address without regard to case so a
case change at sign-in or recovery does not select a different account. Preserve
the submitted address for display and delivery; use one canonical comparison
form and a PostgreSQL-enforced uniqueness rule for non-null addresses across
registration, sign-in, recovery, and email changes. Verify ownership before
activating an address, and reject a new address if its canonical form already
belongs to another account. Do not remove dots, plus tags, or other
provider-specific characters. This policy deliberately treats addresses that
differ only by case as one identity, even if a particular mail provider could
deliver them to distinct mailboxes. A project using such a provider must review
the policy before importing accounts. [PostgreSQL expression indexes](https://www.postgresql.org/docs/current/indexes-expressional.html)
can enforce uniqueness on a lowercased comparison value. [OWASP email
comparison guidance](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html#case-sensitivity)
calls for an explicit rule and cautions about the collision risk.

### Account States

Use explicit `pending_verification`, `active`, `self_deactivated`, and
`suspended` states, with a separate email-verification timestamp. A local
password account becomes active only after email verification, except for the
explicit first-administrator development override; a future
provider-only account may become active after its approved provider flow. Expose
the account state through Django's `is_active` attribute without a second
independently writable activation flag. The first privileged account starts
pending verification. An explicit bootstrap flag may activate that account
without email verification only when backend debug mode is enabled. The
verification timestamp remains unset. Do not enable backend debug mode in a
deployed environment. Restoration from suspension returns an unverified local
account to pending verification and an eligible verified account to active.
Password recovery does not clear a suspension.
Account state changes must be checked in the API, including when a session
already exists.

### Roles and Attribute Policies

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Django Groups and permissions plus small application policy functions** | A project starting with role checks and a few contextual rules | Uses built-in RBAC; keeps ABAC rules near the backend actions they protect | Every list, create, and object path needs explicit review and tests |
| **B. Custom role and policy tables from the outset** | A project whose product defines editable role hierarchies and policies | Policy data can be managed at runtime | Preselects product semantics and adds migrations and administration work |
| **C. External policy engine** | Several services sharing complex policy decisions | Central policy lifecycle and potentially shared decisions | Operational dependency, integration cost, and a new failure mode |

[Django groups](https://docs.djangoproject.com/en/6.1/topics/auth/default/#groups)
can assign permissions to users. [Django REST Framework documents](https://www.django-rest-framework.org/api-guide/permissions/#limitations-of-object-level-permissions)
that object checks do not automatically filter list responses or authorize
creation. The selected ABAC example uses user and account attributes to
demonstrate one policy without inventing a product resource or tenant model.

### Account Management Surface

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Django admin site** | Internal staff willing to use Django's built-in interface | Fast to configure for model administration | Creates a separate management experience and still needs careful access design |
| **B. React management interface backed by protected API endpoints** | A project that wants account management within its application | One interface and one API authorization boundary for users, groups, and grants | Requires frontend screens, API validation, privilege-escalation controls, and end-to-end tests |
| **C. External identity and administration service** | A project with an existing identity platform | Delegates account lifecycle and some access workflows | Adds provider-specific configuration and may not cover application attributes or permissions |

Option B is selected. The backend defines and enforces management permissions;
the frontend shows eligible actions but never grants authority by hiding or
showing controls. A user can view and edit their own permitted profile fields,
change their password, deactivate their account, and request reactivation through
an identity-verifying flow. Public local registration creates an unprivileged
account that cannot sign in until its email address is verified. Authorized
administrators can manage accounts according to the boundaries below; the
system administrator also manages groups and grants. A user cannot undo an
administrator suspension. Neither
the public nor self-service API can assign roles, permissions, or protected
account-state fields. ABAC rules remain in reviewed backend code; management
endpoints validate any account attributes those rules consume. No Django admin
site is part of the baseline.

### Baseline Management Boundaries

| Actor | Allowed account actions | Boundary |
| :--- | :--- | :--- |
| Public visitor | Register and use email verification or recovery flows | Cannot read accounts or choose roles, permissions, or activation state. |
| Signed-in account owner | View and edit permitted fields on their own account; change password or email through verified flows; voluntarily deactivate | Cannot edit another account or any grant, verification marker, or administrator suspension. |
| Delegated account manager with a dedicated permission | List and manage ordinary accounts; suspend and restore ordinary accounts | Cannot manage a superuser or another account manager, assign groups or permissions, change passwords directly, or change verified addresses without the account owner's proof. |
| Active system administrator with `is_superuser` | Manage all account records, groups, and permission assignments through protected API actions | Cannot remove or suspend the last active superuser; grant and superuser changes require reauthentication. |

No product-specific group is created by default. The one-time bootstrap creates
the initial system administrator in a pending state; it can sign in only after
email verification unless the explicit development bootstrap override is used.
That administrator may delegate routine account management
by assigning the dedicated permission
through a group. Public registration grants neither that permission nor
`is_superuser`. Only an active superuser may change group membership, direct
permissions, or superuser status in the baseline. The delegated permission
controls which accounts an administrator can manage; the target's attributes
and the requested action supply the ABAC part of the decision. Apply the same
policy to lists, details, creation, updates, and state transitions. Reject
protected fields on self-service and delegated-admin input rather than relying
on hidden frontend controls. Require recent reauthentication before changing
groups, direct permissions, or superuser status. [OWASP recommends least privilege and default
denial](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html);
[DRF notes](https://www.django-rest-framework.org/api-guide/permissions/#limitations-of-object-level-permissions)
that object checks do not filter list responses or authorize creation by
themselves.

### Account Lifecycle and Future Sources

Keep registration, email verification, password recovery, voluntary
deactivation, and administrator suspension as distinct transitions with explicit
authorization. A self-deactivated account may request reactivation through a
verified recovery flow; a suspended account requires an authorized administrator
to restore it. Account deletion and data retention are product decisions, not
implicit consequences of deactivation. Public account-lookup responses must not
disclose whether an identifier exists, and public endpoints need abuse controls.
[OWASP authentication guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
covers generic responses and account enumeration; its
[email guidance](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html)
covers verification and identifier consistency.

Keep the local account's UUID independent of any sign-in address, username, or
provider identity. A future SSO integration can add an `ExternalIdentity` table
linking its issuer and stable subject to that UUID. Link a provider to an
existing account only after the user proves control of both accounts, or through
an explicitly authorized administrator process. An email supplied by a provider
may differ from the local login or contact email; do not overwrite the local
address or link accounts solely because their emails match. The provider's
subject, not its email claim, identifies the external account; see the
[OpenID Connect identity rules](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

For example, one local account can keep UUID `account-uuid`, login email
`personal@example.test`, and optional username `alex`. A linked provider may
report `work@example.test` and identify that person through its issuer and
subject. A successful provider sign-in resolves the link to `account-uuid`, then
applies the local account state and RBAC/ABAC policy. The local login email and
username do not change merely because the provider reports different values.

Keep authentication, account provisioning, and authorization behind separate
backend boundaries. A future project can connect Google, LDAP, SAML, Entra, or
scheduled CSV imports while retaining backend RBAC/ABAC checks. A directory or
import may need a source-specific stable key instead of an OIDC subject. Decide
which system owns each field, whether an externally managed account has a local
password, and how conflicting or removed records affect access. External
authentication does not clear an administrator suspension or assign local
permissions by itself. These integrations and their mapping tables are outside
the application baseline. Django documents support for
[other authentication sources](https://docs.djangoproject.com/en/6.1/topics/auth/customizing/#other-authentication-sources).

### Browser Authentication

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Django sessions with CSRF protection** | A browser frontend using the same public origin as its API | Uses Django's established session behavior | Requires a stable signing key, CSRF handling, and deliberate production cookie settings |
| **B. Token or external identity-provider flow** | Mobile clients, separate public origins, or existing enterprise identity | Can serve more client and identity shapes | Requires token lifecycle or provider setup beyond the initial browser baseline |

[DRF describes sessions as appropriate for AJAX clients in the same session context](https://www.django-rest-framework.org/api-guide/authentication/#sessionauthentication)
and requires CSRF tokens for unsafe session-authenticated requests. The
baseline therefore uses sessions; another client or hosting arrangement
can add an approved authentication scheme later.

## 4. Decision Outcome

**Selected approach.** Use a project-owned `AbstractBaseUser` model with
`PermissionsMixin`, created in its app's first migration. Use a UUID primary
key, email as `USERNAME_FIELD` with uniqueness for non-null values, an optional
unique username handle, no required product profile fields, and explicit account
states. Compare the entire email address without regard to case, with one
database-enforced uniqueness rule. Supply a custom manager
and a one-time command to create the first privileged account without a seeded
password. Require email verification by default. Allow an explicit bootstrap
override only with backend debug mode enabled, without marking the email as
verified.
Provide public registration with email verification, password recovery for
local accounts, self-service account management, and administrator management
without Django admin. Use Django Groups and permissions for RBAC, a small
deny-by-default server-side attribute policy for ABAC, and
same-origin browser sessions with CSRF protection. Provide protected API
endpoints and a React interface for managing users, groups, and permission
assignments. Keep ABAC policy rules in backend code. Use a local development
mail backend and a configurable delivery boundary; do not select a production
mail provider in this decision. Account owners may manage only their own safe
fields. A dedicated permission may delegate routine management of ordinary
accounts; an active superuser controls groups, grants, and privileged accounts.

No fixed product roles, tenant schema, organization model, SSO provider, or
browser-only authorization rule is selected. The identifier, account states,
email comparison rule, and grant boundaries are part of this decision and must
be implemented and tested as specified.

## 5. Consequences and Trade-offs

- **Expected benefits:** Working access controls and an explicit identity
  contract that projects can extend without first building Django integration.
- **Accepted costs:** More initial user-model code, registration and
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
case-only duplicate registration and sign-in, recovery with different casing,
delegated-manager attempts against privileged accounts, and changes to the last
active superuser. The frontend may use permission hints
for navigation, but API checks decide access. Recheck the decision and tests
when a project adds domain resources or another identity scheme.

## Related Documents

- [Architecture Decision Records (ADRs) index](README.md) - Decision status.
- [Application baseline](0005-django-react-application-baseline.md) - Database and service boundaries.
- [Secret management](0002-secret-management.md) - Signing-key supply.
- [Roadmap](../roadmap/README.md) - Implementation progress and verification.
