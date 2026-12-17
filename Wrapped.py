from calendar import monthrange
from datetime import date, datetime, timezone
from html import escape
from math import pi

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
                "daily_commits": self._daily_commit_calendar(
                    start_date, end_date, lines_changed.get("daily_commits", [])
                ),
                "longest_streak_days": self._longest_streak(calendar, active=True),
                "current_streak_days": self._current_streak(calendar),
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
    def render_markdown(report: dict, asset_prefix: str = "github-wrapped") -> str:
        """Render a concise profile README with theme-aware visual cards."""
        user = report["user"]
        activity = report["activity"]
        repositories = report["repositories"]
        period = report["period"]
        year_over_year = report["year_over_year"]
        metrics = year_over_year["metrics"]
        display_name = user["name"] or user["login"]
        year = period["year"]

        comparison_rows = [
            ("Contributions", "contributions"), ("Commits", "commits"),
            ("Lines added", "lines_added"), ("Net lines", "net_lines"),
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
        return "\n".join(
            [
                f"# {escape(display_name)} — {year} in code",
                "",
                f"<p><a href=\"{escape(user['profile_url'], quote=True)}\">"
                f"@{escape(user['login'])}</a> · "
                f"{period['start']} to {period['end']}</p>",
                "",
                "<picture>",
                f'<source media="(prefers-color-scheme: dark)" srcset="{asset_prefix}-card-dark.svg">',
                f'<img alt="{escape(display_name)}’s GitHub activity for {year}" src="{asset_prefix}-card-light.svg" width="100%">',
                "</picture>",
                "",
                "<picture>",
                f'<source media="(prefers-color-scheme: dark)" srcset="{asset_prefix}-languages-dark.svg">',
                f'<img alt="Language breakdown by repository bytes" src="{asset_prefix}-languages-light.svg" width="100%">',
                "</picture>",
                "",
                "<details>",
                f"<summary>Year-over-year · {year_over_year['previous_year']}</summary>",
                "",
                f'<picture><source media="(prefers-color-scheme: dark)" srcset="{asset_prefix}-comparison-dark.svg"><img alt="Year-over-year comparison of contributions, commits, added lines and net lines" src="{asset_prefix}-comparison-light.svg" width="100%"></picture>',
                "",
                "| Metric | This period | Last year | Change |",
                "|:--|--:|--:|--:|",
                comparison_table,
                "",
                "</details>",
                "",
                "<details>",
                "<summary>Activity calendar and top repositories</summary>",
                "",
                f'<picture><source media="(prefers-color-scheme: dark)" srcset="{asset_prefix}-calendar-dark.svg"><img alt="Daily commits calendar" src="{asset_prefix}-calendar-light.svg" width="100%"></picture>',
                "",
                f"**Most active:** {most_active} · {Wrapped._format_month(activity['most_active_month'])}",
                f"**Repos:** {repositories['accessible_count']} · **Created:** {metrics['repositories_created']['current']} · **Longest inactive:** {activity['longest_inactivity_days']} days",
                "",
                *repository_rows,
                "",
                "</details>",
                "",
                (
                    f"<sub>{period['start']} – {period['end']} · "
                    "Net lines = lines added − lines removed. Commit calendar "
                    "covers accessible repositories; hover for daily counts.</sub>"
                ),
                "",
            ]
        )

    @staticmethod
    def render_assets(report: dict, asset_prefix: str = "github-wrapped") -> dict[str, str]:
        """Build light and dark SVG cards and a hover-enabled language donut."""
        user = report["user"]
        activity = report["activity"]
        metrics = report["year_over_year"]["metrics"]
        year = report["period"]["year"]
        values = [
            ("CONTRIBUTIONS", activity["contributions"]),
            ("COMMITS", metrics["commits"]["current"]),
            ("LINES ADDED", metrics["lines_added"]["current"]),
            ("NET LINES", metrics["net_lines"]["current"]),
            ("LONGEST STREAK", activity["longest_streak_days"], "days"),
            ("CURRENT STREAK", activity["current_streak_days"], "days"),
        ]
        percentages = report["languages_current_snapshot"]["percentages"]
        assets = {}
        for theme in ("light", "dark"):
            dark = theme == "dark"
            bg_a, bg_b = ("#101827", "#24143d") if dark else ("#f1f5ff", "#f8efff")
            panel = "#ffffff" if dark else "#ffffff"
            fg = "#f7f8ff" if dark else "#182033"
            muted = "#aebbd2" if dark else "#68738b"
            border = "#ffffff" if dark else "#6979a8"
            gradient = "#8b5cf6" if dark else "#6d5dfc"
            defs = (f'<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
                    f'<stop stop-color="{bg_a}"/><stop offset="1" stop-color="{bg_b}"/></linearGradient>'
                    f'<linearGradient id="accent" x1="0" y1="0" x2="1" y2="1">'
                    f'<stop stop-color="{gradient}"/><stop offset="1" stop-color="#ec4899"/></linearGradient>'
                    f'<filter id="glow"><feGaussianBlur stdDeviation="28"/></filter></defs>')
            head = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 350" role="img">{defs}'
            # Header card: soft gradient glow, translucent metric tiles, crisp type.
            title = escape(user.get("name") or user["login"])
            chunks = [head, '<rect width="1200" height="350" rx="28" fill="url(#bg)"/>',
                      '<circle cx="870" cy="15" r="190" fill="url(#accent)" opacity=".22" filter="url(#glow)"/>',
                      f'<text x="42" y="58" fill="{muted}" font-family="Arial,sans-serif" font-size="15" letter-spacing="3">GITHUB WRAPPED · {year}</text>',
                      f'<text x="42" y="105" fill="{fg}" font-family="Arial,sans-serif" font-size="34" font-weight="700">{title}</text>',
                      f'<text x="42" y="134" fill="{muted}" font-family="Arial,sans-serif" font-size="15">@{escape(user["login"])}  ·  {report["period"]["start"]} — {report["period"]["end"]}</text>']
            for index, item in enumerate(values):
                label, value = item[:2]
                suffix = item[2] if len(item) > 2 else ""
                x = 28 + index * 190
                val = Wrapped._format_number(value)
                chunks.extend([f'<rect x="{x}" y="178" width="176" height="132" rx="18" fill="{panel}" fill-opacity=".10" stroke="{border}" stroke-opacity=".17"/>',
                               f'<rect x="{x}" y="178" width="176" height="4" rx="2" fill="url(#accent)"/>',
                               f'<text x="{x+16}" y="223" fill="{fg}" font-family="Arial,sans-serif" font-size="27" font-weight="700">{escape(val)}</text>',
                               f'<text x="{x+16}" y="253" fill="{muted}" font-family="Arial,sans-serif" font-size="12" letter-spacing="1">{label}</text>',
                               f'<text x="{x+16}" y="281" fill="{muted}" font-family="Arial,sans-serif" font-size="13">{suffix}</text>'])
            chunks.append('</svg>')
            assets[f"{asset_prefix}-card-{theme}.svg"] = "".join(chunks)

            chart = [head.replace('viewBox="0 0 1200 350"', 'viewBox="0 0 1000 300"'),
                     '<rect width="1000" height="300" rx="28" fill="url(#bg)"/>',
                     f'<text x="38" y="49" fill="{fg}" font-family="Arial,sans-serif" font-size="24" font-weight="700">Languages</text>',
                     f'<text x="38" y="73" fill="{muted}" font-family="Arial,sans-serif" font-size="13">Current repository snapshot · share of language bytes</text>']
            colors = ["#8b5cf6", "#ec4899", "#06b6d4", "#f59e0b", "#22c55e", "#3b82f6", "#f97316", "#14b8a6", "#e879f9", "#84cc16"]
            cx, cy, radius, stroke = 165, 177, 76, 30
            if percentages:
                total = sum(percentages.values()) or 1
                chart.extend([f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{border}" stroke-opacity=".14" stroke-width="{stroke}"/>'])
                offset = 0
                for i, (language, percent) in enumerate(list(percentages.items())[:10]):
                    share = percent / total * 100
                    dash = 2 * pi * radius * share / 100
                    color = colors[i % len(colors)]
                    chart.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{color}" stroke-width="{stroke}" stroke-dasharray="{dash:.2f} {2*pi*radius-dash:.2f}" stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {cx} {cy})"><title>{escape(language)}: {percent:.2f}%</title></circle>')
                    offset += dash
                    ly = 112 + (i % 5) * 35
                    lx = 355 + (i // 5) * 300
                    chart.append(f'<g><title>{escape(language)}: {percent:.2f}%</title><rect x="{lx}" y="{ly-12}" width="12" height="12" rx="4" fill="{color}"/><text x="{lx+23}" y="{ly}" fill="{fg}" font-family="Arial,sans-serif" font-size="15">{escape(language[:28])}</text><text x="{lx+260}" y="{ly}" fill="{muted}" font-family="Arial,sans-serif" font-size="14" text-anchor="end">{percent:.2f}%</text></g>')
                chart.extend([f'<text x="{cx}" y="{cy-2}" fill="{fg}" text-anchor="middle" font-family="Arial,sans-serif" font-size="18" font-weight="700">{len(percentages)}</text>',
                              f'<text x="{cx}" y="{cy+20}" fill="{muted}" text-anchor="middle" font-family="Arial,sans-serif" font-size="12">LANGUAGES</text>'])
            else:
                chart.append(f'<text x="355" y="160" fill="{muted}" font-family="Arial,sans-serif" font-size="16">No language data available</text>')
            chart.append('</svg>')
            assets[f"{asset_prefix}-languages-{theme}.svg"] = "".join(chart)

            # Diverging grouped bars keep positive and negative net-line totals legible.
            comparison = [head.replace('viewBox="0 0 1200 350"', 'viewBox="0 0 1000 370"'),
                          '<rect width="1000" height="370" rx="28" fill="url(#bg)"/>',
                          f'<text x="36" y="48" fill="{fg}" font-family="Arial,sans-serif" font-size="24" font-weight="700">Year over year</text>',
                          f'<text x="36" y="72" fill="{muted}" font-family="Arial,sans-serif" font-size="13">Current period vs {report["year_over_year"]["previous_year"]} · each metric scaled independently</text>',
                          f'<rect x="690" y="55" width="12" height="12" rx="4" fill="url(#accent)"/><text x="710" y="66" fill="{muted}" font-family="Arial,sans-serif" font-size="13">{year}</text>',
                          f'<rect x="790" y="55" width="12" height="12" rx="4" fill="#22d3ee"/><text x="810" y="66" fill="{muted}" font-family="Arial,sans-serif" font-size="13">{report["year_over_year"]["previous_year"]}</text>']
            chart_metrics = [("Contributions", "contributions"), ("Commits", "commits"),
                             ("Lines added", "lines_added"), ("Net lines", "net_lines")]
            for index, (label, key) in enumerate(chart_metrics):
                metric = report["year_over_year"]["metrics"][key]
                current, previous = metric["current"], metric["previous"]
                scale = max(abs(current), abs(previous), 1)
                y = 112 + index * 62
                baseline, span = 515, 340
                comparison.extend([f'<text x="36" y="{y+5}" fill="{fg}" font-family="Arial,sans-serif" font-size="15" font-weight="600">{label}</text>',
                                   f'<line x1="{baseline}" y1="{y-17}" x2="{baseline}" y2="{y+25}" stroke="{border}" stroke-opacity=".24"/>'])
                for series, value, yy, color in [(str(year), current, y-12, "url(#accent)"),
                                                  (str(report["year_over_year"]["previous_year"]), previous, y+8, "#22d3ee")]:
                    width = max(2, abs(value) / scale * span)
                    x = baseline - width if value < 0 else baseline
                    comparison.extend([f'<rect x="{x:.1f}" y="{yy}" width="{width:.1f}" height="12" rx="6" fill="{color}" opacity=".9"><title>{series} {label.lower()}: {Wrapped._format_number(value)}</title></rect>',
                                       f'<text x="950" y="{yy+11}" fill="{muted}" font-family="Arial,sans-serif" font-size="12" text-anchor="end">{Wrapped._format_number(value)}</text>'])
            comparison.append('</svg>')
            assets[f"{asset_prefix}-comparison-{theme}.svg"] = "".join(comparison)

            # Calendar cells represent commit author dates; the title is the hover detail.
            commit_days = activity.get("daily_commits", [])
            start = date.fromisoformat(report["period"]["start"])
            end = date.fromisoformat(report["period"]["end"])
            counts = {item["date"]: item["count"] for item in commit_days}
            calendar = [head.replace('viewBox="0 0 1200 350"', 'viewBox="0 0 1000 205"'),
                        '<rect width="1000" height="205" rx="28" fill="url(#bg)"/>',
                        f'<text x="34" y="37" fill="{fg}" font-family="Arial,sans-serif" font-size="21" font-weight="700">Commits by day</text>',
                        f'<text x="34" y="57" fill="{muted}" font-family="Arial,sans-serif" font-size="12">{start.year} · hover a tile for the exact count</text>']
            month_seen = set()
            max_count = max(counts.values(), default=0)
            x0, y0, cell, gap = 98, 78, 11, 4
            for offset in range((end - start).days + 1):
                day = start.fromordinal(start.toordinal() + offset)
                week = ((day - start).days + start.weekday()) // 7
                col_x, row_y = x0 + week * (cell + gap), y0 + day.weekday() * (cell + gap)
                key = day.isoformat()
                count = counts.get(key, 0)
                if day.day <= 7 and day.month not in month_seen:
                    month_seen.add(day.month)
                    calendar.append(f'<text x="{col_x}" y="72" fill="{muted}" font-family="Arial,sans-serif" font-size="10">{day.strftime("%b")}</text>')
                if count == 0:
                    color, opacity = border, ".10"
                else:
                    level = min(4, max(1, int((count / max_count) * 4 + .5)))
                    color, opacity = [("#22d3ee", ".34"), ("#06b6d4", ".55"), ("#8b5cf6", ".78"), ("#ec4899", ".96")][level - 1]
                calendar.append(f'<rect x="{col_x}" y="{row_y}" width="{cell}" height="{cell}" rx="3" fill="{color}" fill-opacity="{opacity}" stroke="{border}" stroke-opacity=".08"><title>{key}: {count} commits</title></rect>')
            calendar.extend([f'<text x="98" y="194" fill="{muted}" font-family="Arial,sans-serif" font-size="10">Less</text>',
                             f'<rect x="127" y="185" width="11" height="11" rx="3" fill="{border}" fill-opacity=".10"/>',
                             '<rect x="143" y="185" width="11" height="11" rx="3" fill="#22d3ee" fill-opacity=".55"/>',
                             '<rect x="159" y="185" width="11" height="11" rx="3" fill="#8b5cf6" fill-opacity=".78"/>',
                             '<rect x="175" y="185" width="11" height="11" rx="3" fill="#ec4899" fill-opacity=".96"/>',
                             f'<text x="193" y="194" fill="{muted}" font-family="Arial,sans-serif" font-size="10">More</text>',
                             '</svg>'])
            assets[f"{asset_prefix}-calendar-{theme}.svg"] = "".join(calendar)
        return assets

    @staticmethod
    def _today() -> date:
        return datetime.now(timezone.utc).date()

    @staticmethod
    def _daily_commit_calendar(start: date, end: date, daily_commits: list) -> list:
        counts = {item["date"]: item["count"] for item in daily_commits}
        days = []
        current = start
        while current <= end:
            days.append({"date": current.isoformat(), "count": counts.get(current.isoformat(), 0)})
            current = date.fromordinal(current.toordinal() + 1)
        return days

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
    def _current_streak(calendar: list) -> int:
        """Count active days ending on the report's final date."""
        streak = 0
        for day in reversed(calendar):
            if day["count"] <= 0:
                break
            streak += 1
        return streak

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
