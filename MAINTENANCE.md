# Profile maintenance

## Install safely (first-time)

1. Clone the existing profile repository, not a fresh repository: `git clone https://github.com/sylvester2703/sylvester2703.git`.
2. Create a review branch (`git switch -c profile-refresh`). Copy README.md, PROJECTS.md, assets, scripts, tests, .gitignore and .github/workflows from this package into the clone. Do not copy AUDIT.md, TESTING.md or README.original.md into the public repo unless you explicitly want them public.
3. Run `python -m unittest discover -s tests -v` and `python scripts/validate_profile.py`.
4. Review `git diff`, commit and push the branch only when ready; open a pull request to main. The original README remains in Git history. No force push is needed.
5. After merging, visit Actions > Refresh public profile > Run workflow. Confirm it succeeds and the generated assets render. Actions must be enabled; repository policy must permit the scoped workflow's contents:write permission. If default-branch protection disallows bot pushes, preserve protection and use a reviewed pull request or run generation locally.
6. On the profile click Customize your pins, select the six suggested repositories in AUDIT.md and arrange in that order.

## What updates

The refresh workflow runs twice a week (Monday and Thursday, 02:23 UTC / 07:53 IST) or manually. It combines repository index, recent public events, repository totals, calendar and snake generation to minimize workflows and requests. All generated output is committed only when content changes, using the GitHub Actions bot identity. The profile repo itself is excluded from latest activity, so automation does not promote itself.

The generator uses public REST repository/event endpoints with pagination and the GitHub GraphQL contribution calendar. It requires GITHUB_TOKEN for GraphQL; the workflow supplies the built-in token and no extra secret. GitHub's API permission behavior can vary by organization/account policy: if GraphQL is denied, the refresh fails before altering files and leaves the previous generation intact. Do not paste a PAT into source or logs. Investigate permissions first; only add a minimal token if necessary and authorized. No user credentials are needed for local tests.

The calendar and custom snake share genuine contribution day counts and levels from GitHub. The snake is a small animated trail through actual active days, not another account's graphic or a game that artificially creates commits. SVG rendering or SMIL animation may depend on browser/GitHub image serving; the static grid remains available. Remove the optional details block to hide the snake without disrupting the calendar.

REST events are limited by GitHub's public event retention and may lag; the activity section uses event types rather than exposing arbitrary commit messages or personal details, with recently pushed repository links as fallback. Repository counts are current public-owned results, language counts use primary repository language, not bytes or skill level. GitHub's visible contribution collection may include anonymized private contributions depending on profile settings; no private repository names are requested.

The initial calendar was derived from the official public profile contribution grid on 28 December 2026; the next successful workflow uses GraphQL. The initial snapshot lacks separate commit, PR and issue totals, which will appear after the first successful GraphQL refresh.

## Change content

The README is hand-maintained outside ACTIVITY and METRICS comment markers. Keep both markers exactly once. Update curated project descriptions and classifications in scripts/update_profile.py as project scope changes. New public repos default to Other public repositories; forks have a separate category; private, archived, disabled and zero-size repos are omitted from the directory. Review automatically surfaced repo names before public use.

## Security and reliability

No repository content is executed, third-party widgets or Python packages are needed, or token values printed. API errors/timeouts or invalid data stop generation before any changes are committed. The checkout action is pinned to the immutable SHA returned by the GitHub tag API during the audit. Review action updates periodically. Test new workflow changes before enabling schedules. If an API changes, the last known successful generation stays visible; check the Actions log and rerun after addressing the error.

The optional online link check is a separate manual script; local validation does not prove external uptime. Do not weaken branch protections merely to enable profile automation.
