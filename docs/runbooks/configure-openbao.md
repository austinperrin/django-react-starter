# Configure OpenBao for Local Backend Development

[Docs](../README.md) > [Runbooks](README.md) > Configure OpenBao

## Objective and Triggers

Use this procedure when preparing local Django settings from the OpenBao
reference in [ADR-0002](../adr/0002-secret-management.md). OpenBao Agent
renders one private JSON file outside the repository. Django reads it when
settings load. The agent, not Django, authenticates to OpenBao.

## Prerequisites and Access

- An OpenBao server with persistent storage, protected network access, and a
  KV version 2 mount named `app`. Do not use OpenBao's insecure, in-memory
  development server for credentials that must survive restarts.
- OpenBao CLI and Agent installed on the developer machine. An operator must
  grant the developer identity read access only to `app/data/backend`, not a
  root token or production secrets. A token-file Agent also needs permission
  to inspect and renew its own token at `auth/token/lookup-self` and
  `auth/token/renew-self`; these permissions do not grant access to other
  records.
- For a private CA or self-signed OpenBao endpoint, its trusted public CA or
  server certificate. Keep the certificate outside the repository; do not copy
  the server's private key.
- A local PostgreSQL database and role whose credentials match the OpenBao
  record. Follow [Set Up Local PostgreSQL](setup-postgresql.md) to prepare the
  database and [backend README](../../services/backend/README.md) to install
  dependencies.

## Procedure

1. Have the OpenBao operator create the `app` KV version 2 mount and the
   `backend` record with these nonempty string fields:

   | Field | Purpose |
   | :--- | :--- |
   | `django_secret_key` | Stable signing key of at least 50 characters |
   | `postgres_db` | Local database name |
   | `postgres_user` | Local database role |
   | `postgres_password` | Matching database password |
   | `cache_url` | Shared authentication cache address, without credentials |

   For an environment that sends account mail, also provide these fields in
   the same private record. Django refuses non-debug startup without them.
   Local debug sessions may use the console mail backend until a mail service
   is configured.

   | Field | Purpose |
   | :--- | :--- |
   | `mail_host` | SMTP server name validated by TLS |
   | `mail_port` | SMTP TCP port as a JSON number |
   | `mail_security` | `starttls` or `tls` |
   | `mail_from_address` | Sender address for account messages |
   | `mail_username`, `mail_password` | Both fields when the SMTP server requires authentication |

   Add `mfa_encryption_keys` and `mfa_active_key_id` before TOTP enrollment;
   follow [Configure MFA keys](configure-mfa-keys.md) for generation and rotation.
   Add optional `cache_username` and `cache_password` fields when the cache
   requires an ACL identity. Add `cache_ca_cert` when the endpoint uses a
   private CA. Follow the
   [authentication cache procedure](configure-authentication-cache.md) for
   endpoint and TLS requirements. Create the signing key and database password
   with an approved random generator. Enter them through the manager's
   protected interface; do not put them in shell arguments, chat, issues, or
   tracked files. Give each developer
   separate development access. Keep the same signing key across backend
   restarts so existing sessions continue to validate.
2. Authenticate with your individual OpenBao identity. If OpenBao uses a
   private CA or self-signed certificate, set `BAO_CACERT` to the absolute
   path of its trusted public certificate first. For a server with the
   `userpass` method enabled, the CLI prompts for the password:

   ```bash
   export BAO_ADDR=https://YOUR_OPENBAO_HOST:8200
   bao login -no-print -method=userpass username=YOUR_USERNAME
   ```

   The CLI's default token helper stores your resulting token in
   `~/.vault-token`. Treat that file as a credential. The supplied agent
   example uses the token-file method **only for local development**. A
   deployment needs an auth method bound to its workload identity.
3. Create a fresh private runtime directory outside the repository for each
   startup. From the repository root, copy
   [`agent.hcl.example`](../../services/backend/openbao/agent.hcl.example):

   ```bash
   umask 077
   backend_secret_dir=$(mktemp -d "${TMPDIR:-/tmp}/backend-secrets.XXXXXX")
   cp services/backend/openbao/agent.hcl.example "$backend_secret_dir/agent.hcl"
   ```

   Replace the address, token-file path, and destination placeholders in the
   copied file with absolute paths. For a private CA or self-signed endpoint,
   uncomment `ca_cert` and point it to the trusted public certificate. Keep
   TLS verification enabled. Point the destination into the new private
   directory. The source template path assumes you start Agent from the
   repository root. Do not reuse a directory with an older rendered secret.
4. From the repository root, start Agent in one terminal:

   ```bash
   bao agent -config="$backend_secret_dir/agent.hcl"
   ```

   Confirm it creates `backend-secrets.json` with owner-only permissions.
   Do not print or open the rendered file to check its values. The template
   disables backup copies and fails when required OpenBao fields are missing.
5. Supply the rendered file's absolute path when starting Django; the path
   contains no secret value. After the backend dependencies are installed, run:

   ```bash
   export BACKEND_SECRETS_FILE=/ABSOLUTE/PRIVATE/DIRECTORY/backend-secrets.json
   export BACKEND_DEBUG=1
   cd services/backend
   ../../.venv/bin/python manage.py check
   ```

   Django fails startup if the file is missing, inside the repository,
   readable by other users, malformed, or missing required values. Set
   `POSTGRES_HOST` and `POSTGRES_PORT` only if the local database does not
   use the defaults `127.0.0.1` and `5432`.
   For mail delivery, use a trusted SMTP server with a certificate matching
   `mail_host`. Test registration and recovery with a controlled mailbox before
   exposing account routes. Do not place SMTP credentials in shell variables.

## Verification and Recovery

- Confirm the account has read access to `app/data/backend` and no access to
  unrelated or production records. Test an unauthorized account separately.
- Stop the backend and Agent before removing the rendered file and its private
  directory. If the file was created on persistent storage, removal does not
  guarantee forensic erasure; prefer memory-backed storage where available.
- If Agent cannot authenticate or reach OpenBao, restore access or network
  service and restart it. Do not substitute a hardcoded key or local dotenv
  file. Rotate credentials under the
  [credential-exposure procedure](secret-rotation.md) if exposure is suspected.
- Do not use the local token-file example in production. Select a workload
  identity and a matching OpenBao Agent auth method for the deployment target.

## Related Documents

- [Secret management](../adr/0002-secret-management.md) - Selected source and delivery boundary.
- [Set Up Local PostgreSQL](setup-postgresql.md) - Local database and role preparation.
- [Configure the authentication cache](configure-authentication-cache.md) - Shared limit-state setup.
- [Configure MFA keys](configure-mfa-keys.md) - TOTP key delivery and rotation.
- [Backend](../../services/backend/README.md) - Dependency installation.
- [Roadmap](../roadmap/README.md) - Backend implementation and verification status.
- [Credential exposure response](secret-rotation.md) - Rotation and recovery after exposure.
