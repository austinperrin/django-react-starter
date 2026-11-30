# ADR-0002: Secret Management

[Docs](../README.md) > [ADR](README.md) > ADR-0002

* **Status**: Accepted
* **Date**: 2026-11-07
* **Authors**: @austinperrin
* **Deciders**: @austinperrin
* **Approval Date**: 2026-11-29

## 1. Context and Problem Statement

The project needs to decide how secrets are stored, supplied to its
applications and automation, and maintained over time. The
[application baseline](0005-django-react-application-baseline.md) uses
PostgreSQL, and the [identity design](0006-identity-and-authorization.md)
uses sessions. Local development, CI, and deployed environments have different
credential needs.

Use [OpenBao](https://openbao.org/) as the working secrets manager for local
development and as the reference integration for deployed workloads. Baseline
CI uses isolated test values. The starter must provide a working local path;
projects may replace OpenBao with a manager that meets the same security and
runtime requirements. The application needs a narrow boundary so a provider
change does not spread through Django settings and domain code.

This is a risk reduction goal, not a claim that a running process leaves no
trace. Django and its database client must hold secret values in memory, and
operating-system diagnostics, swap, crash dumps, or accidental logging can
expose them. The repository's [ignore rules](../../.gitignore) exclude common
local credential files but do not determine how secrets are delivered. The
[security policy](../../SECURITY.md) and
[credential-exposure procedure](../runbooks/secret-rotation.md) still apply.

## 2. Decision Drivers

- Keep live secrets out of Git, project-local dotenv files, images, command
  arguments, and routine process-environment configuration.
- Authenticate developers and workloads without a long-lived bootstrap token
  committed to the repository or installed as a shared application credential.
- Scope access by service and environment, audit retrieval, and support
  revocation and rotation.
- Keep the Django signing key stable across restarts; plan key rotation without
  abruptly invalidating legitimate sessions.
- Support PostgreSQL credentials with a defined lifetime and renewal or
  restart behavior, including future short-lived credentials.
- Fail clearly when identity, authorization, or the manager is unavailable.
- Keep fork-safe CI independent of manager access and provider accounts.
- Provide a self-hosted reference without a software license fee. Account for
  the infrastructure and operating work needed to keep it secure and available.
- Allow a project to replace OpenBao without changing domain code or the
  application-facing secret contract.

## 3. Considered Options

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Manager-supplied environment variables** | A platform that injects values before starting a process | Simple framework integration; little application code | Values are inherited by child processes and can appear in diagnostics or logs; rotation usually requires a restart; the launch platform remains part of the secret-delivery boundary. |
| **B. Manager-supplied ephemeral files or a sidecar** | A host that supports restricted ephemeral storage or a local agent | Keeps values out of ordinary environment variables; a sidecar may handle authentication and renewal | The application still reads a local secret representation; permissions, file lifecycle, and refresh need careful design; memory-backed storage depends on the platform. |
| **C. Application retrieval through a manager adapter** | A service with a supported manager API and workload identity | One explicit retrieval boundary; no application-created secret files or secret-bearing environment variables; provider choice can live in an adapter | Requires application integration, identity bootstrap, failure handling, testing, and a provider adapter that actually works in each intended environment. |

All three can use OpenBao as the source. This decision separates the manager
choice from delivery into the application. [OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
describes these delivery options and the controls around them. OpenBao's
[authentication methods](https://openbao.org/docs/concepts/auth/) and
[PostgreSQL support](https://openbao.org/docs/secrets/databases/) provide a path
from local development to scoped workload access and, later, dynamic database
credentials. Those later features require separate implementation and testing.

## 4. Decision Outcome

**Selected approach: OpenBao as the starter's working reference.** Store
development and deployed secrets in OpenBao, authenticate each developer or
workload with appropriately scoped access, and supply the required values to
the backend at runtime. Keep live values out of the repository, project-local
dotenv files, images, and command arguments. Do not prescribe direct
application retrieval as the only acceptable delivery method. For the local
reference, use OpenBao Agent to render a private runtime file outside the
repository. Django reads and validates that file when settings load. Prefer
memory-backed storage where available and remove the file when the service
stops. Keep the delivery boundary separate from domain code. No baseline
fallback to a default password or project-local credential file is permitted.

| Environment | Identity and source | Delivery and verification |
| :--- | :--- | :--- |
| Local development | A developer signs in to OpenBao using their own identity and limited development access. | The starter documents and tests one working path that supplies its stable signing key and PostgreSQL credential. It must not require a shared static manager token. |
| Baseline CI | Disposable values generated inside each job. | Tests exercise configuration validation and missing-access behavior without OpenBao or organization secrets, including on fork PRs. Test values are never a production fallback. |
| Deployment | A workload identity is scoped to that service and environment. | An OpenBao integration supplies only its authorized values. The project configures its deployment identity and availability policy before claiming production readiness. |

The starter selects OpenBao but does not select the adopting project's hosting
platform, production identity provider, or deployment layout. An adopter may
keep OpenBao or replace it. A replacement must provide scoped identities,
auditable access, rotation and revocation, protected transport and storage,
and a tested local and deployment path. Record the change and its operational
procedure before removing the OpenBao integration. A generic interface and
test values alone do not satisfy local startup or deployment verification.

The Django signing key is a stable manager value, shared by instances of the
same environment. Do not generate a replacement on every startup. Plan
signing-key rotation using Django's
[`SECRET_KEY_FALLBACKS`](https://docs.djangoproject.com/en/6.1/ref/settings/#secret-key-fallbacks)
for a limited transition period, with access to old keys restricted and an
explicit removal date. Database credentials may initially be scoped, rotated
static values. If a provider issues short-lived credentials, the integration
must renew them and refresh connections, or restart workloads with fresh
credentials before expiry. Fetching them once at startup is insufficient.

- **Decision owner**: @austinperrin for the OpenBao reference; project
  maintainers for their deployment identity and any replacement provider.
- **Provider selection**: OpenBao for the starter's working reference. A
  project-specific replacement is permitted after review and verification.
- **Delivery selection**: Use OpenBao Agent with a restricted ephemeral file
  for the local reference. This keeps manager authentication outside Django
  and avoids a provider SDK in the backend. The application still reads a
  local representation, so file permissions, location, and cleanup matter.
- **Alternatives declined**: Project-local dotenv files and default passwords
  do not meet the managed-access goal. Environment injection is common but
  broadens exposure to child processes and diagnostics; it is not the planned
  baseline delivery path. Direct retrieval remains an option for a project
  that needs it, but adds authentication and lifecycle code to the backend.

## 5. Consequences and Trade-offs

OpenBao supplies a working reference for access control, audit, and rotation
without requiring an adopter to buy a hosted service. It also adds a runtime
and operational dependency. Required secrets must be available before Django
serves requests; if authentication, delivery, or validation fails, startup
stops with a safe diagnostic and no default credential. A running instance
may continue with an already delivered value during a brief manager outage,
subject to credential expiry and the project's documented outage policy.
There is no silent fallback to an unmanaged local secret.

Secret values remain in process memory while needed by Django or PostgreSQL.
The application must keep them out of logs, exceptions, command output, traces,
and diagnostic endpoints. Operators need manager access policies, audit
records, rotation procedures, TLS configuration, backups, recovery planning,
and availability monitoring. Self-hosting avoids a license fee but does not
remove infrastructure or maintenance costs. The starter's local setup cannot
be considered complete until a real OpenBao integration can be exercised.

Revisit the delivery method if a different mechanism better meets the
project's security and reliability needs. An adopter may replace OpenBao when
its platform, support needs, or operating costs justify the change.

## 6. Implementation and Verification

Implement this contract before claiming the backend runs locally. Test the
OpenBao Agent delivery path for local development. Keep manager-specific setup
at the runtime boundary, with
configuration validation and isolated CI test values. Document OpenBao
installation and recovery, developer authentication, secret provisioning,
access removal, and a repeatable PostgreSQL startup path. Keep the manager's
root or recovery credentials out of the application. Select the deployment
identity and hosting integration when a deployment target is known. The
[local OpenBao runbook](../runbooks/configure-openbao.md) owns the developer
procedure.

Verify successful delivery with scoped access, denied access, a missing
secret, manager outage, restart with the same signing key, and credential
rotation. If short-lived database credentials are introduced, test renewal
or connection replacement before relying on them. Confirm fork CI needs no
OpenBao access. Do not log secret values in tests or error messages. Use the
[credential-exposure procedure](../runbooks/secret-rotation.md) for incident
response, and keep operational commands in the selected provider's runbook.

## Related Documents

- [Architecture Decision Records (ADRs) index](README.md) - Decision status.
- [Architecture Decision Record (ADR) standards](../standards/architecture-decisions.md) - Decision structure and lifecycle.
- [Security policy](../../SECURITY.md) - Private reporting and exposed credentials.
- [Git ignore rules](../../.gitignore) - Version-control exclusions for local files.
- [Application baseline](0005-django-react-application-baseline.md) - PostgreSQL and service choices.
- [Identity and authorization](0006-identity-and-authorization.md) - Session-signing requirements.
