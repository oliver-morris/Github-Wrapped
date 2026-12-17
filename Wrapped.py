from calendar import monthrange
from datetime import date, datetime, timezone
from html import escape

from GitHubREST import GitHubREST


class Wrapped:
    """Calculate, compare, and format GitHub activity reports."""

    def __init__(self, github: GitHubREST, username: str):
        self.github = github
        self.username = username

    def generate(self, year: int | None = None) -> dict:
        today = self._today()
        year = today.year if year is None else year
        if not isinstance(year, int) or isinstance(year, bool) or year < 2:
            raise ValueError("year must be an integer greater than or equal to 2")
        if year > today.year:
            raise ValueError("Cannot generate a report for a future year")

        start_date, end_date, previous_start, previous_end = self._period_dates(
            year, today
        )
        user_info = self.github.get_user_info(self.username)
        data = self.github.get_wrapped_data(
            self.username, year, end_date, previous_end
        )
        repositories = data["repositories"]
        calendar = [
            day
            for day in data["contribution_calendar"]
            if start_date <= date.fromisoformat(day["date"]) <= end_date
        ]
        contributions = sum(day["count"] for day in calendar)
        lines_changed = self.github.get_lines_changed(
            self.username, repositories, year, end_date
        )
        previous_lines_changed = self.github.get_lines_changed(
            self.username, repositories, year - 1, previous_end
        )

        created_repositories = [
            repository
            for repository in repositories
            if start_date.isoformat() <= repository["createdAt"][:10]
            <= end_date.isoformat()
        ]
        previous_created_repositories = [
            repository
            for repository in repositories
            if previous_start.isoformat() <= repository["createdAt"][:10]
            <= previous_end.isoformat()
        ]
        language_bytes = self._language_bytes(repositories)
        total_language_bytes = sum(language_bytes.values())
        language_percentages = (
            {
                language: round(byte_count / total_language_bytes * 100, 2)
                for language, byte_count in language_bytes.items()
            }
            if total_language_bytes
            else {}
        )

        organization_repositories = [
            repository
            for repository in repositories
            if repository["owner"]["__typename"] == "Organization"
        ]
        repository_highlights = sorted(
            repositories,
            key=lambda repository: repository["stargazerCount"],
            reverse=True,
        )[:5]
        days_elapsed = (end_date - start_date).days + 1
        previous_days_elapsed = (previous_end - previous_start).days + 1
        average_contributions = contributions / days_elapsed
        previous_average_contributions = (
            data["previous_contributions"] / previous_days_elapsed
        )

        return {
            "period": {
                "year": year,
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "days_elapsed": days_elapsed,
                "complete": end_date == date(year, 12, 31),
            },
            "user": {
                "login": user_info["login"],
                "name": user_info["name"],
                "avatar_url": user_info["avatar_url"],
                "profile_url": user_info["html_url"],
            },
            "activity": {
                "contributions": contributions,
                "contribution_calendar": calendar,
                "longest_streak_days": self._longest_streak(calendar, active=True),
                "longest_inactivity_days": self._longest_streak(
                    calendar, active=False
                ),
                "average_contributions_per_day": round(average_contributions, 2),
                "most_active_day": self._most_active_day(calendar),
                "most_active_month": self._most_active_month(calendar),
                "most_active_weekday": self._most_active_weekday(calendar),
            },
            "repositories": {
                "accessible_count": len(repositories),
                "created_in_year_count": len(created_repositories),
                "created_in_year": [
                    self._format_repository(repository)
                    for repository in created_repositories
                ],
                "organization_accessible_count": len(organization_repositories),
                "organizations": sorted(
                    {
                        repository["owner"]["login"]
                        for repository in organization_repositories
                    },
                    key=str.lower,
                ),
                "stars_on_accessible_repositories": sum(
                    repository["stargazerCount"] for repository in repositories
                ),
                "forks_on_accessible_repositories": sum(
                    repository["forkCount"] for repository in repositories
                ),
                "most_starred": [
                    self._format_repository(repository)
                    for repository in repository_highlights
                ],
            },
            "languages_current_snapshot": {
                "total_bytes": total_language_bytes,
                "bytes": language_bytes,
                "percentages": language_percentages,
            },
            "lines_changed": lines_changed,
            "year_over_year": {
                "previous_year": year - 1,
                "previous_start": previous_start.isoformat(),
                "previous_end": previous_end.isoformat(),
                "metrics": {
                    "contributions": self._compare(
                        contributions, data["previous_contributions"]
                    ),
                    "average_contributions_per_day": self._compare(
                        average_contributions, previous_average_contributions
                    ),
                    "commits": self._compare(
                        lines_changed["commits"], previous_lines_changed["commits"]
                    ),
                    "lines_added": self._compare(
                        lines_changed["lines_added"],
                        previous_lines_changed["lines_added"],
                    ),
                    "lines_removed": self._compare(
                        lines_changed["lines_removed"],
                        previous_lines_changed["lines_removed"],
                    ),
                    "net_lines": self._compare(
                        lines_changed["net_lines"], previous_lines_changed["net_lines"]
                    ),
                    "repositories_created": self._compare(
                        len(created_repositories),
                        len(previous_created_repositories),
                    ),
                },
            },
        }

    @staticmethod
    def render_markdown(report: dict) -> str:
        """Render a profile-README-friendly summary without external assets."""
        user = report["user"]
        activity = report["activity"]
        repositories = report["repositories"]
        period = report["period"]
        year_over_year = report["year_over_year"]
        metrics = year_over_year["metrics"]
        display_name = user["name"] or user["login"]
        year = period["year"]

        cards = [
            ("✨", activity["contributions"], "contributions"),
            ("🧩", metrics["commits"]["current"], "commits"),
            ("➕", metrics["lines_added"]["current"], "lines added"),
            ("🔥", activity["longest_streak_days"], "day streak"),
        ]
        card_html = "\n".join(
            "  <td align=\"center\"><strong>{} {}</strong><br><sub>{}</sub></td>".format(
                icon, Wrapped._format_number(value), label
            )
            for icon, value, label in cards
        )

        comparison_rows = [
            ("Contributions", "contributions"),
            ("Average contributions per day", "average_contributions_per_day"),
            ("Commits", "commits"),
            ("Lines added", "lines_added"),
            ("Lines removed", "lines_removed"),
            ("Net lines", "net_lines"),
            ("Repositories created", "repositories_created"),
        ]
        comparison_table = "\n".join(
            "| {} | {} | {} | {} |".format(
                label,
                Wrapped._format_number(metrics[key]["current"]),
                Wrapped._format_number(metrics[key]["previous"]),
                Wrapped._format_change(metrics[key]),
            )
            for label, key in comparison_rows
        )

        percentages = report["languages_current_snapshot"]["percentages"]
        language_rows = [
            "| <code>{}</code> <code>{}</code> | {:.2f}% |".format(
                escape(language),
                "█" * min(20, round(percentage / 5))
                + "░" * (20 - min(20, round(percentage / 5))),
                percentage,
            )
            for language, percentage in percentages.items()
        ]
        if not language_rows:
            language_rows.append("| _No language data available_ |  |")
        if percentages:
            language_chart = "\n".join(
                [
                    "```mermaid",
                    "pie showData",
                    "    title Language breakdown by bytes",
                    *[
                        '    "{}" : {:.2f}'.format(
                            language.replace("\\", "\\\\")
                            .replace('"', '\\"')
                            .replace("\n", " "),
                            percentage,
                        )
                        for language, percentage in percentages.items()
                    ],
                    "```",
                ]
            )
        else:
            language_chart = "_No language data available._"

        repository_rows = [
            "- [{}]({}) — ⭐ {}".format(
                repository["name"], repository["url"], repository["stars"]
            )
            for repository in repositories["most_starred"]
        ]
        if not repository_rows:
            repository_rows.append("- No accessible repositories found.")

        most_active_day = activity["most_active_day"]
        most_active = (
            "{} ({} contributions)".format(
                most_active_day["date"], most_active_day["contributions"]
            )
            if most_active_day
            else "No activity recorded"
        )
        organizations = ", ".join(repositories["organizations"]) or "None listed"

        return "\n".join(
            [
                f"# {escape(display_name)} — {year} in code",
                "",
                f"<p><a href=\"{escape(user['profile_url'], quote=True)}\">"
                f"@{escape(user['login'])}</a> · "
                f"{period['start']} to {period['end']}</p>",
                "",
                "<table>",
                "<tr>",
                card_html,
                "</tr>",
                "</table>",
                "",
                "## Year-over-year",
                "",
                (
                    f"Compared with {year_over_year['previous_year']} "
                    f"({year_over_year['previous_start']} to "
                    f"{year_over_year['previous_end']})"
                ),
                "",
                "| Metric | This period | Last year | Change |",
                "|:--|--:|--:|--:|",
                comparison_table,
                "",
                "## Highlights",
                "",
                f"- **Longest inactivity:** "
                f"{activity['longest_inactivity_days']} days",
                f"- **Average contributions:** "
                f"{activity['average_contributions_per_day']:.2f} per day",
                f"- **Most active day:** {most_active}",
                f"- **Most active month:** "
                f"{Wrapped._format_month(activity['most_active_month'])}",
                f"- **Organization repositories:** "
                f"{repositories['organization_accessible_count']} across "
                f"{organizations}",
                "",
                "## Languages",
                "",
                language_chart,
                "",
                "| Language | Share |",
                "|:--|--:|",
                *language_rows,
                "",
                "## Top repositories",
                "",
                *repository_rows,
                "",
                (
                    f"<sub>Activity and comparisons cover {period['days_elapsed']} "
                    "elapsed days; current-year reports exclude future dates. "
                    "Repository and language totals are current snapshots.</sub>"
                ),
                "",
            ]
        )

    @staticmethod
    def _today() -> date:
        return datetime.now(timezone.utc).date()

    @staticmethod
    def _period_dates(year: int, today: date) -> tuple[date, date, date, date]:
        start_date = date(year, 1, 1)
        end_date = min(date(year, 12, 31), today)
        previous_start = date(year - 1, 1, 1)
        previous_end = date(
            year - 1,
            end_date.month,
            min(end_date.day, monthrange(year - 1, end_date.month)[1]),
        )
        return start_date, end_date, previous_start, previous_end

    @staticmethod
    def _compare(current: int | float, previous: int | float) -> dict:
        change = current - previous
        percent_change = (
            round(change / previous * 100, 2)
            if previous > 0
            else (0.0 if current == previous else None)
        )
        return {
            "current": current,
            "previous": previous,
            "change": change,
            "percent_change": percent_change,
        }

    @staticmethod
    def _format_number(value: int | float) -> str:
        if isinstance(value, float) and not value.is_integer():
            return f"{value:,.2f}"
        return f"{value:,.0f}"

    @staticmethod
    def _format_change(metric: dict) -> str:
        percentage = metric["percent_change"]
        change = metric["change"]
        delta = Wrapped._format_number(abs(change))
        signed_delta = f"+{delta}" if change > 0 else f"-{delta}" if change < 0 else "0"
        if percentage is None:
            if metric["previous"] == 0 and metric["current"] > 0:
                return f"🆕 New ({signed_delta})"
            return f"Δ {signed_delta} (n/a)"
        if percentage == 0:
            return f"→ 0.00% ({signed_delta})"
        direction = "↑" if percentage > 0 else "↓"
        return f"{direction} {abs(percentage):.2f}% ({signed_delta})"

    @staticmethod
    def _format_month(month: dict | None) -> str:
        if not month:
            return "No activity recorded"
        return f"{month['month']} ({month['contributions']} contributions)"

    @staticmethod
    def _language_bytes(repositories: list) -> dict:
        totals = {}
        for repository in repositories:
            for language, byte_count in repository["languageBytes"].items():
                totals[language] = totals.get(language, 0) + byte_count
        return dict(sorted(totals.items(), key=lambda item: item[1], reverse=True))

    @staticmethod
    def _format_repository(repository: dict) -> dict:
        return {
            "name": repository["nameWithOwner"],
            "url": f"https://github.com/{repository['nameWithOwner']}",
            "created_at": repository["createdAt"],
            "stars": repository["stargazerCount"],
            "forks": repository["forkCount"],
            "is_fork": repository["isFork"],
        }

    @staticmethod
    def _longest_streak(calendar: list, active: bool) -> int:
        longest = current = 0
        for day in calendar:
            matches = day["count"] > 0 if active else day["count"] == 0
            current = current + 1 if matches else 0
            longest = max(longest, current)
        return longest

    @staticmethod
    def _most_active_day(calendar: list) -> dict | None:
        if not calendar:
            return None
        day = max(calendar, key=lambda item: item["count"])
        return {"date": day["date"], "contributions": day["count"]}

    @staticmethod
    def _most_active_month(calendar: list) -> dict | None:
        monthly_totals = {}
        for day in calendar:
            month = day["date"][:7]
            monthly_totals[month] = monthly_totals.get(month, 0) + day["count"]
        if not monthly_totals:
            return None
        month = max(monthly_totals, key=monthly_totals.get)
        return {"month": month, "contributions": monthly_totals[month]}

    @staticmethod
    def _most_active_weekday(calendar: list) -> dict | None:
        weekday_totals = {}
        weekday_days = {}
        for day in calendar:
            weekday = datetime.strptime(day["date"], "%Y-%m-%d").strftime("%A")
            weekday_totals[weekday] = weekday_totals.get(weekday, 0) + day["count"]
            weekday_days[weekday] = weekday_days.get(weekday, 0) + 1
        if not weekday_totals:
            return None
        weekday = max(
            weekday_totals,
            key=lambda name: weekday_totals[name] / weekday_days[name],
        )
        return {
            "weekday": weekday,
            "average_contributions": round(
                weekday_totals[weekday] / weekday_days[weekday], 2
            ),
        }
