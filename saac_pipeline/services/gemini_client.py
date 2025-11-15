"""AI analysis modules using Gemini API."""

import asyncio
import json
import logging
from typing import Dict, List, Optional, Any
import aiohttp
from datetime import datetime

from saac_pipeline.models import (
    CandidateData, AnalysisResult, ScoringRubric, RubricCategory, 
    CandidateReport, Role, GitHubRepoInfo
)
from saac_pipeline.config import config
from saac_pipeline.utils import setup_logging, extract_github_username


class GeminiClient:
    """Client for Google's Gemini AI API."""
    
    def __init__(self):
        self.logger = setup_logging()
        self.api_key = config.settings.gemini_api_key
        # Use the v1beta endpoint which supports the latest models
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"
        
    async def generate_content(
        self,
        prompt: str,
        model: str = "gemini-1.5-flash-latest", # Default to a reliable and recent model
        temperature: float = 0.7,
        max_tokens: int = 8000 # Increased token limit for more detailed reports
    ) -> Optional[str]:
        """Generate content using Gemini API, with model fallback and retry logic."""
        
        # A focused list of models to try
        models_to_try = [model, "gemini-pro"]

        for model_to_try in models_to_try:
            # Construct the URL for the generateContent method
            url = f"{self.base_url}/models/{model_to_try}:generateContent"
            
            for attempt in range(3): # 3 retries per model
                headers = {"Content-Type": "application/json"}
                
                data = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": temperature,
                        "maxOutputTokens": max_tokens,
                        "topP": 0.8,
                        "topK": 40
                    }
                }

                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            url,
                            headers=headers,
                            params={"key": self.api_key},
                            json=data
                        ) as response:
                            if response.status == 200:
                                result = await response.json()
                                if "candidates" in result and result["candidates"]:
                                    content = result["candidates"][0]["content"]["parts"][0]["text"]
                                    self.logger.info(f"Successfully generated content with model: {model_to_try}")
                                    return content.strip()
                                self.logger.warning(f"Successful response from {model_to_try} but no content found.")
                                break

                            elif response.status == 429:  # Rate limited
                                wait_time = (2 ** attempt) * 2
                                self.logger.warning(
                                    f"Rate limited on model {model_to_try} (attempt {attempt + 1}/3). "
                                    f"Retrying in {wait_time}s."
                                )
                                await asyncio.sleep(wait_time)
                                continue

                            elif response.status == 404: # Model not found
                                self.logger.warning(f"Model {model_to_try} not found (404). Trying next model.")
                                break

                            else: # Other client/server errors
                                error_text = await response.text()
                                self.logger.error(
                                    f"Gemini API error with model {model_to_try} ({response.status}): {error_text}"
                                )
                                break
                except Exception as e:
                    self.logger.error(f"Exception calling Gemini API with model {model_to_try}: {e}")
                    break
            
        self.logger.error("Failed to get a successful response from any Gemini model after all retries.")
        return None


