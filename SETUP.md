# Profile setup and maintenance

This repository is the profile README for `ISyncPlus`. The README uses the public [GitHub Readme Streak Stats](https://github.com/DenverCoder1/github-readme-streak-stats) service for its contribution and streak image; it does not require the workflow below. The service and GitHub's image cache may delay updates, and the public service's availability is outside this repository's control.

The existing workflow below generates optional self-hosted cards in `assets/`; they are not currently embedded in the README.

## First refresh

1. Push the files to GitHub. The `Refresh profile statistics` workflow is triggered on changes to the generator or workflow on `main`.
2. Open the repository → **Actions** → **Refresh profile statistics**. If needed, enable Actions and choose **Run workflow** on the default branch.
3. The workflow uses the repository's built-in `GITHUB_TOKEN` to query GitHub's GraphQL API and commit the generated SVGs. It requests only `contents: write`. If the commit is blocked, check repository Actions settings and branch protection.
4. If the API denies the built-in token or you want contribution visibility beyond public data, create a personal access token (classic) with only `read:user` for contribution data and add it as a repository Actions secret named `PROFILE_STATS_TOKEN` under **Settings → Secrets and variables → Actions**. Never paste the token into the README, scripts or workflow. The optional token is used only to read statistics, not to push. If a token can view private contributions, only aggregate counts/date data are displayed; no private repository names or contents are included. Only enable this if you are comfortable publishing those counts.
5. Run the workflow again. The three pending cards are replaced on the first successful run. They intentionally contain no fabricated numbers. Subsequent runs happen every six hours (at minute 17 UTC). GitHub may delay scheduled runs or cache rendered images briefly.

## What the cards mean

- **Total contributions:** Sum of the daily contribution calendar from the account creation date through the current UTC date, in separate annual requests. Not a commit count.
- **Current streak:** Consecutive contribution days ending today, or yesterday if today has no contribution yet. Two consecutive zero-contribution days reset an active streak.
- **Longest streak:** Longest contiguous run over the full retrieved history, including across calendar-year boundaries.
- **Activity:** 365-day heatmap; each cell represents the actual daily contribution count.
- **Top languages:** Byte totals for public, owned, non-fork repositories. The five largest categories are shown, with the rest grouped as Other. This does not measure time spent coding.

A failed refresh preserves the previously committed cards; the summary date indicates when data was retrieved. The workflow does not use public stats-card services. The toolkit and project preview images still reference their existing external providers (Skill Icons and the portfolio repo); their text labels remain visible even when images fail. The missing Framer icon is now local, using the Framer mark from [Simple Icons](https://github.com/simple-icons/simple-icons/blob/develop/icons/framer.svg). Brand marks remain the property of their owners.

## Local tests

```sh
python3 -m unittest discover -s scripts -p 'test_*.py' -v
```

No Python packages are required. For live generation with a token already in your shell environment:

```sh
python3 scripts/update_stats.py --user ISyncPlus
```

GitHub documentation: [Contribution calendar](https://docs.github.com/en/graphql/reference/users#contributioncalendar), [scheduled workflows](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule), [automatic token authentication](https://docs.github.com/en/actions/concepts/security/github_token).

If the repository is inactive for 60 days GitHub may disable scheduled workflows; re-enable them in Actions if required.
