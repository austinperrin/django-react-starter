# Configure Trusted Proxy Addresses

[Docs](../README.md) > [Runbooks](README.md) > Configure Trusted Proxies

## Objective and Triggers

Use this procedure when a reverse proxy or load balancer sits between clients
and the backend. The [authentication decision](../adr/0008-account-authentication-implementation.md)
uses client addresses for account request limits. The backend trusts only its
direct peer by default. A forwarding header from a direct client does not change
the address used for those limits.

## Prerequisites and Access

- Know the exact IP addresses from which trusted proxies connect to Django.
- Configure each proxy to append its verified direct peer to
  `X-Forwarded-For`, or to replace an incoming header with that address.
- Restrict direct network access to the backend when it is deployed behind a
  proxy. Keep the proxy-to-backend connection inside the protected network.

## Procedure

1. Set `BACKEND_TRUSTED_PROXY_IPS` to a comma-separated list of the proxies'
   exact IPv4 or IPv6 addresses in the backend process environment. Do not use
   a subnet or include client addresses. Leave it unset for direct connections.
   The setting contains addresses, not credentials. The identity adapter owns
   address resolution; do not also set django-allauth proxy trust settings.
2. Start the backend. An invalid address in the setting stops startup. For a
   configured proxy, the account adapter scans the forwarded chain from right
   to left and selects the nearest address outside that trusted list. It ignores
   forwarding headers when the direct peer is not trusted. A trusted proxy
   without a usable client address causes account requests to be denied.
3. From `services/backend/`, run the focused address checks:

   ```sh
   ../../.venv/bin/python manage.py test apps.identity.tests.test_client_address
   ```

   Check the gateway's actual header behavior before publishing account routes.
   This test covers direct clients, forged prefixes, multiple trusted proxies,
   and missing or invalid addresses; it does not configure the gateway.

## Verification and Recovery

- Confirm two different clients produce different limit addresses and a forged
  forwarded prefix cannot change either one. Review proxy access logs without
  logging credentials or full authentication payloads.
- If requests from a proxy are denied, check its current egress IP and the
  forwarded header. Correct the proxy or the exact-address list before
  accepting account traffic. Do not broadly trust the private network.
- Review this setting whenever a proxy is added, removed, or given a new IP.
  Keep TLS termination, request scheme, and allowed-host configuration aligned
  with the deployment; this setting governs client addresses only.

## Related Documents

- [Authentication implementation](../adr/0008-account-authentication-implementation.md) - Client-address and rate-limit decision.
- [Configure the authentication cache](configure-authentication-cache.md) - Shared request-limit storage.
- [Backend](../../services/backend/README.md) - Backend runtime setup.
- [Phase 4 roadmap](../roadmap/milestone-1-django-react-starter/phase-4-identity-authorization.md) - Delivery and verification progress.
