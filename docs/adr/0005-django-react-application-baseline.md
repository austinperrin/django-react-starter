# ADR-0005: Django and React Application Baseline

[Docs](../README.md) > [ADR](README.md) > ADR-0005

* **Status**: Accepted
* **Date**: 2026-11-28
* **Authors**: @austinperrin
* **Deciders**: @austinperrin
* **Approval Date**: 2026-11-29

## 1. Context and Problem Statement

The project needs a reproducible Django REST Framework API, React/Vite
TypeScript frontend, and PostgreSQL database. Developers need one local setup
path while the backend and frontend remain independently runnable. The
[identity decision](0006-identity-and-authorization.md) owns authentication and
authorization; the [secrets decision](0002-secret-management.md) owns private
configuration and credential delivery.

## 2. Decision Drivers

- Make local and CI behavior representative of the intended database engine.
- Allow backend and frontend services to run together or on separate machines.
- Keep product data, hosting, and production routing out of the shared baseline.
- Make clean installs reproducible with committed dependency-resolution files.
- Avoid adding a deployment provider or cross-origin requirement to local setup.
- Select current stable runtime and package lines that the selected toolchain
  supports together before implementation.

## 3. Considered Options

### Repository and Service Boundaries

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. `services/backend/` and `services/frontend/`** | One repository that may gain more services | Separate code, dependencies, tests, and runtime configuration without moving these services later | Two development processes; integration and production routing need coordination |
| **B. Root `backend/` and `frontend/`** | A small repository with two long-lived applications | Short paths | Additional services and shared components expand the root; later moves change tooling paths |
| **C. Build React into Django's static output** | One deployment unit | One server-facing application | Couples frontend releases and packaging to the backend |

### Development and CI Database

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. PostgreSQL in local development and CI** | A project expecting PostgreSQL in deployed environments | Migrations, queries, and authorization tests use the same database family throughout development | Requires a database service, a driver, and local credential setup |
| **B. SQLite locally, PostgreSQL later** | A small application that values zero database setup | Fast first run | Database differences appear later; migration and query behavior need a second test path |

