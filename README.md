# GitHub Wrapped

A small Python app that builds a year-scoped GitHub activity report and writes
a profile-README-friendly Markdown summary. API requests are handled by
`GitHubREST`; `Wrapped` calculates, compares, and formats the report.

## Run

Install the `requests` package, set a GitHub token in `WRAPPED_TOKEN`, then
run:

```powershell
python -m pip install requests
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
The language section includes a GitHub-rendered Mermaid pie chart.

The token should have read access to the profile and repositories you want
included. Accessible private and organization repositories are included when
the token has permission to see them; organization SSO authorization may also
be required.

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
