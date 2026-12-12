# Validatus · OCA Contributions

Public, read-only tracker for official OCA pull requests originating from public `validatus-labs` forks. No private repositories, internal reviews, receipts, secrets or source code are fetched or exposed.

## Design

Adapted from the Validatus compact guidelines 2027: Sora, black and charcoal, #FF3423 primary accent, #731200 secondary, square corners, #262626 borders and semantic statuses. The approved white wordmark artwork is reused from the existing Validatus website. The compact guideline is the reference for brand tokens, not a pre-existing OCA screen. The public dashboard layout is new. Sora is requested from Google Fonts; the site falls back to Arial if the font service is unavailable. No font binary is bundled. The red/white rectilinear motif is new.

## Preview

Open `site/index.html` in a browser. The included snapshot is based on six public OCA PRs verified on 30 November 2026. It is a dated snapshot, not live. Search, repository/state filters and the module accordions work offline. Refreshes are scheduled through GitHub Actions after deployment.

## Deploy (one-time owner setup)

1. This **public** repository (`validatus-labs/oca-dashboard`, `main`) is dedicated to the dashboard. Do not reuse an OCA fork or the internal radar repository.
2. Review the workflow and branch policies. The workflow persists only public identifiers on its separate `public-catalog` branch. Its collection job needs repo-local `contents: write` for that branch, and its deployment job needs `pages: write` and `id-token: write`. It never writes to OCA or the Labs forks. Do not grant a PAT or VeraShip App key. Ensure GitHub Actions can create/update the catalog branch (no force push); `main` can remain protected.
3. In Settings → Pages choose GitHub Actions as the source. Run **Public OCA dashboard** manually and check both jobs. Check the temporary GitHub Pages URL first.
4. Verify domain ownership in GitHub organization Pages settings where applicable, then set `oca.validatus.com` as the custom domain in the repository's Pages settings. At your DNS provider, set a CNAME for `oca` to `validatus-labs.github.io` (DNS only initially), after verifying the Pages claim. Enable Enforce HTTPS after the DNS check and certificate succeed. Never leave a dangling CNAME if the Pages site is removed.
5. Verify the custom domain, mobile layout, filters, public links and the scheduled refresh. GitHub Actions schedules are best effort and can be delayed; stale snapshots display their actual observation time.

## Private contribution intake

The client-only Requests page links to a private GitHub form and the complete request history
(open and closed). GitHub enforces access; the public site does not load any
request data. The form pins a public source, commit, private target and modules
for Engineering review. Submitting it creates a request, not an import.

## Data scope and history

- `seed.json` bootstraps six previously verified public PRs. New PRs are discovered from public genuine direct OCA forks under `validatus-labs`, with version-prefixed topic branches, then verified against upstream PR identity. Only submitted public OCA PRs are included, not private PRs or branches without an OCA PR.
- `public-catalog` stores the identifiers of discovered PRs so later merged/closed PRs can still be tracked when topic branches disappear. Historical contributions not in the initial seed and whose topic branches were deleted before first discovery require one-time verified public seeding. No claim of exhaustive historical coverage.
- Exact public head SHA, PR state, check runs, CLA and Runboat statuses are fetched from public GitHub endpoints. The collector re-reads the PR after gathering evidence to reject changed heads. It treats missing/neutral/skipped evidence distinctly from successful checks. GitHub API failure or incomplete pagination fails the build and preserves the previous deployed snapshot. No automatic upstream approval, PR creation or merge.
- No new GitHub App needed.

## Local tests

`python3 -m unittest discover -s scripts -p 'test_*.py' -v`

Live refresh (optional, rate limited):

`GITHUB_TOKEN=... python3 scripts/collect.py --index /tmp/public-catalog.json`

Only use an appropriately scoped public/dashboard token. The browser never receives the token. Never commit a token.

## License and brand assets

Copyright (c) 2026 Validatus Labs. The original dashboard software and accompanying software documentation are released under the [MIT License](LICENSE). The Validatus name, logos, wordmarks and proprietary brand assets are excluded from the MIT grant. Third-party assets and OCA software retain their respective licenses. See [NOTICE.md](NOTICE.md) for the licensing boundaries and redistribution requirements.

This dashboard is maintained by Validatus Labs. It is an independent contribution tracker, not an official OCA service.