[Django recommends](https://docs.djangoproject.com/en/6.1/topics/install/)
developing with the intended production database for substantial applications.
The project's PostgreSQL baseline makes Option A the selected choice.

### Browser-to-API Boundary

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. Same public origin with an `/api/` route** | Browser sessions and independently running services behind a gateway | Local Vite proxy can mirror the path; avoids cross-origin browser configuration in the baseline | A deployed project must configure its routing and secure-cookie settings |
| **B. Separate browser and API origins** | A deployment that requires distinct public domains | Independent public endpoints | Needs an approved cross-origin and authentication design before use |

The [Vite development proxy](https://vite.dev/config/server-options#server-proxy)
can forward `/api/` locally. The proxy does not specify how a project must host
either service in production.

### Dependency Resolution

| Option | Use case | Pros | Cons and responsibilities |
| :--- | :--- | :--- | :--- |
| **A. One Python project and one Node package per service, each with a committed lockfile** | Independently runnable backend and frontend | Clean installs and service-local updates | Requires choosing and maintaining one resolver for each ecosystem |
| **B. Shared workspace tooling from the outset** | Several applications with shared packages | Centralized commands and dependency coordination | Adds a workspace layer before there is concrete shared code |

### Runtime and Package-Manager Baseline

| Component | Selected line | Reason and source |
| :--- | :--- | :--- |
| Python | 3.14 | [Django 6.1 supports Python 3.14](https://docs.djangoproject.com/en/6.1/releases/6.1/#python-compatibility). Python 3.15 is stable but recently released; use the established supported line until the full backend dependency set is verified on 3.15. |
| Django | 6.1 | [Django 6.1 is the latest official release](https://www.djangoproject.com/download/) and receives extended support through December 2027. Review the next supported line before that window ends. |
| Django REST Framework | 3.18 | The [3.18 series](https://www.django-rest-framework.org/community/release-notes/#318x-series) supports Django 6.1 and includes security fixes; use its latest patch and verify this combination with the backend. |
| PostgreSQL | 18 | [PostgreSQL 18 remains supported through November 2030](https://www.postgresql.org/support/versioning/); PostgreSQL 19 was released only in November 2026. |
| Node.js | 26 LTS | [Node 26 is an LTS release](https://nodejs.org/en/about/previous-releases). |
| React | 19 | [React 19 is the current stable major](https://react.dev/versions). |
| Vite | 8 | [Vite 8 is stable](https://vite.dev/blog/announcing-vite8) and supports the selected Node line. |
| TypeScript | 6 | [TypeScript 7 is stable](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/), but [typescript-eslint currently supports TypeScript below 6.1](https://typescript-eslint.io/users/dependency-versions/). Use the latest TypeScript 6 patch until the lint toolchain supports 7. |

The alternative Django 5.2 LTS line has a longer support window, but this
baseline uses the current stable Django 6.1 line. The shorter window
requires a planned upgrade before extended support ends in December 2027.

| Package-manager option | Benefit | Cost or reason not selected |
| :--- | :--- | :--- |
| **Python: `uv`** | One tool manages the project environment and cross-platform lockfile | Adds a separate tool prerequisite and version to maintain. |
| **Python: pip with compiled requirements** | Familiar Python workflow and supported Dependabot updates | Needs another resolver step and more dependency files for a locked application. |
| **Frontend: npm** | Comes with Node and supports locked CI installs | Installs can be slower than alternative managers for large workspaces. |
| **Frontend: pnpm** | Efficient installs and strong workspace features | Adds another tool; [some pnpm 12 lockfiles are not detected by GitHub's dependency graph](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories#pnpm). |

Use `uv` for the backend Python project and commit `uv.lock`. Use `npm` for the
frontend package and commit `package-lock.json`.
Use `uv sync --locked` and `npm ci` for reproducible installs. The choice adds
one explicit Python tool prerequisite; npm arrives with Node. [uv documents
its project lockfile](https://docs.astral.sh/uv/guides/projects/), and [npm
documents frozen installs](https://docs.npmjs.com/cli/commands/npm-ci/).
[GitHub Dependabot supports](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories)
both `uv` and `npm` ecosystems. Register the two service paths in dependency
update configuration after their manifests exist; the
[roadmap](../roadmap/README.md) tracks the integration work.

Use the latest supported patch releases when creating manifests and lockfiles,
then verify the whole stack together. This table selects major or minor
baseline lines where their required framework and tooling support overlaps;
it does not claim a dependency combination has been installed or tested yet.
Revisit a line if the clean install or integration checks find an incompatibility
or a newer line gains full support before this baseline is released.

## 4. Decision Outcome

**Selected approach.** The baseline uses `services/backend/` and
`services/frontend/`, PostgreSQL for local development and CI, and a same-origin
`/api/` browser path with a Vite proxy for local work. Each service has its own
build and runtime configuration. The project chooses production routing and
hosting when it deploys.

Record exact versions in manifests and lockfiles, then verify clean installs
and application checks during implementation. Acceptance of these boundaries
does not claim the application or its dependencies are installed yet.

## 5. Consequences and Trade-offs

- **Expected benefits:** Production-relevant database tests and service boundaries
  that can support one-host or separate-host operation.
- **Accepted costs:** PostgreSQL setup, two runtimes, two dependency
  update paths, a Django upgrade before December 2027, and deployment routing
  work for each project.
- **Reconsideration triggers:** A new runtime support window, incompatible
  packages, or a proven need for a different public API boundary.

## 6. Implementation and Verification

Implement the backend, frontend, and integrated checks in the order tracked by
the [roadmap](../roadmap/README.md).
Verify clean PostgreSQL migrations, locked installs, local API access, and
independent service starts. Track implementation evidence in the corresponding
roadmap phases.

## Related Documents

- [Architecture Decision Records (ADRs) index](README.md) - Decision status.
- [Identity and authorization](0006-identity-and-authorization.md) - User and access design.
- [Secret management](0002-secret-management.md) - Private configuration choices.
- [Dependency management](../standards/dependencies.md) - Package selection and updates.
