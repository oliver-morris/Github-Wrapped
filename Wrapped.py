from datetime import datetime, timezone

from GitHubREST import GitHubREST


class Wrapped:
    """Calculate and format yearly and repository-wide GitHub highlights."""

    def __init__(self, github: GitHubREST, username: str):
        self.github = github
        self.username = username

    def generate(self, year: int | None = None) -> dict:
        year = year or datetime.now(timezone.utc).year
        user_info = self.github.get_user_info(self.username)
        data = self.github.get_wrapped_data(self.username, year)
        repositories = data["repositories"]
        calendar = [
            day
            for day in data["contribution_calendar"]
            if day["date"].startswith(str(year))
        ]
        lines_changed = self.github.get_lines_changed(
            self.username, repositories, year
        )

        created_repositories = [
            repository
            for repository in repositories
            if repository["createdAt"].startswith(str(year))
        ]
        language_bytes = self._language_bytes(repositories)
        total_language_bytes = sum(language_bytes.values())
        language_percentages = {
            language: round(byte_count / total_language_bytes * 100, 2)
            for language, byte_count in language_bytes.items()
        } if total_language_bytes else {}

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

        return {
            "period": {
                "year": year,
                "start": f"{year}-01-01",
                "end": f"{year}-12-31",
            },
            "user": {
                "login": user_info["login"],
                "name": user_info["name"],
                "avatar_url": user_info["avatar_url"],
                "profile_url": user_info["html_url"],
            },
            "activity": {
                "contributions": data["contributions"],
                "contribution_calendar": calendar,
                "longest_streak_days": self._longest_streak(calendar, active=True),
                "longest_inactivity_days": self._longest_streak(
                    calendar, active=False
                ),
                "average_contributions_per_day": round(
                    data["contributions"] / len(calendar), 2
                ) if calendar else 0,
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
        }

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
