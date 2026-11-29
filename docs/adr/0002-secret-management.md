# ADR-0002: Secret Management

[Docs](../README.md) > [ADR](README.md) > ADR-0002

* **Status**: Proposed
* **Date**: 2026-11-07
* **Authors**: @austinperrin
* **Deciders**: Pending assignment by the project

## 1. Context and Problem Statement

The project needs to decide how secrets are stored, supplied to its
applications and automation, and maintained over time. The proposed
[application baseline](0005-django-react-application-baseline.md) uses
PostgreSQL, and the proposed [identity design](0006-identity-and-authorization.md)
uses sessions. Local development, CI, and deployed environments have different
credential needs.

This ADR provides options and a candidate local and CI approach for review. No
storage mechanism, provider, configuration file format, or application
integration is approved by this Proposed record.

The signing key must remain stable across process restarts for sessions to
remain valid. PostgreSQL also needs a local database connection. The project
must approve their supply before implementing the application. Deployment
credentials remain open until a deployment target exists.

The repository's [ignore rules](../../.gitignore) exclude common local credential
files. They do not determine how the project must store or deliver secrets.
Security reporting follows the [security policy](../../SECURITY.md). Detailed
rotation and recovery follow the
[credential-exposure procedure](../runbooks/secret-rotation.md), independently of
the storage approach selected here.

## 2. Decision Drivers

Evaluate the options against the project's actual needs:

- Environments and workloads that need secrets, including developer machines and CI.
- Who may read, change, or revoke credentials, and how that access is removed.
- Required audit history, rotation frequency, and credential lifetime.
- Availability requirements and behavior when the secret source cannot be reached.
- Integration effort, ongoing maintenance, and cost.
- How contributors obtain authorized development credentials without sharing production access.

## 3. Considered Options

| Option | Typical use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Local configuration files**, such as an ignored `.env` | Local development, offline work, or a tool running on a developer's machine | Simple to inspect and use; works offline; little supporting infrastructure | Files need protection on each machine; distributing and rotating copies requires coordination; the application needs a loading mechanism. An ignore rule does not protect a file outside Git. |
| **B. Runtime injection** through CI or hosting configuration | Automated jobs and applications running on a platform with secret configuration | Separates credentials from tracked configuration; can use the execution platform's access controls | Configuration may be spread across platforms; auditing and rotation depend on platform capabilities; environment variables can be exposed through logs, diagnostics, or child processes. |
| **C. Managed secret store** | Projects needing shared access policies, auditing, or coordinated rotation across workloads | Central management; access policies; audit and rotation capabilities, depending on the service | Adds integration and an operational dependency; may add cost; workloads need an identity to retrieve secrets and a plan for service failures. |

These options describe different parts of secret handling and can be combined.
For example, a managed store can supply credentials through runtime injection.
Choose the storage source and delivery mechanism for each environment rather
than assuming one option must serve the whole project.

For supporting guidance, see [OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
[GitHub Actions secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
illustrates platform storage and delivery for CI; it is an example, not a selected provider.

## 4. Decision Outcome

**Pending approval.** The following candidate supplies stable local credentials
and isolated CI values without selecting a production secret provider. The
exact local file format or process environment mechanism is still open.

| Environment | Secret source and storage | Delivery mechanism | Reason for selection |
| :--- | :--- | :--- | :--- |
| Local development | A unique, private Django signing key and PostgreSQL credentials for each developer | Generate or provision locally, then load through an ignored local file or process environment | Keep sessions valid across restarts without sharing a credential between projects. |
| CI | Isolated signing key and PostgreSQL service credentials for each job | Supply within the job; no external credential required for fork PR checks | Keep tests reproducible without granting untrusted code access to repository secrets. |
| Production, if applicable | Pending deployment decision | Inject through the selected host or secret source | Select access, rotation, and availability controls for the actual deployment. |
| Future CI integrations | GitHub Actions secrets or short-lived identity when a workflow needs external access | Limit delivery to the job that needs it | Do not introduce a credential before an integration exists. |

- **Decision owner**: @austinperrin for the application baseline; project maintainers
  for later deployment choices.
- **Selected tools or providers**: Pending approval; no provider is required for
  local development or baseline CI.
- **Alternatives declined and reasons**: Pending final review of local supply.
- **Approval date**: Pending.

## 5. Consequences and Trade-offs

If approved, local sessions can survive process restarts and database tests can
use PostgreSQL without shared project credentials. Developers must protect their
local files or environment, and maintainers must verify that CI secrets cannot
reach untrusted pull-request code. Reconsider this approach when adding
production hosting, external services, or cross-service credentials. Django's
[deployment checklist](https://docs.djangoproject.com/en/6.0/howto/deployment/checklist/)
requires a private signing key and treats database passwords as sensitive.

## 6. Implementation and Verification

Repository setup must not create `.env` files, install a secret loader, or require
a provider solely because this Proposed record exists. Once the local approach
is approved, implement a private key and database credential supply with the
backend and verify that a clean setup never prints or commits their values.

Record the work needed to implement and verify the decision. This is a decision
checklist; put operational commands in the project's canonical runbooks
and link to them here.

| Item to resolve | Project plan or evidence |
| :--- | :--- |
| Workload authentication and authorization | Keep local and CI database access isolated; define deployment identity with its host. |
| Developer access, onboarding, and access removal | Generate or provision local-only values during setup; document removal when a developer leaves. |
| Separation of development, CI, and production credentials | Use distinct values in every environment; select production controls before deployment. |
| Rotation, revocation, and handling existing credentials during migration | Preserve session continuity during planned key rotation; follow the exposure procedure for compromised values. |
| Safe logging and failure behavior when secrets are missing or unavailable | Never print keys or passwords; fail startup when a required stable value is absent. |
| Verification that authorized workloads can access only their intended secrets | Test local and CI isolation; verify production access after deployment decisions. |
| Documentation and checks needed to maintain the selected approach | Add local setup and recovery instructions with the approved implementation. |

Complete and review this decision using the
[Architecture Decision Record (ADR) standards](../standards/architecture-decisions.md).
Track any remaining implementation work explicitly.

## Related Documents

- [Architecture Decision Records (ADRs) index](README.md) - Decision history.
- [Architecture Decision Record (ADR) standards](../standards/architecture-decisions.md) - Decision structure and status lifecycle.
- [Security policy](../../SECURITY.md) - Private reporting and immediate guidance for exposed credentials.
- [Git ignore rules](../../.gitignore) - Version-control exclusions for local credential files.
- [Application baseline](0005-django-react-application-baseline.md) - PostgreSQL and service choices.
- [Identity and authorization](0006-identity-and-authorization.md) - Session-signing requirements.
