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

This ADR proposes an external secrets manager for development and production,
with isolated test values for baseline CI. It defines how the application
receives secrets while leaving the manager and deployment integration to the
project using this baseline.

The signing key must remain stable across process restarts for sessions to
remain valid. PostgreSQL also needs a local database connection. The project
must approve their supply before implementing the application. Production
workload identity and delivery details depend on the deployment target.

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
- Integration effort, ongoing maintenance, and cost, including self-hosting.
- How contributors obtain authorized development credentials without sharing production access.

## 3. Considered Options

| Option | Typical use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Local configuration files**, such as an ignored `.env` | Local development, offline work, or a tool running on a developer's machine | Simple to inspect and use; works offline; little supporting infrastructure | Files need protection on each machine; distributing and rotating copies requires coordination; the application needs a loading mechanism. An ignore rule does not protect a file outside Git. |
| **B. Runtime injection** through CI or hosting configuration | Automated jobs and applications running on a platform with secret configuration | Separates credentials from tracked configuration; can use the execution platform's access controls | Configuration may be spread across platforms; auditing and rotation depend on platform capabilities; environment variables can be exposed through logs, diagnostics, or child processes. |
| **C. External secrets manager** | Development and deployed workloads needing managed access, auditing, and coordinated rotation | Central management; access policies; audit and rotation capabilities, depending on the service | Adds integration and an operational dependency; may add cost; developers and workloads need identities to retrieve secrets and a plan for service failures. |

These options describe different parts of secret handling and can be combined.
For example, a managed store can supply credentials through runtime injection.
Choose the storage source and delivery mechanism for each environment rather
than assuming one option must serve the whole project.

For supporting guidance, see [OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
[GitHub Actions secrets](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets)
illustrates platform storage and delivery for CI; it is an example, not a selected provider.

The project using this baseline selects its provider. Evaluate hosted and
self-hosted managers against access control, developer onboarding, workload
identity, audit history, rotation, availability, and operating cost. Record the
choice and its setup in a project decision before connecting a deployment.
The baseline does not require the same provider in every environment.

## 4. Decision Outcome

**Pending approval.** Use an external secrets manager as the source for
development and production credentials. Keep secrets out of the repository
and project-local dotenv files. The backend reads required values from its
process environment. The project selects a manager and supplies the values
through its supported launch or deployment integration. Baseline CI uses
isolated test values without access to a manager.

| Environment | Secret source and storage | Delivery mechanism | Reason for selection |
| :--- | :--- | :--- | :--- |
| Local development | A unique Django signing key and PostgreSQL credentials per developer, stored in the selected external manager | Authenticate the developer to the manager and supply only the needed values to the API and local PostgreSQL processes at launch | Keep sessions valid across restarts and permit access removal without project-local dotenv files. |
| CI | Isolated test signing key and PostgreSQL service credentials for each job | Supply test-only values inside the job without repository or organization secrets | Keep fork PR checks reproducible without granting untrusted code external credential access. |
| Production, if applicable | Separate production values in an external manager | Use a workload identity and inject only required values through the deployment platform | Limit service access and support rotation without embedding credentials in an image or repository. |
| Future CI integrations | Separate, scoped credentials in the manager if a workflow needs external access | Authenticate the authorized job with a short-lived identity where supported | Do not introduce manager access to baseline or fork PR checks. |

- **Decision owner**: @austinperrin for the baseline contract; project
  maintainers for their manager and deployment integration.
- **Selected tools or providers**: External manager for development and
  production, with process-environment delivery to the backend. No provider is
  selected by this baseline.
- **Alternatives declined and reasons**: Project-local credential files do not
  meet the desired managed-access model. A fixed provider would force every
  project to adopt its accounts, costs, and deployment integration. Direct
  manager or GitHub secret use for baseline CI tests would block or weaken fork
  PR verification because
  [GitHub withholds Actions secrets from fork PR runs](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets).
- **Approval date**: Pending.

## 5. Consequences and Trade-offs

If approved, local sessions can survive process restarts and database tests can
use PostgreSQL without shared project credentials. Developers and deployed
workloads need access to the manager; unavailable manager access must fail
clearly. The project must select and operate a manager before local development
or production startup. A self-hosted manager also needs hosting, backups, and
availability planning. Protect values while in process environments and logs.
Keep baseline CI independent of external access. Choose the production
integration when a deployment target is selected. Django's
[deployment checklist](https://docs.djangoproject.com/en/6.0/howto/deployment/checklist/)
requires a private signing key and treats database passwords as sensitive.

## 6. Implementation and Verification

Repository setup must not create `.env` files or require a provider solely
because this Proposed record exists. Implement one documented runtime contract
for the Django signing key and PostgreSQL credentials. Read required values
from the process environment, fail startup when they are missing, and avoid
provider-specific application code. CI must exercise that contract with
isolated test values and no external secret access.

Before a project runs locally, its maintainers select a manager and document
developer authentication, secret names, access removal, and a launch path that
supplies values to the API and local PostgreSQL processes without printing or
committing them. Before production deployment, define workload identity and
injection for the selected host; do not embed a long-lived shared token in the
application. Verify that local sessions survive restarts and that loss of
manager access fails clearly. Record the provider choice in a project ADR.

Record the work needed to implement and verify the decision. This is a decision
checklist; put operational commands in the project's canonical runbooks
and link to them here.

| Item to resolve | Project plan or evidence |
| :--- | :--- |
| Workload authentication and authorization | Keep local and CI database access isolated; define deployment identity with its host. |
| Developer access, onboarding, and access removal | Select a manager during project setup, provision development values, and document account removal. |
| Separation of development, CI, and production credentials | Use distinct values in every environment; select production controls before deployment. |
| Rotation, revocation, and handling existing credentials during migration | Preserve session continuity during planned key rotation; follow the exposure procedure for compromised values. |
| Safe logging and failure behavior when secrets are missing or unavailable | Never print keys or passwords; fail startup when a required stable value is absent. |
| Verification that authorized workloads can access only their intended secrets | Test development and CI isolation; verify production access after deployment decisions. |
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
