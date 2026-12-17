from datetime import date
from urllib.parse import quote

import requests


class GitHubREST:
    """Fetch GitHub data needed to build a Wrapped report."""

    def __init__(self, token: str):
        self.base_url = "https://api.github.com"
        self.graph_url = f"{self.base_url}/graphql"
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            }
        )

    def _graphql(self, query: str, variables: dict) -> dict:
        response = self.session.post(
            self.graph_url, json={"query": query, "variables": variables}
        )
        response.raise_for_status()
        payload = response.json()

        if payload.get("errors"):
            messages = "; ".join(error["message"] for error in payload["errors"])
            raise RuntimeError(f"GitHub GraphQL request failed: {messages}")

        return payload["data"]

    def get_all_pages(self, url: str, params: dict | None = None) -> list:
        """Retrieve every page from a paginated GitHub REST endpoint."""
        results = []
        page_params = dict(params or {})
        page_params["per_page"] = 100
        page_params["page"] = 1

        while True:
            response = self.session.get(url, params=page_params)
            response.raise_for_status()
            page = response.json()

            if not isinstance(page, list):
                raise ValueError(f"Expected a list response from {url}")

            results.extend(page)
            if len(page) < page_params["per_page"]:
                return results

            page_params["page"] += 1

    def get_user_info(self, username: str) -> dict:
        url = f"{self.base_url}/users/{quote(username, safe='')}"
        response = self.session.get(url)
        response.raise_for_status()
        return response.json()

    def get_wrapped_data(
        self,
        username: str,
        year: int,
        end_date: date | None = None,
        previous_end_date: date | None = None,
    ) -> dict:
        """Fetch yearly contributions and accessible repositories in few requests."""
        query = """
        query(
            $username: String!
            $from: DateTime!
            $to: DateTime!
            $previousFrom: DateTime!
            $previousTo: DateTime!
            $cursor: String
        ) {
            user(login: $username) {
                current: contributionsCollection(from: $from, to: $to) {
                    contributionCalendar {
                        totalContributions
                        weeks {
                            contributionDays {
                                date
                                contributionCount
                            }
                        }
                    }
                }
                previous: contributionsCollection(
                    from: $previousFrom
                    to: $previousTo
                ) {
                    contributionCalendar {
                        totalContributions
                    }
                }
            }
            viewer {
                repositories(
                    first: 100
                    after: $cursor
                    affiliations: [OWNER, COLLABORATOR, ORGANIZATION_MEMBER]
                    orderBy: {field: UPDATED_AT, direction: DESC}
                ) {
                    nodes {
                        name
                        nameWithOwner
                        owner { login __typename }
                        createdAt
                        pushedAt
                        isFork
                        stargazerCount
                        forkCount
                        languages(first: 100, orderBy: {field: SIZE, direction: DESC}) {
                            edges {
                                size
                                node { name }
                            }
                            pageInfo { hasNextPage }
                        }
                    }
                    pageInfo {
                        hasNextPage
                        endCursor
                    }
                }
            }
        }
        """

        end_date = end_date or date(year, 12, 31)
        previous_end_date = previous_end_date or date(year - 1, 12, 31)
        from_date = f"{year}-01-01T00:00:00Z"
        to_date = f"{end_date.isoformat()}T23:59:59Z"
        previous_from_date = f"{year - 1}-01-01T00:00:00Z"
        previous_to_date = f"{previous_end_date.isoformat()}T23:59:59Z"
        cursor = None
        repositories = []
        contributions = None
        previous_contributions = None

        while True:
            data = self._graphql(
                query,
                {
                    "username": username,
                    "from": from_date,
                    "to": to_date,
                    "previousFrom": previous_from_date,
                    "previousTo": previous_to_date,
                    "cursor": cursor,
                },
            )
            user = data["user"]
            if user is None:
                raise ValueError(f"GitHub user '{username}' was not found")

            if contributions is None:
                contributions = user["current"]["contributionCalendar"]
                previous_contributions = user["previous"][
                    "contributionCalendar"
                ]["totalContributions"]

            repo_connection = data["viewer"]["repositories"]
            repositories.extend(repo_connection["nodes"])
            page_info = repo_connection["pageInfo"]
            if not page_info["hasNextPage"]:
                break
            cursor = page_info["endCursor"]

        for repository in repositories:
            languages = repository["languages"]
            if languages["pageInfo"]["hasNextPage"]:
                owner, name = repository["nameWithOwner"].split("/", 1)
                url = (
                    f"{self.base_url}/repos/{quote(owner, safe='')}/"
                    f"{quote(name, safe='')}/languages"
                )
                response = self.session.get(url)
                response.raise_for_status()
                repository["languageBytes"] = response.json()
            else:
                repository["languageBytes"] = {
                    edge["node"]["name"]: edge["size"]
                    for edge in languages["edges"]
                }

        calendar = [
            {
                "date": day["date"],
                "count": day["contributionCount"],
            }
            for week in contributions["weeks"]
            for day in week["contributionDays"]
        ]

        return {
            "contributions": contributions["totalContributions"],
            "previous_contributions": previous_contributions,
            "contribution_calendar": calendar,
            "repositories": repositories,
        }

    def get_lines_changed(
        self,
        username: str,
        repositories: list,
        year: int,
        end_date: date | None = None,
    ) -> dict:
        """Fetch year-filtered commits and retrieve their stats in batches."""
        since = f"{year}-01-01T00:00:00Z"
        end_date = end_date or date(year, 12, 31)
        until = f"{end_date.isoformat()}T23:59:59Z"
        commit_node_ids = []
        daily_commits = {}

        for repository in repositories:
            owner, name = repository["nameWithOwner"].split("/", 1)
            url = (
                f"{self.base_url}/repos/{quote(owner, safe='')}/"
                f"{quote(name, safe='')}/commits"
            )
            try:
                commits = self.get_all_pages(
                    url,
                    {
                        "author": username,
                        "since": since,
                        "until": until,
                    },
                )
            except requests.HTTPError as error:
                response = error.response
                if response is None or response.status_code != 409:
                    raise
                error_data = response.json()
                if (
                    not isinstance(error_data, dict)
                    or error_data.get("message") != "Git Repository is empty."
                ):
                    raise
                continue

            for commit in commits:
                commit_date = commit["commit"]["author"]["date"]
                if (
                    commit_date.startswith(str(year))
                    and commit_date[:10] <= end_date.isoformat()
                ):
                    commit_node_ids.append(commit["node_id"])
                    commit_day = commit_date[:10]
                    daily_commits[commit_day] = daily_commits.get(commit_day, 0) + 1

        additions = 0
        deletions = 0
        stats_query = """
        query($ids: [ID!]!) {
            nodes(ids: $ids) {
                ... on Commit {
                    additions
                    deletions
                }
            }
        }
        """

        for start in range(0, len(commit_node_ids), 100):
            batch = commit_node_ids[start : start + 100]
            nodes = self._graphql(stats_query, {"ids": batch})["nodes"]
            if any(node is None for node in nodes):
                raise RuntimeError("GitHub did not return stats for every commit")

            additions += sum(node["additions"] for node in nodes)
            deletions += sum(node["deletions"] for node in nodes)

        return {
            "commits": len(commit_node_ids),
            "lines_added": additions,
            "lines_removed": deletions,
            "net_lines": additions - deletions,
            "daily_commits": [
                {"date": day, "count": count}
                for day, count in sorted(daily_commits.items())
            ],
        }
