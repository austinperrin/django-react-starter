# Operational Runbooks

[Docs](../README.md) > Runbooks

Runbooks describe how to carry out maintenance and operational tasks. Each
procedure identifies its trigger, required access, execution steps, verification,
and recovery actions. Link to the owning standard for policy and conventions.

## Index

| Runbook | When to use it |
| :--- | :--- |
| [Runbook template](template.md) | Create a procedure for a repeatable task |
| [Initialize a project repository](initialize-repository.md) | Turn this starter into a new project repository |
| [Run the application locally](local-development.md) | Start the services and locate local account mail |
| [Configure GitHub repository settings](configure-github.md) | Activate and verify GitHub controls for a repository |
| [Configure OpenBao for local backend development](configure-openbao.md) | Supply Django settings through a private Agent-rendered file |
| [Set up local PostgreSQL](setup-postgresql.md) | Create a local database and run backend migrations and tests |
| [Configure the authentication cache](configure-authentication-cache.md) | Share account request limits across backend workers |
| [Configure trusted proxy addresses](configure-trusted-proxies.md) | Resolve client addresses for account limits behind a gateway |
| [Configure and rotate MFA encryption keys](configure-mfa-keys.md) | Deliver and rotate TOTP encryption keys |
| [Recover an account after total MFA loss](recover-mfa-access.md) | Verify identity independently and issue limited operator recovery codes |
| [Issue triage](issue-triage.md) | Review incoming requests and reassess open work |
| [Dependency maintenance](dependency-maintenance.md) | Review automated and manual dependency updates |
| [Release process](release-process.md) | Verify and publish a reviewed repository version |
| [Credential exposure response](secret-rotation.md) | Contain an exposure, restore access, and verify remediation |

## Authoring and Maintenance

Start with the template and follow the
[documentation standard](../standards/documentation.md). Register the procedure
here and link it from the standard or implementation it supports.

Describe commands and expected results for tools already available to the
operator. State required permissions without requesting credentials in issues
or logs. Include recovery actions appropriate to the operation; do not imply
that every action can be undone. Verify the procedure when its dependencies change.
