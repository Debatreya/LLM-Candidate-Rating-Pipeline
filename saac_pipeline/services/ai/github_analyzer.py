"""GitHub profile and repository analysis using AI."""

import json
from typing import Dict, List, Optional, Any
import aiohttp

from saac_pipeline.models import Role, AnalysisResult, GitHubRepoInfo
from saac_pipeline.config import config
from saac_pipeline.utils import setup_logging, extract_github_username, normalize_github_url
from .gemini_client import GeminiClient


class GitHubAnalyzer:
    """Analyzes GitHub profiles and repositories."""
    
    def __init__(self):
        self.gemini = GeminiClient()
        self.logger = setup_logging()
        # Use GitHub token for higher rate limits (5000 requests/hour)
        self.github_token = config.settings.github_token
        if self.github_token:
            self.logger.info("Using GitHub API with authentication (5000 requests/hour)")
        else:
            self.logger.warning("No GitHub token - using public API (60 requests/hour)")
    
    async def fetch_github_data(self, username: str) -> Dict[str, Any]:
        """Fetch GitHub profile data via API."""
        
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "SAAC-Pipeline/1.0"
        }
        
        # Add authorization header if token is available
        if self.github_token:
            headers["Authorization"] = f"token {self.github_token}"
        
        try:
            async with aiohttp.ClientSession() as session:
                # Get user profile
                user_url = f"https://api.github.com/users/{username}"
                async with session.get(user_url, headers=headers) as response:
                    if response.status != 200:
                        return {"error": f"User not found or API error: {response.status}"}
                    
                    user_data = await response.json()
                
                # Get repositories
                repos_url = f"https://api.github.com/users/{username}/repos?sort=updated&per_page=50"
                async with session.get(repos_url, headers=headers) as response:
                    if response.status == 200:
                        repos_data = await response.json()
                    else:
                        repos_data = []
                
                return {
                    "user": user_data,
                    "repositories": repos_data
                }
                
        except Exception as e:
            self.logger.error(f"Error fetching GitHub data for {username}: {e}")
            return {"error": str(e)}
    
    def parse_repos_data(self, repos_data: List[Dict]) -> List[GitHubRepoInfo]:
        """Parse repositories data into structured format."""
        repos = []
        
        for repo in repos_data:
            repo_info = GitHubRepoInfo(
                name=repo.get("name", ""),
                description=repo.get("description", ""),
                language=repo.get("language", ""),
                stars=repo.get("stargazers_count", 0),
                forks=repo.get("forks_count", 0),
                last_updated=repo.get("updated_at", ""),
                topics=repo.get("topics", [])
            )
            repos.append(repo_info)
        
        return repos
    
    async def analyze_github_profile(self, github_url: str, role: Role) -> AnalysisResult:
        """Analyze GitHub profile for relevant projects and activity."""
        # First try to normalize the URL in case it's just a username
        normalized_url = normalize_github_url(github_url)
        if normalized_url:
            github_url = normalized_url
        
        username = extract_github_username(github_url)
        
        if not username:
            return AnalysisResult(
                aspect="github_analysis",
                summary="Invalid GitHub URL or username provided",
                weaknesses=["Invalid or missing GitHub profile"],
                evidence={"original_input": github_url, "normalized_url": normalized_url}
            )
        
        github_data = await self.fetch_github_data(username)
        
        if "error" in github_data:
            return AnalysisResult(
                aspect="github_analysis",
                summary=f"Could not access GitHub profile: {github_data['error']}",
                weaknesses=["GitHub profile inaccessible"],
                evidence={"error": github_data["error"]}
            )
        
        repos = self.parse_repos_data(github_data.get("repositories", []))
        user_data = github_data.get("user", {})
        
        # Prepare data for AI analysis
        repos_summary = []
        for repo in repos[:20]:  # Limit to top 20 repos
            repos_summary.append({
                "name": repo.name,
                "description": repo.description or "No description",
                "language": repo.language or "Unknown",
                "stars": repo.stars,
                "topics": repo.topics
            })
        
        if role == Role.DEVELOPER:
            focus_keywords = "web development, React, Next.js, TypeScript, JavaScript, full-stack, API, database"
        else:
            focus_keywords = "design, UI, UX, frontend, web design, user interface"
        
        prompt = f"""Analyze this {role.value.lower()}'s GitHub profile data. Assess:

1. **Activity:** Is the profile active with recent commits?
2. **Relevance:** Are the projects relevant to {focus_keywords}?
3. **Quality:** Do the repos have good documentation, are they original projects vs forks?
4. **Skills Demonstrated:** What technical skills can be inferred from the repositories?

GitHub Profile Data:
Username: {username}
Public Repositories: {user_data.get('public_repos', 0)}
Followers: {user_data.get('followers', 0)}
Following: {user_data.get('following', 0)}
Account Created: {user_data.get('created_at', 'Unknown')}

Top Repositories:
{json.dumps(repos_summary, indent=2)}

Provide analysis in this format:
ACTIVITY_LEVEL: Assessment of recent activity and engagement
RELEVANT_PROJECTS: List projects that are relevant to {role.value.lower()} role
PROJECT_QUALITY: Assessment of project quality, documentation, and originality
DEMONSTRATED_SKILLS: Technical skills evident from the repositories
STRENGTHS: Key positive aspects
CONCERNS: Any red flags or areas of concern
OVERALL_SCORE: Rate from 1-10 with brief justification"""

        response = await self.gemini.generate_content(prompt, temperature=0.5)
        
        evidence = {
            "username": username,
            "public_repos": user_data.get('public_repos', 0),
            "followers": user_data.get('followers', 0),
            "account_age": user_data.get('created_at', ''),
            "top_languages": list(set(repo.language for repo in repos if repo.language))[:10]
        }
        
        if response:
            return AnalysisResult(
                aspect="github_analysis",
                summary=response,
                evidence=evidence
            )
        else:
            return AnalysisResult(
                aspect="github_analysis",
                summary="GitHub profile exists but analysis failed",
                evidence=evidence
            )
