
import requests

class GitHubREST:
    def __init__(self, token):
        self.token = token
        self.base_url = "https://api.github.com"
        self.graph_url = "https://api.github.com/graphql"

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"
        })

    def get_all_pages(self, url, params=None):
        """Retrieve all pages from a GitHub REST endpoint."""
        results = []
        params = params.copy() if params else {}

        params["per_page"] = 100
        params["page"] = 1

        while True:
            response = self.session.get(url, params=params)
            response.raise_for_status()

            data = response.json()

            if not isinstance(data, list):
                return data

            results.extend(data)

            if len(data) < 100:
                break

            params["page"] += 1

        return results

    def get_user_info(self, username):
        url = f"{self.base_url}/users/{username}"
        response = self.session.get(url)
        response.raise_for_status()
        return response.json()

    def get_user_repos(self, username=None):
        """
        Retrieve accessible repositories, including private ones.

        Includes owned, collaborative and organisation-member
        repositories.
        """
        url = f"{self.base_url}/user/repos"

        params = {
            "visibility": "all",
            "affiliation": "owner,collaborator,organization_member",
            "sort": "updated",
            "direction": "desc"
        }

        repos = self.get_all_pages(url, params)

        return repos

    def stars_received(self, username, year=None):
        url = f"{self.base_url}/users/{username}/repos"
        params = {"per_page": 100}
        repos = self.get_all_pages(url, params)

        total_stars = 0
        for repo in repos:
            if year:
                created_at = repo["created_at"]
                if not created_at.startswith(str(year)):
                    continue
            total_stars += repo["stargazers_count"]

        return total_stars

    def get_total_contributions(self, username, year=None):
        query = """
        query($username: String!, $from: DateTime, $to: DateTime) {
            user(login: $username) {
                contributionsCollection(from: $from, to: $to) {
                    contributionCalendar {
                        totalContributions
                    }
                }
            }
        }
        """

        variables = {"username": username}
        if year:
            variables["from"] = f"{year}-01-01T00:00:00Z"
            variables["to"] = f"{year}-12-31T23:59:59Z"

        response = self.session.post(self.graph_url, json={"query": query, "variables": variables})
        response.raise_for_status()
        data = response.json()

        return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]

    def get_contribution_calendar(self, username, year=None):
        query = """
        query($username: String!, $from: DateTime, $to: DateTime) {
            user(login: $username) {
                contributionsCollection(from: $from, to: $to) {
                    contributionCalendar {
                        weeks {
                            contributionDays {
                                date
                                contributionCount
                            }
                        }
                    }
                }
            }
        }
        """

        variables = {"username": username}
        if year:
            variables["from"] = f"{year}-01-01T00:00:00Z"
            variables["to"] = f"{year}-12-31T23:59:59Z"

        response = self.session.post(self.graph_url, json={"query": query, "variables": variables})
        response.raise_for_status()
        data = response.json()

        weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        contribution_calendar = []
        for week in weeks:
            for day in week["contributionDays"]:
                contribution_calendar.append({
                    "date": day["date"],
                    "count": day["contributionCount"]
                })

        return contribution_calendar

    def calculate_longest_streak(self, contribution_calendar):
        longest_streak = 0
        current_streak = 0

        for day in contribution_calendar:
            if day["count"] > 0:
                current_streak += 1
                longest_streak = max(longest_streak, current_streak)
            else:
                current_streak = 0

        return longest_streak

    def calculate_longest_inactivity(self, contribution_calendar):
        longest_inactivity = 0
        current_inactivity = 0

        for day in contribution_calendar:
            if day["count"] == 0:
                current_inactivity += 1
                longest_inactivity = max(longest_inactivity, current_inactivity)
            else:
                current_inactivity = 0

        return longest_inactivity

    def calculate_average_contributions(self, contribution_calendar):
        total_contributions = sum(day["count"] for day in contribution_calendar)
        total_days = len(contribution_calendar)

        if total_days == 0:
            return 0

        return total_contributions / total_days

    def calculate_most_active_day(self, contribution_calendar):
        most_active_day = None
        max_contributions = 0

        for day in contribution_calendar:
            if day["count"] > max_contributions:
                max_contributions = day["count"]
                most_active_day = day["date"]

        return most_active_day

    def calculate_most_active_month(self, contribution_calendar):
        month_contributions = {}

        for day in contribution_calendar:
            month = day["date"][:7]  # Extract YYYY-MM
            if month not in month_contributions:
                month_contributions[month] = 0
            month_contributions[month] += day["count"]

        most_active_month = None
        max_contributions = 0

        for month, contributions in month_contributions.items():
            if contributions > max_contributions:
                max_contributions = contributions
                most_active_month = month

        return most_active_month

    def calculate_languages_percentage(self, username, year=None):
        url = f"{self.base_url}/users/{username}/repos"
        params = {"per_page": 100}
        repos = self.get_all_pages(url, params)

        language_counts = {}
        total_repos = 0

        for repo in repos:
            if year:
                created_at = repo["created_at"]
                if not created_at.startswith(str(year)):
                    continue
            language = repo["language"]
            if language:
                language_counts[language] = language_counts.get(language, 0) + 1
                total_repos += 1

        language_percentage = {lang: (count / total_repos) * 100 for lang, count in language_counts.items()}

        return language_percentage

    
    def get_total_lines_changed(self, username, year=None):
        """
        Calculate lines added and deleted across accessible repositories.

        Counts commits attributed to the specified GitHub username.
        Uses commit statistics rather than downloading diffs.
        """

        url = f"{self.base_url}/users/{username}/repos"
        params = {"per_page": 100}

        repos = self.get_all_pages(url, params)

        total_commits = 0
        total_additions = 0
        total_deletions = 0

        for repo in repos:
            commits_url = f"{self.base_url}/repos/{username}/{repo['name']}/commits"
            commits_params = {"author": username, "per_page": 100}
            commits = self.get_all_pages(commits_url, commits_params)

            for commit in commits:
                commit_sha = commit["sha"]
                commit_stats_url = f"{self.base_url}/repos/{username}/{repo['name']}/commits/{commit_sha}"
                commit_stats_response = self.session.get(commit_stats_url)
                commit_stats_response.raise_for_status()
                commit_stats = commit_stats_response.json()

                if year:
                    commit_date = commit_stats["commit"]["author"]["date"]
                    if not commit_date.startswith(str(year)):
                        continue

                total_commits += 1
                total_additions += commit_stats["stats"]["additions"]
                total_deletions += commit_stats["stats"]["deletions"]
        

        return {
            "commits": total_commits,
            "lines_added": total_additions,
            "lines_removed": total_deletions,
            "net_lines": total_additions - total_deletions
        }

    def wrapped(self, username, year=None):
        user_info = self.get_user_info(username)
        repos = self.get_user_repos(username)
        stars = self.stars_received(username, year)
        contributions = self.get_total_contributions(username, year)
        contributions_calendar = self.get_contribution_calendar(username, year)
        longest_streak = self.calculate_longest_streak(contributions_calendar)
        longest_inactivity_streak = self.calculate_longest_inactivity(contributions_calendar)
        average_contributions = self.calculate_average_contributions(contributions_calendar)
        most_active_day = self.calculate_most_active_day(contributions_calendar)
        most_active_month = self.calculate_most_active_month(contributions_calendar)
        languages_percentage = self.calculate_languages_percentage(username, year)
        total_lines_changed = self.get_total_lines_changed(username, year)

        return {
            "user_info": user_info,
            "repos": repos,
            "stars": stars,
            "contributions": contributions,
            "contribution_calendar": contributions_calendar,
            "longest_streak": longest_streak,
            "longest_inactivity_streak": longest_inactivity_streak,
            "average_contributions": average_contributions,
            "most_active_day": most_active_day,
            "most_active_month": most_active_month,
            "languages_percentage": languages_percentage,
            "total_lines_changed": total_lines_changed
        }