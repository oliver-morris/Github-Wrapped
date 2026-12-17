# GitHub Wrapped

A small Python app that builds a year-scoped GitHub activity report and prints
it as readable JSON. API requests are handled by `GitHubREST`; `Wrapped`
calculates and formats the report.

## Run

Install the `requests` package, set a GitHub token in `WRAPPED_TOKEN`, then
run:

```powershell
python -m pip install requests
$env:WRAPPED_TOKEN = "your-token"
python main.py
```

The report defaults to the current year. To select a different year, call
`Wrapped(github, "your-github-login").generate(year=2026)`.

The token should have read access to the profile and repositories you want
included. Accessible private and organization repositories are included when
the token has permission to see them; organization SSO authorization may also
be required.

## Report data

- Contributions, calendar, streaks, and commit line totals are filtered to the
  selected calendar year.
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
