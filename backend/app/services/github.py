"""GitHub profile analysis using the public REST API. Scoring is deterministic."""
import re
from collections import Counter
from datetime import datetime, timezone

import httpx

from ..config import get_settings

API = "https://api.github.com"
USERNAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


class GitHubError(RuntimeError):
    def __init__(self, message: str, status: int = 502):
        super().__init__(message)
        self.status = status


def _headers():
    h = {"Accept": "application/vnd.github+json", "User-Agent": "career-ai-platform"}
    token = get_settings().github_token
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _get(client: httpx.Client, path: str, **params):
    try:
        r = client.get(f"{API}{path}", params=params, headers=_headers(), timeout=15)
    except httpx.HTTPError as exc:
        raise GitHubError("Could not reach the GitHub API.") from exc
    if r.status_code == 404:
        return None
    if r.status_code in (403, 429):
        raise GitHubError("GitHub API rate limit reached. Set GITHUB_TOKEN on the server or try later.", 429)
    if r.status_code >= 400:
        raise GitHubError(f"GitHub API error ({r.status_code}).")
    return r.json()


def analyze(username: str, client: httpx.Client | None = None) -> dict:
    if not USERNAME_RE.match(username or ""):
        raise GitHubError("Invalid GitHub username.", 422)
    own = client is None
    client = client or httpx.Client()
    try:
        user = _get(client, f"/users/{username}")
        if user is None:
            raise GitHubError(f"GitHub user '{username}' not found.", 404)
        repos = _get(client, f"/users/{username}/repos", per_page=100, sort="pushed") or []
        own_repos = [r for r in repos if not r.get("fork")]
        now = datetime.now(timezone.utc)

        def age_days(ts):
            return (now - datetime.fromisoformat(ts.replace("Z", "+00:00"))).days if ts else 9999

        # README check for the 8 most recently pushed original repos
        readme_info = []
        for r in own_repos[:8]:
            rd = _get(client, f"/repos/{username}/{r['name']}/readme")
            size = rd.get("size", 0) if rd else 0
            readme_info.append({"repo": r["name"], "has_readme": rd is not None, "readme_bytes": size,
                                "quality": "good" if size >= 1500 else "short" if size > 0 else "missing"})
    finally:
        if own:
            client.close()

    langs = Counter(r["language"] for r in own_repos if r.get("language"))
    recent = [r for r in own_repos if age_days(r.get("pushed_at")) <= 90]
    stars = sum(r.get("stargazers_count", 0) for r in own_repos)
    described = sum(1 for r in own_repos if r.get("description"))
    topics = sum(1 for r in own_repos if r.get("topics"))
    readme_good = sum(1 for x in readme_info if x["quality"] == "good")
    readme_missing = [x["repo"] for x in readme_info if not x["has_readme"]]

    # score 0-100
    score = 0
    score += min(25, len(own_repos) * 2.5)                                  # volume (10 repos = full)
    score += min(20, 20 * len(recent) / max(1, min(len(own_repos), 5)))     # recent activity
    score += 25 * (readme_good / len(readme_info)) if readme_info else 0    # README quality
    score += 10 * (described / len(own_repos)) if own_repos else 0          # descriptions
    score += min(10, len(langs) * 2.5)                                      # language variety
    score += min(5, stars)                                                  # community signal
    score += 5 if user.get("bio") else 0
    score = round(min(100, score))

    suggestions = []
    if not own_repos:
        suggestions.append("No original public repositories yet — publish 2-3 projects relevant to your target role.")
    if readme_missing:
        suggestions.append(f"Add README files to: {', '.join(readme_missing[:5])}.")
    short = [x["repo"] for x in readme_info if x["quality"] == "short"]
    if short:
        suggestions.append(f"Expand short READMEs (what/why, tech stack, setup, screenshots): {', '.join(short[:5])}.")
    if own_repos and described < len(own_repos):
        suggestions.append("Add a one-line description to every repository.")
    if own_repos and topics < len(own_repos) / 2:
        suggestions.append("Add topics (e.g. fastapi, react, machine-learning) so projects are discoverable.")
    if own_repos and not recent:
        suggestions.append("No pushes in the last 90 days — commit regularly to show consistent activity.")
    if not user.get("bio"):
        suggestions.append("Add a profile bio and pin your best 4-6 repositories.")
    if len(langs) <= 1 and own_repos:
        suggestions.append("Projects use a narrow language range — add one in a complementary stack.")

    return {
        "username": username,
        "profile_url": user.get("html_url"),
        "name": user.get("name"),
        "bio": user.get("bio"),
        "followers": user.get("followers", 0),
        "public_repos": user.get("public_repos", 0),
        "original_repos": len(own_repos),
        "forked_repos": len(repos) - len(own_repos),
        "total_stars": stars,
        "recently_active_repos": len(recent),
        "languages": dict(langs.most_common()),
        "readme_review": readme_info,
        "top_repos": [
            {"name": r["name"], "description": r.get("description"), "language": r.get("language"), "stars": r.get("stargazers_count", 0),
             "last_push_days_ago": age_days(r.get("pushed_at")), "url": r.get("html_url")}
            for r in sorted(own_repos, key=lambda r: (-r.get("stargazers_count", 0), age_days(r.get("pushed_at"))))[:6]
        ],
        "portfolio_score": score,
        "suggestions": suggestions,
        "note": "README quality is judged only by length for the 8 most recent original repos; scores are heuristics.",
    }
