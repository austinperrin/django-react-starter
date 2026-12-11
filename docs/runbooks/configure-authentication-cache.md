# Configure the Authentication Rate-Limit Cache

[Docs](../README.md) > [Runbooks](README.md) > Configure the Authentication Cache

## Objective and Triggers

Use this procedure before running the backend with account routes enabled. The
[authentication decision](../adr/0008-account-authentication-implementation.md)
uses a shared cache for request limits. Valkey is the working self-hosted
reference; another Redis-compatible service can provide the same Django cache
contract.

## Prerequisites and Access

- A Valkey service reachable from every backend worker on a protected network.
  Use a dedicated logical database or instance for the backend cache.
- Operator access to configure TLS, access controls, memory capacity, eviction
  policy, and monitoring. A remote connection must use verified TLS.
- Read access to the backend's OpenBao record and the
  [OpenBao procedure](configure-openbao.md) for delivering runtime settings.

## Procedure

1. Configure a private Valkey endpoint. Set its memory policy to `noeviction`
   and size it so active rate-limit entries remain until their timeouts. Keep
   client access scoped to the backend. The runtime needs normal key read,
   write, and delete operations; it does not need administrative commands.
   The backend test suite calls `cache.clear()`, which requires `FLUSHDB`;
   grant that command only on an isolated development or test instance.
   Monitor memory pressure, errors, and evicted-key count. Do not share an
   eviction-prone general-purpose cache with authentication limits.
2. Store these fields in the backend's OpenBao record:

   | Field | Value |
   | :--- | :--- |
   | `cache_url` | `redis://127.0.0.1:6379/0` for a local connection, or a `rediss://` URL for a remote TLS endpoint; omit credentials |
   | `cache_username` | Optional ACL identity, if the service requires one |
   | `cache_password` | Optional ACL secret, if the service requires one |
   | `cache_ca_cert` | Optional absolute path to the trusted public CA certificate |

   Use a trusted CA for remote TLS. Do not add connection options or credentials
   to `cache_url`; the loader rejects them. Keep credential values in OpenBao, separate
   from `cache_url`. Do not put them in command arguments, logs, or tracked files.
   A Unix socket URL can also be used when the backend and cache share a host.
3. Let OpenBao Agent render a fresh private backend settings file, then start or
   restart the backend workers. From `services/backend/`, run:

   ```sh
   ../../.venv/bin/python manage.py check
   ../../.venv/bin/python manage.py test tests.test_shared_cache
   ```

   The second command checks visibility across processes and atomic cache
   insertion. It requires a reachable cache but no PostgreSQL test database.
4. Confirm all workers use the same endpoint and key namespace. Check the
   service's `noeviction` policy, available memory, and evicted-key count with
   operator tools. Record the results before publishing account routes.

## Verification and Recovery

- A successful check confirms the configured service was reachable and shared
  during the test. It does not prove capacity under production traffic; monitor
  usage and adjust the service before it fills.
- If the cache is unavailable or rejects writes, restore it before accepting
  account requests. Do not switch to a process-local cache to keep logins
  running. The PostgreSQL password-failure ceiling is separate, but losing the
  cache resets shorter request histories.
- If keys were evicted early, increase capacity, restore `noeviction`, and
  review authentication activity for the affected interval.

## Related Documents

- [Authentication implementation](../adr/0008-account-authentication-implementation.md) - Account-flow and shared-limit decision.
- [Configure OpenBao](configure-openbao.md) - Private runtime settings delivery.
- [Configure trusted proxy addresses](configure-trusted-proxies.md) - Client-address trust for account limits.
- [Backend](../../services/backend/README.md) - Dependency setup and service layout.
- [Phase 4 roadmap](../roadmap/milestone-1-django-react-starter/phase-4-identity-authorization.md) - Delivery and verification progress.
