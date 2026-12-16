# Configure and Rotate MFA Encryption Keys

[Docs](../README.md) > [Runbooks](README.md) > Configure MFA Keys

## Objective and Triggers

Use this procedure before enabling TOTP enrollment and when rotating the key
that encrypts stored TOTP seeds. The
[account security decision](../adr/0007-high-assurance-account-security.md)
requires a distinct key supplied through the approved secret boundary. The
identity domain stores key identifiers with ciphertext so older seeds remain
readable during rotation. Recovery codes are stored as hashes and do not use
this key.

## Prerequisites and Access

- Access to the backend's protected OpenBao record, Agent delivery, and the
  [OpenBao procedure](configure-openbao.md).
- A cryptographically random 32-byte key, encoded with standard Base64. Keep
  the generated value out of tracked files, chat, command arguments, and logs.
- A current database backup and a maintenance window before changing the key for existing
  TOTP authenticators. Retain keys needed to read any restorable backup.

## Procedure

1. Add `mfa_encryption_keys` as an object in the backend's OpenBao record. Use a
   short lowercase key identifier such as `v1` and a Base64-encoded 32-byte
   value. Set `mfa_active_key_id` to that identifier. Use a key distinct from
   Django's signing key. The fields can remain absent until factor enrollment
   is enabled; encryption then fails closed.
2. Let OpenBao Agent render a fresh private runtime file and restart every
   backend worker. From `services/backend/`, check the delivered key without
   displaying it:

   ```sh
   ../../.venv/bin/python manage.py shell -c 'from apps.identity.mfa_adapter import MFAAdapter; a = MFAAdapter(); value = a.encrypt("temporary-test-seed"); print(a.decrypt(value) == "temporary-test-seed")'
   ```

   The command should print `True`. It does not create a database record.
3. To rotate, first add the new key to the object while leaving the old key
   active. Render and restart all workers so each can decrypt either version.
   Then change `mfa_active_key_id` to the new identifier, render, and restart
   all workers again. From `services/backend/`, run:

   ```sh
   ../../.venv/bin/python manage.py rewrap_totp_secrets
   ```

   Run the command again; it should report zero changed seeds. It uses small
   batches and can resume if interrupted. It prints counts, never seed values.
4. Keep old keys until every TOTP row uses the new key and backups containing
   older ciphertext have expired or been replaced. Remove a retired key from
   OpenBao only after a restore would no longer need it.

## Verification and Recovery

- Test a TOTP sign-in using an already enrolled account after each rotation
  stage. Before publishing factor routes, verify the complete authentication
  journeys and failure limits for the deployment.
- If decryption fails, restore the missing key in OpenBao and render the
  backend settings again. Do not let password reset or email access remove an
  enrolled factor. Investigate corrupt rows without logging ciphertext or keys.
- If the command stops partway through, keep both old and new keys available and
  rerun the command. Do not remove the old key while any row or backup needs it.

## Related Documents

- [Account security and MFA baseline](../adr/0007-high-assurance-account-security.md) - Factor storage and recovery requirements.
- [Authentication implementation](../adr/0008-account-authentication-implementation.md) - Selected MFA integration.
- [Configure OpenBao](configure-openbao.md) - Private runtime settings delivery.
- [Backend](../../services/backend/README.md) - Service setup.
- [Phase 4 roadmap](../roadmap/milestone-1-django-react-starter/phase-4-identity-authorization.md) - Delivery and verification progress.
