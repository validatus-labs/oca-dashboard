# OCA Contributions

### Open-source work, with the evidence in view.

[Explore the dashboard](https://oca.validatus.com/) · [Client requests](https://oca.validatus.com/requests.html) · [Odoo Community Association](https://odoo-community.org/)

Good open-source work does not end when code is pushed. It is reviewed, tested,
discussed and maintained in the open. **OCA Contributions** brings the public
GitHub evidence for Validatus Labs' work with the Odoo Community Association
(OCA) into one place—so anyone can follow a contribution back to its source.

This is an independent Validatus Labs project, not an official OCA service.
OCA maintainers retain authority over upstream review and acceptance.

## What you can explore

- The **All, Open, Merged, Closed and Failed** filters show public OCA pull requests submitted from Validatus Labs
  forks. Filter by state, repository or search term; expand a contribution to
  inspect its exact revision, checks and links to GitHub.
- **Needed** shows open issues and pull requests matching the public repository,
  branch and module watch scope migrated from Odoo Radar. A match is a starting
  point for investigation, not a commitment or confirmed impact.
- **Requests** is a separate client workflow. Authorized clients can follow
  links to request an Engineering review of a public fork contribution for a
  possible private import, or view existing requests. These links lead to a
  private GitHub repository and require the appropriate access. Submitting a
  request starts a review; it does not import code. This public site does not
  load or display private request data.

## Reading the evidence

The dashboard is a **snapshot**, not a live feed. Its timestamp tells you when
the GitHub observations were collected. Scheduled updates can be delayed; if
collection fails, the previous deployment remains in place. Check the original
GitHub link when a current decision matters.

| Signal | What it means | What it does not mean |
| --- | --- | --- |
| Open | GitHub reports that the upstream pull request is open. | It is approved or ready to merge. |
| Merged | GitHub reports that the pull request was merged upstream. | Every related issue is resolved or the change is installed locally. |
| CI, CLA and Runboat | Observed check runs or commit statuses for the recorded public PR head. Missing or unavailable evidence is labelled accordingly. | Missing, skipped or neutral evidence is a pass, or that upstream approval has been granted. |
| Failed PRs | Tracked PRs with a failed CI, CLA or Runboat signal; each PR is counted once. | A separate PR state: a failed check can overlap with open, merged or closed. |

Discovery is intentionally bounded to public, genuine direct OCA forks under
`validatus-labs` and version-prefixed topic branches, plus previously verified
entries in the public catalog. It is not a complete historical record. A
contribution whose branch disappeared before discovery may need verified
seeding. The collector does not submit reviews, create or merge PRs, or write
to OCA repositories or contribution forks.

## How it works

1. A GitHub Actions workflow discovers eligible public contributions and checks
   their identity against the upstream OCA pull requests.
2. The collector reads each PR's state and the CI, CLA and Runboat evidence for
   its public head commit. It rechecks the PR after collecting evidence so a
   changed head does not silently receive outdated results.
3. A separate daily workflow refreshes Needed at 06:00 UTC directly from
   public GitHub data, using the migrated [watch configuration](config/needed-watch.json).
   The initial public snapshot came from the Radar report. New or updated issues
   are matched against module mentions; PRs are matched against changed files.
   The daily collector checks version and target branch, but does not check
   private work coverage or linked PRs. Failed or incomplete runs leave the
   previous snapshot unchanged.
4. The workflows retain public PR identifiers on `public-catalog` and the last
   successful Needed snapshot on `public-needed`. The Pages workflow builds
   and deploys the `site/` directory. The daily snapshot appears on the next
   successful Pages deployment; no private repository content is read.

The Tracked/Pages workflow runs every six hours at 00:30, 06:30, 12:30 and
18:30 UTC on a best-effort basis, and on pushes to `main`. Needed is independently scheduled at 06:00 UTC daily. Both
workflows can also be started manually. The browser receives the
published snapshot, not the GitHub token. The collector's catalog write is
limited to the dashboard repository; its GitHub reads are separate from the
private client-request workflow.

## Run locally

You need Python 3 and Node.js to run the checks; the static preview itself has
no build step. From the repository root:

```sh
python3 -m http.server 8000 --directory site
```

Open <http://localhost:8000/>. The checked-in data is a dated example snapshot,
not the latest deployed data. Stop the server with `Ctrl+C`.

Run the offline collector and dashboard tests:

```sh
python3 -B -m unittest discover -s scripts -p 'test_*.py' -v
node --test scripts/test_dashboard.cjs
```

The collector can also refresh public GitHub data locally. Its API requests are
rate limited; use only an appropriately scoped token when needed. The command
writes generated snapshot files to `site/` and an identifier catalog to the
specified path. Do not commit credentials.

```sh
python3 scripts/collect.py --index /tmp/public-catalog.json
```

## Repository guide

| Path | Purpose |
| --- | --- |
| [`site/`](site/) | Static dashboard, client-request page, styles, assets and example snapshot. |
| [`scripts/collect.py`](scripts/collect.py) | Read-only public GitHub collector and snapshot generator. |
| [`scripts/refresh_needed.py`](scripts/refresh_needed.py) and [`config/needed-watch.json`](config/needed-watch.json) | Daily public GitHub matching and the migrated repository, branch and module watch scope. |
| [`scripts/collect_needed.py`](scripts/collect_needed.py) | One-time Radar HTML exporter used for the initial public baseline. |
| [`.github/workflows/needed-daily.yml`](.github/workflows/needed-daily.yml) | Daily Needed refresh at 06:00 UTC and last-good snapshot persistence. |
| [`scripts/test_collect.py`](scripts/test_collect.py) and [`scripts/test_dashboard.cjs`](scripts/test_dashboard.cjs) | Offline collector and dashboard behavior tests. |
| [`seed.json`](seed.json) | Initial verified public PR identifiers used to bootstrap the catalog. |
| [`.github/workflows/pages.yml`](.github/workflows/pages.yml) | Collection, public catalog update and GitHub Pages deployment. |
| [`LICENSE`](LICENSE) and [`NOTICE.md`](NOTICE.md) | Software license and brand/third-party notices. |

## Deployment and access

The public repository is dedicated to this dashboard. GitHub Pages is built by
Actions, with the deployment configured for `oca.validatus.com`. The workflow
uses repository-local `contents: write` for `public-catalog` and `public-needed`, and `pages: write`
plus `id-token: write` for deployment. It does not need a personal access token
or a VeraShip App key. Review branch policies, Pages configuration and domain
ownership before changing that setup; the custom domain must not be left
pointing at an unclaimed Pages site.

Needed is refreshed independently of the legacy Radar; the six-hourly Pages
workflow only publishes the latest successful daily snapshot. Check the
snapshot timestamp and do not infer exhaustive historical coverage. Changing
the watch configuration requires an explicit reindex; the daily job fails
closed rather than silently dropping previously relevant work. The client request
page is publicly readable, but the linked repository is
private. GitHub—not this page—enforces access. Never put credentials, private
request contents, internal reviews or client data in this public repository or
its generated snapshots.

## License and brand

The original dashboard software and accompanying software documentation are
available under the [MIT License](LICENSE). Validatus names, logos and other
proprietary brand artwork are **not** included in that license grant. OCA and
other third-party materials retain their own licenses. See [NOTICE.md](NOTICE.md)
for the complete boundaries and redistribution requirements.
