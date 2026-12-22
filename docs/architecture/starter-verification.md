# Starter Repository Verification

[Docs](../README.md) > [Architecture](README.md) > Starter Repository Verification

This record captures evidence for `austinperrin/django-react-starter`. The
[repository settings checklist](repository-settings.md) owns the
required controls. A project copied from this starter must verify its own
settings and checks; the [initialization runbook](../runbooks/initialize-repository.md)
removes this source-repository record during project setup.

## Target and Review Policy

The repository is a public GitHub template with `main` as its default branch.
The active [Main branch review and checks ruleset](https://github.com/austinperrin/django-react-starter/rules/27813952)
targets `main` and has no bypass actors. On 2026-12-18, the GitHub API showed
that it required pull requests, resolved review conversations, an up-to-date
branch, and all five checks in the
[settings checklist](repository-settings.md#required-pull-request-checks),
with GitHub Actions selected as their source. It also blocked deletion and force
pushes and allowed squash merges only. The required approval count is zero for
this single-maintainer repository; CODEOWNERS has no active mappings.

The same settings review showed that repository merge settings allow squash
merging only, use the pull request title for the squash commit, and delete merged
branches. These are configuration observations, not a new test of every blocked
merge or review scenario.

## Observed Results

| Area | Evidence |
| :--- | :--- |
| Pull request checks | [PR #1](https://github.com/austinperrin/django-react-starter/pull/1) passed the Linux and macOS repository jobs and the Linux external-check job in its [final repository-check run](https://github.com/austinperrin/django-react-starter/actions/runs/44956401057). The [title-check run](https://github.com/austinperrin/django-react-starter/actions/runs/44957014193) passed. |
| Starter identity pull request | [PR #2](https://github.com/austinperrin/django-react-starter/pull/2) passed the Linux, macOS, and external jobs in its [repository-check run](https://github.com/austinperrin/django-react-starter/actions/runs/45084702799) and the [title check](https://github.com/austinperrin/django-react-starter/actions/runs/45084702793) before merging on 2026-11-24. |
| Default branch | The [main-branch run](https://github.com/austinperrin/django-react-starter/actions/runs/44957376618) passed all three repository-check jobs after PR #1 merged. Each job's checkout-cleanliness step passed. |
| Post-merge main checks | In the [2026-11-24 push run](https://github.com/austinperrin/django-react-starter/actions/runs/45409548188), the Linux repository and external jobs passed, but the macOS job was cancelled before its steps began, so the run concluded as failed. A [2026-11-28 manual run](https://github.com/austinperrin/django-react-starter/actions/runs/46156627712) on the same `main` commit passed all three jobs, including macOS. This verifies the commit's checks but does not explain the earlier cancellation. |
| Invalid pull request title | An [invalid title failed](https://github.com/austinperrin/django-react-starter/actions/runs/44956834828); restoring the valid title [passed](https://github.com/austinperrin/django-react-starter/actions/runs/44956864850). PR #1 recorded that the invalid title blocked merging. |
| Credential scan | A [manual default-branch run](https://github.com/austinperrin/django-react-starter/actions/runs/44956917682) passed full-history checkout, scanner installation, redacted scanning, and checkout cleanliness. |
| Scheduled scan | The first [scheduled run](https://github.com/austinperrin/django-react-starter/actions/runs/45199219046) passed on 2026-11-23, including full-history checkout, scanner installation, redacted scanning, and checkout cleanliness. |
| Dependabot | The [initial GitHub Actions update job](https://github.com/austinperrin/django-react-starter/actions/runs/44926616855) succeeded. The frontend updates in [PR #22](https://github.com/austinperrin/django-react-starter/pull/22) and [PR #23](https://github.com/austinperrin/django-react-starter/pull/23) were merged, and all five required checks passed on their final heads. |
| External fork | The work-account draft [PR #34](https://github.com/austinperrin/django-react-starter/pull/34) used an empty commit and disabled maintainer edits. GitHub held its four workflows for maintainer approval; after approval, all five required checks passed. |

The [PR #1 review record](https://github.com/austinperrin/django-react-starter/pull/1)
also reports read-only default workflow tokens, an action allowlist requiring
full SHA pins, enabled Dependabot alerts and security updates, and a monitored
email fallback for private security reports. Those settings were recorded during
that review; the connected GitHub API did not expose their current settings for
an independent recheck on 2026-11-22.

## Remaining Verification

The external-fork check used an empty commit and did not test changes to forked
code or an independent human review. The draft PR was not merged. Projects must
verify their own review requirements and repository settings.

## Related Documents

- [Repository settings and verification](repository-settings.md) - Required controls and evidence.
- [CI workflows and enforcement](ci-cd.md) - Jobs and activation boundaries.
- [Phase 1 starter identity](../roadmap/milestone-1-django-react-starter/phase-1-starter-identity.md) - Current project progress.
- [GitHub configuration runbook](../runbooks/configure-github.md) - Live setup and review procedure.
