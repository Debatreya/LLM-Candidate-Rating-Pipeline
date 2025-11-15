"""Project description analysis using AI."""

from saac_pipeline.models import Role, AnalysisResult
from saac_pipeline.utils import setup_logging
from .gemini_client import GeminiClient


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
        
        prompt = f"""Analyze this candidate's project description for a {role.value.lower()} position. 

**IMPORTANT:** Give credit for detailed, well-articulated project descriptions. A long, detailed description should score higher than a brief one, even if the technical complexity is similar.

Evaluate:
1. **Technical Complexity:** How difficult does the tech stack and implementation sound?
2. **Candidate's Role:** Did they lead, work solo, or just contribute? What was their specific involvement?
3. **Problem Solving:** Did they clearly articulate a challenge and their solution approach?
4. **Impact & Scale:** What was the scope and impact of the project?
5. **Detail Quality:** How thorough and well-explained is their description?

Project Description ({len(project_description)} characters):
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
