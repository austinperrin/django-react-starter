# Repository Standards

[Docs](../README.md) > Standards

This directory contains the canonical conventions for maintaining the repository.
Add standards to this index when they are introduced.

## Index

| Standard | Scope |
| :--- | :--- |
| [Git workflow and commit conventions](git-workflow.md) | Branching, commit messages, pull requests, and merge policy |
| [Repository ownership](ownership.md) | Maintainer responsibilities, review ownership, and CODEOWNERS setup |
| [Issue triage](issue-triage.md) | Request assessment, label conventions, and prioritization |
| [Dependency management](dependencies.md) | Dependency evaluation, version resolution, and update review |
| [Backend domain boundaries](backend-domains.md) | Django app ownership, layout, and cross-domain changes |
| [Documentation](documentation.md) | Ownership, navigation, writing, and formatting |
| [Architecture Decision Records (ADRs)](architecture-decisions.md) | Record structure, numbering, review, and status lifecycle |

## External Platform Guidance

When adding or changing repository platform features, follow the provider's
current official requirements and applicable recommendations. Link the relevant
documentation from the owning standard, explain departures from recommendations,
and verify required configuration and settings. GitHub is the current default
implementation; a project may use another provider.

## Related Documents

- [Documentation hub](../README.md) - Documentation categories.
- [Architecture Decision Records (ADRs)](../adr/README.md) - Context and rationale for repository decisions.
