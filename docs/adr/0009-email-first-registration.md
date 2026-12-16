# ADR-0009: Email-First Account Registration

[Docs](../README.md) > [ADR](README.md) > Email-First Account Registration

- **Status:** Accepted
- **Date:** 2026-12-12
- **Authors:** Repository maintainers
- **Decision owner:** Repository maintainers
- **Supersedes in part:** [ADR-0008](0008-account-authentication-implementation.md)

## 1. Context and Problem

A password chosen before email verification can belong to someone other than the
address owner. Registration must also avoid revealing account existence to an
unauthenticated browser and work when the recipient opens email on another device.

## 2. Decision Drivers

- Let the address owner choose the first password after opening an email link.
- Keep requests generic and constrain verification and recovery abuse.
- Preserve the identity domain's account states, roles, MFA, and session boundaries.

## 3. Considered Options

| Option | Use case | Benefits | Costs and responsibilities |
| :--- | :--- | :--- | :--- |
| Password before email verification | Session-bound signup | Existing package flow | Cross-device verification risks retaining an attacker-selected password. |
| Email-first registration | Cross-device account setup | Password is chosen by the link recipient | The identity domain owns short-lived links, lifecycle cleanup, and concurrency tests. |

## 4. Decision Outcome

Use email-first registration. An unauthenticated request supplies only an email
address and returns the same response for new and existing accounts. For a new
address, send a one-hour, single-use setup link; for an existing address, send
an account notice. Do not create a user or password until the link recipient
submits a password. Completion creates a verified user with the default role
and leaves both browsers signed out. The identity domain owns this narrow
registration path, while django-allauth continues to own sign-in, recovery,
reauthentication, and MFA as established in ADR-0008. Other decisions and
security requirements from ADR-0008 remain in force.

Require rate limits and CSRF protection, store only a hash of the setup token,
reject expired and used tokens, and serialize completion. An existing account,
including an unverified account, cannot be overwritten by registration.
Administrator-created claimable accounts receive an expiring setup link. A legacy
pending account with a password must complete fresh email verification and select
a replacement password; elevated or factor-enrolled legacy accounts require
administrator assistance. Ordinary
password recovery requires a verified address and a usable password. Remove
expired registration requests on later new-address requests. Public recovery
responses remain generic, and unknown addresses receive no reset message.

## 5. Consequences

The recipient can complete setup across browsers without inheriting a password
chosen by the requester. The application must maintain and test the registration
endpoint and its token lifecycle. Mail scanners must not complete setup merely
by opening a link. Reconsider this design if a maintained library can provide
these guarantees without weakening existing account and authorization controls.

## 6. Implementation and Verification

Verify generic responses, existing and unverified accounts, CSRF and rate limits,
password validation, expiration, reuse, concurrent completion, and independent
browser sessions on PostgreSQL. Verify reset messages and frontend navigation.
The [roadmap](../roadmap/README.md) tracks implementation and review evidence.

## Related Documents

- [ADR-0008](0008-account-authentication-implementation.md) - Earlier account authentication decision and retained controls.
- [Identity and authorization](0006-identity-and-authorization.md) - Account lifecycle and authorization boundaries.
- [Roadmap](../roadmap/README.md) - Delivery status and review.
