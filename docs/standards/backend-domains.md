# Backend Domain Boundaries

[Docs](../README.md) > [Standards](README.md) > Backend Domain Boundaries

Use a Django app under `services/backend/apps/` for each domain with a clear
owner and set of behaviors. The [application baseline](../adr/0005-django-react-application-baseline.md)
defines the backend service boundary; the
[identity decision](../adr/0006-identity-and-authorization.md) defines the
first domain's account and authorization responsibilities.

## Ownership

- Give each model, migration, and business rule one owning app. Put operations
  that change a domain's state in that app.
- Keep `config/` for Django settings, routing, and runtime integration. It does
  not own product models or business rules.
- Keep identity responsible for accounts, authentication, account lifecycle,
  and access grants. Other apps reference an account through
  `settings.AUTH_USER_MODEL` or its stable key; they own their own domain data.
- Keep service-level operational endpoints in `apps/system/`, separate from
  product domains and their client-facing API contracts.
- Add a shared `common` app only for a proven cross-domain primitive with a
  clear owner. Do not use it as a default home for uncertain behavior.

## App Layout

Start with the files needed for the current behavior. Use these locations as a
domain grows:

| Location | Responsibility |
| :--- | :--- |
| `apps.py` | Django app registration and limited startup integration |
| `models/` | Persistent domain state, model managers, and invariants; export models from `models/__init__.py` for Django discovery |
| `services/` | Multi-step domain operations and transaction boundaries |
| `api/` | HTTP routes, serializers, views, and request authorization when an API is introduced; add versioned directories if the API contract needs them |
| `management/commands/` | Explicit maintenance or bootstrap commands owned by the domain |
| `migrations/` | Schema changes for models owned by the app |
| `tests/` | Domain behavior and API checks; keep backend-wide integration checks in `services/backend/tests/` |

An app need not contain every directory. Add a package when it has a concrete
responsibility; keep related code together instead of creating an app for every
model or endpoint.

Keep a model's manager beside that model while their behavior is easy to follow
together. The separate `management/commands/` package is where Django discovers
CLI commands.

## When an App Grows

- Add a focused file within `models/` when a new model has its own behavior.
  Keep its manager in the same file unless the manager becomes substantial or
  serves several models; then extract it to a named module under `managers/`.
- Add `services/` when a use case coordinates several models, transactions, or
  external systems. Keep domain rules there rather than spreading them across
  views or management commands.
- Add `api/` when the domain exposes HTTP behavior. Keep request validation and
  transport code there; call the domain's services for state changes. Introduce
  an API version directory when a versioned contract is needed.
- Add a new app when the behavior has independent state, rules, and ownership.
  Keep related models in the existing app when they share one lifecycle.
- Extract a deployable service only when independent operation justifies the
  data and runtime boundary. Record that decision before moving an app.

Split by responsibility rather than file length or a fixed model count. Update
app-local tests and documentation with each split so public imports and
ownership remain clear.

## Cross-Domain Changes

- Reference another app's model with a Django model reference or a stable key
  when ownership and lifecycle are clear. Use `settings.AUTH_USER_MODEL` for
  account relationships.
- Put rules for a domain's state in its own app. Call an explicit service or API
  boundary for behavior owned by another domain rather than updating its data
  from unrelated code.
- Review dependency direction before adding a cross-app import or foreign key.
  Avoid circular dependencies and duplicate copies of another app's data.
- Keep migrations in the owning app. Review an app-label or model move as a
  schema migration, since its database tables and migration references persist.

These boundaries support a modular backend within one service. Splitting an app
into another deployable service requires a separate operational and data-ownership
decision when a project needs it.

## Related Documents

- [Standards index](README.md) - Repository conventions.
- [Application baseline](../adr/0005-django-react-application-baseline.md) - Service and database boundaries.
- [Identity and authorization](../adr/0006-identity-and-authorization.md) - The first backend domain.
- [Backend](../../services/backend/README.md) - Current service layout and setup.