class RubricGenerator:
    """Generates scoring rubrics using AI."""
    
    def __init__(self):
        self.gemini = GeminiClient()
        self.logger = setup_logging()
    
    async def generate_rubric(self, role: Role, form_headers: List[str]) -> Optional[ScoringRubric]:
        """Generate a scoring rubric for a specific role."""
        
        if role == Role.DEVELOPER:
            relevant_headers = [h for h in form_headers if any(keyword in h.lower() for keyword in [
                'next.js', 'typescript', 'tailwind', 'git', 'api', 'database', 'auth',
                'project', 'github', 'team', 'rebasing', 'merge', 'workflow'
            ])]
        else:  # Designer
            relevant_headers = [h for h in form_headers if any(keyword in h.lower() for keyword in [
                'figma', 'ui', 'ux', 'design', 'prototype', 'responsive', 'portfolio',
                'project', 'developer', 'handoff', 'web technologies'
            ])]
        
        prompt = f"""Act as the hiring manager for the 'Student Academic Activities Council' (SAAC), a college club responsible for developing, designing, and managing the official college website.

We are screening {role.value if hasattr(role, 'value') else str(role)} applicants. Based on the form headers provided below, create a detailed marking scheme that totals **100 points**.

The scoring should be broken down into 4-5 key categories (e.g., 'Core Technical Skills', 'Project Portfolio & Proof of Work', 'Collaboration & Teamwork', 'Culture Fit & Motivation').

Form Headers for {role.value if hasattr(role, 'value') else str(role)}:
{chr(10).join(f'- {header}' for header in relevant_headers)}

The output **must** be a valid JSON object that defines the categories, their point-weighting, and what to look for in each category to assign a low, medium, or high score.

Required JSON format:
{{
  "total_points": 100,
  "role": "{role.value if hasattr(role, 'value') else str(role)}",
  "categories": {{
    "category_key": {{
      "name": "Category Display Name",
      "points": 30,
      "scoring_guide": "Detailed description of what to look for and how to score this category. Include specific criteria for low (0-30%), medium (31-70%), and high (71-100%) scores."
    }}
  }}
}}

Ensure the categories sum to exactly 100 points and provide comprehensive scoring guidelines."""

        response = await self.gemini.generate_content(prompt, temperature=0.3)
        
        if response:
            try:
                # Extract JSON from response
                json_start = response.find('{')
                json_end = response.rfind('}') + 1
                
                if json_start != -1 and json_end != -1:
                    json_str = response[json_start:json_end]
                    rubric_data = json.loads(json_str)
                    
                    # Convert to ScoringRubric object
                    categories = {}
                    for key, cat_data in rubric_data.get("categories", {}).items():
                        categories[key] = RubricCategory(
                            name=cat_data["name"],
                            points=cat_data["points"],
                            scoring_guide=cat_data["scoring_guide"]
                        )
                    
                    rubric = ScoringRubric(
                        total_points=rubric_data.get("total_points", 100),
                        role=role,
                        categories=categories
                    )
                    
                    if rubric.validate_total_points():
                        self.logger.info(f"Generated rubric for {role.value if hasattr(role, 'value') else str(role)} with {len(categories)} categories")
                        return rubric
                    else:
                        self.logger.error(f"Rubric points don't sum to 100 for {role.value if hasattr(role, 'value') else str(role)}")
                        return None
                        
            except json.JSONDecodeError as e:
                self.logger.error(f"Failed to parse rubric JSON: {e}")
                self.logger.debug(f"Response was: {response}")
                return None
        
        return None


class ResumeAnalyzer:
    """Analyzes resume content."""
    
    def __init__(self):
        self.gemini = GeminiClient()
        self.logger = setup_logging()
    
    async def analyze_resume(self, resume_text: str, role: Role) -> AnalysisResult:
        """Analyze resume content for relevant skills and experience."""
        
        if role == Role.DEVELOPER:
            focus_areas = "Next.js, React, TypeScript, TailwindCSS, backend technologies, databases, CI/CD, internships, major projects"
        else:
            focus_areas = "Figma, Sketch, Adobe XD, UI design, UX research, prototyping, design systems, internships, major projects"
        
        prompt = f"""Analyze this {(role.value if hasattr(role, 'value') else str(role)).lower()}'s resume text. Extract and summarize:

1. Technologies matching our stack: {focus_areas}
2. Other relevant skills for web development/design
3. Internship or major project experience
4. Overall experience level and quality

Resume Text:
{resume_text}

Provide analysis in this format:
MATCHING_SKILLS: List specific technologies/tools mentioned that match our requirements
OTHER_SKILLS: List other relevant technical skills
EXPERIENCE: Summarize internships, major projects, or professional experience
STRENGTHS: Key strengths based on resume content
WEAKNESSES: Any gaps or concerns
OVERALL_ASSESSMENT: Brief overall evaluation (1-2 sentences)

Keep the analysis factual and specific to what's mentioned in the resume."""
        
        response = await self.gemini.generate_content(prompt, temperature=0.5)
        
        if response:
            return AnalysisResult(
                aspect="resume_analysis",
                summary=response,
                strengths=[],  # Could parse these from structured response
                weaknesses=[],
                evidence={"resume_length": len(resume_text)}
            )
        else:
            return AnalysisResult(
                aspect="resume_analysis",
                summary="Failed to analyze resume content",
                strengths=[],
                weaknesses=["Resume analysis failed"],
                evidence={}
            )


