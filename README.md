# GitHub Wrapped

A small Python app that builds a year-scoped GitHub activity report and writes
a profile-README-friendly Markdown summary. API requests are handled by
`GitHubREST`; `Wrapped` calculates, compares, and formats the report.

## Run

Install the dependencies, set a GitHub token in `WRAPPED_TOKEN`, then run:

```powershell
python -m pip install -r requirements.txt
$env:WRAPPED_TOKEN = "your-token"
python main.py
```

The report defaults to the current year and writes `github-wrapped.md`. To
choose a year or output file:

```powershell
python main.py --year 2026 --output github-wrapped.md
```

Copy the generated Markdown into the top of your GitHub profile README. The
generator writes a separate file and does not overwrite your README. The
structured report is also available from
`Wrapped(github, "your-github-login").generate(year=2026)`.
The output includes theme-aware gradient SVG cards for activity, languages,
year-over-year comparisons, and a daily commit calendar. Hover labels show the
exact values. Copy the generated Markdown and its eight companion SVG files
into the same directory in your profile repository so the relative image links
resolve. Light or dark cards are selected automatically from the viewer's
system theme. Year-over-year figures and repository details are kept in
collapsible sections. The compact stats-card approach is inspired by
popular profile README projects such as
[github-readme-stats](https://github.com/anuraghazra/github-readme-stats).

The token should have read access to the profile and repositories you want
included. Accessible private and organization repositories are included when
the token has permission to see them; organization SSO authorization may also
be required.

## Automatically update your profile

The `Update GitHub profile` workflow generates a year-to-date report every day
at 06:17 UTC, on pushes to `main`, or when started manually from the Actions
tab. It uses the current year automatically, compares against the same dates
from the previous year, and publishes the Markdown plus its SVG files into the
profile README repository. At the start of 2027, for example, it will report
2027 activity and compare it with 2026 year to date.

The workflow preserves the rest of your profile README. It appends a managed
section when no markers exist, then replaces only the content between the
markers on later runs:

```markdown
<!-- github-wrapped:start -->
<!-- github-wrapped:end -->
```

### Use it for your own profile

1. Fork this repository, or clone it and push it to a repository under your
   GitHub account. The workflow uses that repository's owner as your GitHub
   username and targets the matching `<username>/<username>` profile repo.
2. Make sure your public profile repo exists, is public, and has a root
   `README.md`.
3. In your copy of Github-Wrapped, open **Settings → Secrets and variables →
   Actions** and add `WRAPPED_TOKEN` and `PROFILE_TOKEN`.
4. Set `WRAPPED_TOKEN` to a fine-grained token with the **Profile: Read-only**
   account permission and **Contents: Read-only** for the repositories you
   want included. For private repository contributions, grant access to those
   repositories and authorize the token for any required organization SSO.
5. Set `PROFILE_TOKEN` to a fine-grained token scoped only to your
   `<username>/<username>` profile repository, with **Contents: Read and write**
   permission.
6. If you forked the project, enable Actions in the fork under **Settings →
   Actions → General**. Push to `main` to run the workflow, or start it from
   **Actions → Update GitHub profile → Run workflow**.

The workflow runs daily at 06:17 UTC after setup. It appends a managed section
to your existing profile README on its first run and refreshes that section and
the generated images after that. No edits to the profile README are required
before the first run. To use a branch other than `main`, update the workflow's
push branch filter.

GitHub limits its automatic workflow token to the repository containing the
workflow, so publishing to the separate profile repository requires the
`PROFILE_TOKEN` secret. [GitHub's checkout documentation](https://github.com/actions/checkout#checkout-multiple-repos-private)
describes using a token for a second repository. [GitHub profile README setup](https://docs.github.com/en/account-and-profile/how-tos/profile-customization/managing-your-profile-readme)
requires a public repository named exactly after your username.

The workflow commits only when the report or its generated images changed. The
token used for publishing can also update `README.md` and the generated Wrapped
files in the profile repository, so limit its access to that repository. Set a
token expiration you can maintain, and replace the secret before it expires.

## Report data

- Contributions, calendar, streaks, averages, and commit line totals are
  filtered to the selected period. For the current year, the period ends today;
  future dates are excluded. Future years are rejected.
- Year-over-year metrics compare the selected period to the same dates in the
  previous year. For example, a current-year report through June 15 compares
  against January 1–June 15 of the previous year, not that entire year.
- Percent change is omitted when the previous value was zero and the current
  value is nonzero; the Markdown report labels that result as new.
- `repositories.created_in_year` contains only repositories created that year.
  Accessible repository totals and organization names describe the current
  repositories visible to the token.
- `languages_current_snapshot` sums every language's byte count across those
  accessible repositories. Its percentages are based on total language bytes,
  not the number of repositories or only each repository's primary language.
- Repository stars and forks are current totals, not counts gained during the
  selected year. Language statistics are also a current snapshot because
  GitHub does not expose historical per-year language breakdowns.

Repository and contribution data are fetched together through GraphQL where
possible. Commit statistics are looked up in batches rather than making one
request per commit.
