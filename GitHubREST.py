import requests

class GitHubREST:
    def __init__(self, token):
        self.token = token
        self.base_url = "https://api.github.com"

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