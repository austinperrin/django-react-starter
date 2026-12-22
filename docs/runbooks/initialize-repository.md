# Initialize a Project Repository

[Docs](../README.md) > [Runbooks](README.md) > Initialize a Project Repository

## Objective and Triggers

Use this procedure when starting a new project from this Django and React starter.
It establishes the new repository's identity, reporting contacts, ownership, local
checks, and setup evidence. To improve the starter itself, use the
[contribution guide](../../CONTRIBUTING.md) instead.

This procedure is for initial setup. Keep the [roadmap](../roadmap/README.md),
standards, decision records, and maintenance runbooks as the project's working
documentation after setup.

## Prerequisites and Access

- Choose the new repository's name, owner, visibility, and default branch. Have
  permission to create it and configure its settings.
- Identify a maintainer, a private security-reporting contact, and a conduct-reporting
  contact. Confirm both contacts are monitored before publishing them.
- Use Git and a clean copy of the starter's reviewed default branch. Decide
  whether to start with a new history or retain the starter's Git history.
- Review the [repository ownership standard](../standards/ownership.md) and the
  [repository settings checklist](../architecture/repository-settings.md). Access
  to GitHub settings and review-owner accounts is needed for their activation.

## Procedure

### Create the New Repository

1. Choose one of the following repository creation paths. For a new history,
   select **Use this template > Create a new repository**. Enter the new owner, name,
   description, and visibility. Copy the default branch only. Clone the new
   repository and confirm `git remote -v` points to it. GitHub's
   [template instructions](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-repository-from-a-template)
   describe the current interface and how template history differs from a fork.
2. Alternatively, to retain the starter's history, clone its reviewed default
   branch and create an empty destination repository. Change the clone's `origin`
   URL to the destination before pushing. Replace `PROJECT_DIRECTORY`, `OWNER`,
   and `REPOSITORY` in these commands with the new project's values:

   ```bash
   git clone https://github.com/austinperrin/django-react-starter.git PROJECT_DIRECTORY
   cd PROJECT_DIRECTORY
   git remote set-url origin https://github.com/OWNER/REPOSITORY.git
   git remote -v
   ```

   Confirm that `origin` names the new repository. Push the checked-out default
   branch to establish the destination's base branch before creating the setup
   branch:

   ```bash
   git push -u origin HEAD
   ```

   A normal clone carries the source commits; do not mirror-push source branches
   or tags into a new project without reviewing them.
3. Confirm the working tree is clean with `git status --short`. Create a topic
   branch for initialization changes under the [Git workflow](../standards/git-workflow.md).

### Set Identity and Reporting Contacts

4. Replace the title, description, and starter-specific introduction in the
   [root README](../../README.md) with the project's purpose and first steps.
   Keep useful paths to documentation, contribution, security, and the roadmap.
5. Preview the one-time replacement of the source repository links and reporting
   contacts. Replace the uppercase placeholders with the project's GitHub path
   and monitored addresses:

   ```bash
   python3 scripts/dev/initialize-project.py configure \
     --repository OWNER/REPOSITORY \
     --security-email SECURITY_EMAIL \
     --conduct-email CONDUCT_EMAIL
   ```

   Review every listed file. Repeat the command with `--apply` to update the
   issue chooser URL in `.github/` and the addresses in [SECURITY.md](../../SECURITY.md)
   and [CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md). The helper refuses to run
   while `origin` points to the source starter instead of the new project's
   repository. To keep the existing reporting address from either policy file, add
   `--retain-source-contact` to both the preview and `--apply` commands. Confirm
   that the address will receive reports for the new project.
   The apply step checks repository links and documentation; create any new
   documents referenced by your README before applying it. If a contact changes
   after this one-time replacement, update the corresponding policy directly.
6. Open the issue-form and pull-request-template links in the new repository and
   confirm they resolve there. Those Markdown links are repository-relative;
   the issue chooser URL is updated by the helper. Review the security policy's
   supported-version and response-time statements against actual maintenance
   commitments. Keep the
   Contributor Covenant attribution and existing copyright notices intact.
