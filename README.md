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
- **Needed** shows open issues and pull requests in the Odoo Radar’s potentially
  relevant activity, using the Radar’s existing watch scope and matching. An
  item is an opportunity to investigate, not a commitment or confirmed impact.
  The dashboard export does not refresh the Radar collection itself.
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
3. The Needed exporter reads the Radar’s generated activity report, keeps only
   open items with validated public GitHub links, and publishes a limited set of
   fields. It omits issue bodies, private PR details and local module mappings.
   If Radar export fails, the last saved snapshot is reused or the page reports
   it unavailable. The Radar delta timestamp remains visible.
4. The workflow retains public PR identifiers and the last successful Needed
   export on the separate `public-catalog` branch, builds a static snapshot and deploys the `site/` directory to GitHub
   Pages. A failed or incomplete collection stops the deployment rather than
   publishing a partial snapshot.

The scheduled workflow runs every 15 minutes on a best-effort basis, and also
runs on pushes to `main` or by manual dispatch. The browser receives the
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
| [`scripts/collect_needed.py`](scripts/collect_needed.py) | Exports open Radar activity from the existing report; preserves the last good public snapshot on failure. |
| [`scripts/test_collect.py`](scripts/test_collect.py) and [`scripts/test_dashboard.cjs`](scripts/test_dashboard.cjs) | Offline collector and dashboard behavior tests. |
| [`seed.json`](seed.json) | Initial verified public PR identifiers used to bootstrap the catalog. |
| [`.github/workflows/pages.yml`](.github/workflows/pages.yml) | Collection, public catalog update and GitHub Pages deployment. |
| [`LICENSE`](LICENSE) and [`NOTICE.md`](NOTICE.md) | Software license and brand/third-party notices. |

## Deployment and access

The public repository is dedicated to this dashboard. GitHub Pages is built by
Actions, with the deployment configured for `oca.validatus.com`. The workflow
uses repository-local `contents: write` for `public-catalog` and `pages: write`
plus `id-token: write` for deployment. It does not need a personal access token
or a VeraShip App key. Review branch policies, Pages configuration and domain
ownership before changing that setup; the custom domain must not be left
pointing at an unclaimed Pages site.

The Needed exporter uses the published Radar report as its source; a 15-minute
Pages export does not imply a 15-minute Radar collection. Check the displayed
Radar delta time and the full Radar for collection coverage. The client request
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
