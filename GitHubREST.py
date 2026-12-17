import requests

class GitHubREST:
    def __init__(self, token):
        self.token = token
        self.base_url = "https://api.github.com"
        self.graph_url = "https://api.github.com/graphql"

    def get_user_info(self, username):
        url = f"{self.base_url}/users/{username}"
        headers = {"Authorization": f"token {self.token}"}
        response = requests.get(url, headers=headers)
        return response.json()

    def get_user_repos(self, username):
        url = f"{self.base_url}/users/{username}/repos"
        headers = {"Authorization": f"token {self.token}"}
        response = requests.get(url, headers=headers)
        return response.json()

    def stars_received(self, username, year=None):
        url = f"{self.base_url}/users/{username}/repos"
        headers = {"Authorization": f"token {self.token}"}
        response = requests.get(url, headers=headers)
        repos = response.json()

        total_stars = 0
        for repo in repos:
            if year:
                created_at = repo["created_at"]
                if created_at.startswith(str(year)):
                    total_stars += repo["stargazers_count"]
            else:
                total_stars += repo["stargazers_count"]

        return total_stars

    def get_total_contributions(self, username, year=None):
        url = f"{self.graph_url}"
        headers = {"Authorization": f"bearer {self.token}"}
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
        variables = {
            "username": username,
            "from": f"{year}-01-01T00:00:00Z" if year else None,
            "to": f"{year}-12-31T23:59:59Z" if year else None,
        }
        response = requests.post(url, json={"query": query, "variables": variables}, headers=headers)
        data = response.json()
        return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]

    def get_contribution_calendar(self, username, year=None):
        url = f"{self.graph_url}"
        headers = {"Authorization": f"bearer {self.token}"}
        query = """
        query($username: String!, $from: DateTime, $to: DateTime)
        {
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
        variables = {
            "username": username,
            "from": f"{year}-01-01T00:00:00Z" if year else None,
            "to": f"{year}-12-31T23:59:59Z" if year else None,
        }
        response = requests.post(url, json={"query": query, "variables": variables}, headers=headers)
        data = response.json()
        weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        contribution_calendar = []
        for week in weeks:
            for day in week["contributionDays"]:
                contribution_calendar.append({
                    "date": day["date"],
                    "contributionCount": day["contributionCount"]
                })
        return contribution_calendar

    def calculate_longest_streak(self, contribution_calendar):
        longest_streak = 0
        current_streak = 0

        for day in contribution_calendar:
            if day["contributionCount"] > 0:
                current_streak += 1
                longest_streak = max(longest_streak, current_streak)
            else:
                current_streak = 0

        return longest_streak

    def calculate_longest_inactivity(self, contribution_calendar):
        longest_inactivity = 0
        current_inactivity = 0

        for day in contribution_calendar:
            if day["contributionCount"] == 0:
                current_inactivity += 1
                longest_inactivity = max(longest_inactivity, current_inactivity)
            else:
                current_inactivity = 0

        return longest_inactivity

    def calculate_average_contributions(self, contribution_calendar):
        total_contributions = sum(day["contributionCount"] for day in contribution_calendar)
        total_days = len(contribution_calendar)
        average_contributions = total_contributions / total_days if total_days > 0 else 0
        return average_contributions

    def calculate_average_inactivity(self, contribution_calendar):
        total_inactivity = sum(1 for day in contribution_calendar if day["contributionCount"] == 0)
        total_days = len(contribution_calendar)
        average_inactivity = total_inactivity / total_days if total_days > 0 else 0
        return average_inactivity

    def calculate_contribution_percentage(self, contribution_calendar):
        total_contributions = sum(day["contributionCount"] for day in contribution_calendar)
        total_days = len(contribution_calendar)
        contribution_percentage = (total_contributions / total_days) * 100 if total_days > 0 else 0
        return contribution_percentage

    def calculate_inactivity_percentage(self, contribution_calendar):
        total_inactivity = sum(1 for day in contribution_calendar if day["contributionCount"] == 0)
        total_days = len(contribution_calendar)
        inactivity_percentage = (total_inactivity / total_days) * 100 if total_days > 0 else 0
        return inactivity_percentage

    def calculate_most_active_month(self, contribution_calendar):
        monthly_contributions = {}
        for day in contribution_calendar:
            month = day["date"][:7]  # Extract year-month from date
            monthly_contributions[month] = monthly_contributions.get(month, 0) + day["contributionCount"]

        most_active_month = max(monthly_contributions, key=monthly_contributions.get)
        return most_active_month, monthly_contributions[most_active_month]

    def calculate_most_active_day(self, contribution_calendar):
        daily_contributions = {}
        for day in contribution_calendar:
            date = day["date"]
            daily_contributions[date] = daily_contributions.get(date, 0) + day["contributionCount"]

        most_active_day = max(daily_contributions, key=daily_contributions.get)
        return most_active_day, daily_contributions[most_active_day]