class GitHubAnalyzer:
    """Analyzes GitHub profiles and repositories."""
    
    def __init__(self):
        self.gemini = GeminiClient()
        self.logger = setup_logging()
        self.github_token = config.settings.github_token
    
    async def fetch_github_data(self, username: str) -> Dict[str, Any]:
        """Fetch GitHub profile data via API."""
        if not self.github_token:
            self.logger.warning("No GitHub token provided, using public API with rate limits")
        
        headers = {}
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
        username = extract_github_username(github_url)
        
        if not username:
            return AnalysisResult(
                aspect="github_analysis",
                summary="Invalid GitHub URL provided",
                weaknesses=["Invalid or missing GitHub profile"],
                evidence={"url": github_url}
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
        
        prompt = f"""Analyze this {(role.value if hasattr(role, 'value') else str(role)).lower()}'s GitHub profile data. Assess:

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
RELEVANT_PROJECTS: List projects that are relevant to {(role.value if hasattr(role, 'value') else str(role)).lower()} role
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


class ProjectAnalyzer:
    """Analyzes project descriptions and complexity."""
    
    def __init__(self):
        self.gemini = GeminiClient()
        self.logger = setup_logging()
    
    async def analyze_project(self, project_description: str, role: Role) -> AnalysisResult:
        """Analyze a project description for complexity and candidate's role."""
        
        if not project_description or len(project_description.strip()) < 10:
            return AnalysisResult(
                aspect="project_analysis",
                summary="No meaningful project description provided",
                weaknesses=["Missing or inadequate project description"],
                evidence={"description_length": len(project_description)}
            )
        
        prompt = f"""Analyze this candidate's project description for a {(role.value if hasattr(role, 'value') else str(role)).lower()} position. Evaluate:

1. **Technical Complexity:** How difficult does the tech stack and implementation sound?
2. **Candidate's Role:** Did they lead, work solo, or just contribute? What was their specific involvement?
3. **Problem Solving:** Did they clearly articulate a challenge and their solution approach?
4. **Impact & Scale:** What was the scope and impact of the project?

Project Description:
{project_description}

Provide analysis in this format:
COMPLEXITY_ASSESSMENT: Rate the technical complexity (1-5) and explain why
CANDIDATE_ROLE: What the candidate actually did vs what they claim
PROBLEM_SOLVING: Evidence of analytical thinking and solution approach
TECHNICAL_STACK: Assessment of the technologies used and their appropriateness
STRENGTHS: What the candidate did well in this project
WEAKNESSES: Gaps, unclear explanations, or concerns
CREDIBILITY: Does the description sound authentic and detailed enough?
OVERALL_SCORE: Rate the project from 1-10 with justification"""

        response = await self.gemini.generate_content(prompt, temperature=0.5)
        
        evidence = {
            "description_length": len(project_description),
            "mentions_github": "github" in project_description.lower(),
            "mentions_demo": any(word in project_description.lower() for word in ["demo", "live", "deployed", "website"]),
            "tech_keywords": len([word for word in ["react", "nextjs", "typescript", "api", "database", "figma", "design"] if word in project_description.lower()])
        }
        
        if response:
            return AnalysisResult(
                aspect="project_analysis",
                summary=response,
                evidence=evidence
            )
        else:
            return AnalysisResult(
                aspect="project_analysis", 
                summary="Failed to analyze project description",
                weaknesses=["Project analysis failed"],
                evidence=evidence
            )


class CollaborationAnalyzer:
    """Analyzes collaboration and teamwork potential."""
    
    def __init__(self):
        self.gemini = GeminiClient()
        self.logger = setup_logging()
    
    async def analyze_collaboration(self, candidate: CandidateData) -> AnalysisResult:
        """Analyze collaboration potential based on Git knowledge and team experience."""
        
        if candidate.role == Role.DEVELOPER:
            team_experience = candidate.team_git_experience or "Not specified"
            workflow_description = candidate.git_workflow_description or "Not provided"
            git_ratings = {
                "Rebasing": candidate.rebasing_rating or 0,
                "Squashing": candidate.squashing_rating or 0,  
                "Merge Conflicts": candidate.merge_conflicts_rating or 0,
                "Git Flow": candidate.git_flow_rating or 0
            }
            
            prompt = f"""Assess this developer candidate's collaboration potential based on their Git knowledge and team experience.

Team Experience: {team_experience}
Team Workflow Description: {workflow_description}

Git Concept Ratings (1-5):
{json.dumps(git_ratings, indent=2)}

Evaluate:
1. **Git Proficiency:** How well do they understand collaborative Git workflows?
2. **Team Experience:** Do they have meaningful team development experience?
3. **Communication:** Can they clearly explain technical workflows?
4. **Readiness:** Are they prepared for team-based development?

Provide analysis in this format:
GIT_PROFICIENCY: Assessment of their Git knowledge based on self-ratings
TEAM_EXPERIENCE: Evaluation of their team development background
WORKFLOW_UNDERSTANDING: How well they understand collaborative processes
COMMUNICATION_SKILLS: Based on how they explain their experience
READINESS_SCORE: Rate 1-10 for team collaboration readiness
STRENGTHS: Positive aspects for team collaboration
CONCERNS: Potential issues or gaps
RECOMMENDATIONS: What they should improve before joining a team"""

        else:  # Designer
            worked_with_devs = candidate.worked_with_developers or "Not specified"
            handoff_process = candidate.design_handoff_process or "Not provided" 
            web_tech_understanding = candidate.web_tech_understanding or "Not specified"
            
            prompt = f"""Assess this designer candidate's collaboration potential with developers.

Worked with Developers: {worked_with_devs}
Design Handoff Process: {handoff_process}
Understands Web Technologies: {web_tech_understanding}

Evaluate:
1. **Developer Collaboration:** Experience working with development teams
2. **Handoff Skills:** Understanding of design-to-development workflows  
3. **Technical Awareness:** Knowledge of web technologies and constraints
4. **Communication:** Ability to explain design decisions to technical teams

Provide analysis in this format:
DEVELOPER_EXPERIENCE: Assessment of their collaboration with developers
HANDOFF_SKILLS: How well they understand design-to-dev processes
TECHNICAL_UNDERSTANDING: Their grasp of web technologies and limitations
COMMUNICATION_ABILITY: Based on their explanations
COLLABORATION_SCORE: Rate 1-10 for designer-developer collaboration
STRENGTHS: Positive aspects for team collaboration
CONCERNS: Potential issues or knowledge gaps
RECOMMENDATIONS: Areas for improvement in technical collaboration"""
        
        response = await self.gemini.generate_content(prompt, temperature=0.5)
        
        evidence = {}
        if candidate.role == Role.DEVELOPER:
            evidence = {
                "has_team_experience": "yes" in team_experience.lower() if team_experience else False,
                "git_ratings_average": sum(git_ratings.values()) / len(git_ratings),
                "workflow_described": len(workflow_description) > 10 if workflow_description else False
            }
        else:
            evidence = {
                "worked_with_devs": "yes" in worked_with_devs.lower() if worked_with_devs else False,
                "has_handoff_process": len(handoff_process) > 10 if handoff_process else False,
                "understands_web_tech": "yes" in web_tech_understanding.lower() if web_tech_understanding else False
            }
        
        if response:
            return AnalysisResult(
                aspect="collaboration_analysis",
                summary=response,
                evidence=evidence
            )
        else:
            return AnalysisResult(
                aspect="collaboration_analysis",
                summary="Failed to analyze collaboration potential",
                weaknesses=["Collaboration analysis failed"],
                evidence=evidence
            )