7. Assign real users or teams in [`.github/CODEOWNERS`](../../.github/CODEOWNERS).
   Confirm their access, then activate only the mappings the project needs. The
   commented examples do not request reviews; remove or update the pending-setup
   comments when the mapping is ready. Use the
   [ownership standard](../standards/ownership.md#codeowners) for precedence and
   verification.

### Review Application Identity and Access

8. Set the browser title in [`services/frontend/index.html`](../../services/frontend/index.html)
   and review the account screens and
   [account email templates](../../services/backend/apps/identity/templates/identity/email/)
   for the project's language and support process. Configure the mail sender and
   delivery settings for the intended environment using the
   [OpenBao procedure](configure-openbao.md); do not add credentials to tracked files.
9. Decide how to provision roles for the application. The optional `seed_identity`
   command provides four permission-free examples; projects can customize the
   [role seed](../../services/backend/apps/identity/seeds/roles.py) or use their
   own setup process. Review role names, permissions, and MFA policies. The System
   Administrator example role does not itself confer superuser status. After
   migrating the database during local setup, provision exactly one default role
   before creating accounts. See [Example Roles](../../services/backend/README.md#example-roles)
   for details.

### Review Architecture Decisions

10. Review the working OpenBao integration in
   [ADR-0002](../adr/0002-secret-management.md) and follow the
   [local OpenBao runbook](configure-openbao.md). Keep it if it meets the
   project's needs. If you replace it, record the manager, runtime delivery,
   access controls, and operational procedure in a project decision and verify
   the new local and deployment paths. Review
   [ADR-0004](../adr/0004-release-versioning.md) when
   the project has release requirements; its outcome remains Proposed. Update
   that ADR and its index when the decision is approved. Do not add sample
   secret files merely to complete setup.
11. Review retained decision records for applicability and assign responsibility
   for future decisions to the project's maintainers. Preserve the original
   authorship and approval history; record any changed decisions using the
   [ADR standards](../standards/architecture-decisions.md).

### Prepare the Project Roadmap

12. Review the [roadmap](../roadmap/README.md). Milestones 0 and 1 are complete;
    you do not need to repeat their work. Cleanup records them as the project's
    baseline, with the cleanup date as their actual dates. Plan new work as
    Milestone 2 using the [roadmap delivery rules](../roadmap/README.md#delivery-rules).

### Verify and Complete Repository Setup

13. Run [local developer setup](../../scripts/README.md) in the new checkout to
    enable the commit hook, then run the local repository suite:

    ```bash
    ./scripts/dev/setup.sh
    ./scripts/ci/test.sh
    ```

    Follow the [local development procedure](local-development.md) to configure
    the services, migrate the database, provision roles, and start both applications.
    The procedure uses the example role seed; use your chosen provisioning process
    instead if you are not using those examples.
    Verify the account and authorization flows relevant to the project. Then run
    the [combined project checks](../architecture/repository-checks.md#combined-project-checks)
    for the repository, backend, and frontend; review the prerequisites and
    shared-cache test limitations in that reference.

14. Commit and push the setup changes on the topic branch, then open a draft
    initialization PR. Use it to observe hosted checks. For GitHub, follow the
    [GitHub configuration runbook](configure-github.md), which applies the
    [repository settings checklist](../architecture/repository-settings.md).
    Verify workflow permissions, review owners, merge rules, and private reporting.
    Record this repository's checks and settings in the initialization PR. A
    copied workflow file does not activate branch protection.

    Dependabot may open separate dependency-update PRs after the copied
    configuration becomes active. Review their release notes, compatibility,
    lockfile changes, and checks using the
    [dependency maintenance runbook](dependency-maintenance.md). Passing checks
    do not by themselves establish compatibility; defer or close updates that
    need further work. Coordinate accepted updates with the initialization PR,
    refresh affected branches when the base changes, and rerun their checks.
    Record unresolved updates as project follow-ups; setup does not require
    merging every proposed update.
15. After the setup and settings are verified, preview the one-time cleanup and
    roadmap conversion:

    ```bash
    python3 scripts/dev/initialize-project.py finish
    ```

    If either policy file still uses its original reporting address, add
    `--retain-source-contact` to this preview and the `--apply` command. Review
    the exact updates and removals, then repeat with `--apply`. This removes
    the one-time runbook and helper, its tests, the starter-only verification
    record, and the detailed Milestone 1 planning pages. It updates
    incoming links, retains Milestone 0, and creates a completed Milestone 1 record.
    The helper checks that the copied starter milestone and its phases are complete;
    their work is already done in the starter. Make project changes before or after
    initialization as needed. Wait until after cleanup to edit roadmap files that
    the helper replaces or removes. The helper refuses uncommitted changes to those
    roadmap files and other removal candidates, and stops if it finds unexpected
    incoming links. It rolls back its changes if documentation checks fail.
16. Review the final diff and search retained documentation, application text,
    and project configuration for source-only identity, obsolete phase references,
    and source-repository links. Review the repository description and other
    hosted metadata too. Update references that no longer describe the project;
    preserve license notices, historical authorship, and attribution. Run local
    checks and push the cleanup commit to the draft PR. Record the selected history path,
    contacts, links, local and hosted results, settings, and remaining
    follow-ups. After the updated hosted checks
    pass, complete review and merge under the
    [Git workflow](../standards/git-workflow.md).

## Verification and Evidence

Review the final diff and confirm that the README describes this project, the
reporting contacts are monitored, GitHub forms point to the new repository, and
CODEOWNERS names eligible reviewers. Search the active identity files for old
repository URLs and placeholder owners; inspect any matches before merging:

```bash
git grep -n -E 'austinperrin/(base|scaffolding|django-react-starter)|@your-maintainer|@your-org' \
  -- README.md SECURITY.md CODE_OF_CONDUCT.md .github
```

Check the addresses in [SECURITY.md](../../SECURITY.md) and
[CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md) directly. Keep an original address
only when you explicitly selected it during setup and confirmed it is monitored
for this project.

Run `./scripts/ci/check-links.sh` and `./scripts/ci/check-docs.sh` after editing
navigation and after final cleanup. Record hosted CI and settings verification for
the new repository in the initialization PR or a linked setup record. Historical
source-repository results do not replace these checks.

## Recovery and Escalation

If a contact is unavailable or a link points to the source repository, correct
it before publishing the new repository's issue forms or security policy. If
settings differ from the checklist, record the gap and responsible maintainer;
do not claim the control is active. Reverse unmerged setup changes on the topic
branch and rerun the checks. A published reporting address or exposed credential
may require the
[credential-exposure procedure](secret-rotation.md), not only a Git revert.

## Related Documents

- [GitHub configuration runbook](configure-github.md) - Platform setup and live verification.
- [Repository ownership](../standards/ownership.md) - Maintainer and review-owner responsibilities.
- [Repository roadmap](../roadmap/README.md) - Baseline history and project milestones.
- [Documentation standards](../standards/documentation.md) - Project documentation and navigation.
