"""Collaboration and teamwork analysis using AI."""

import json

from saac_pipeline.models import Role, AnalysisResult, CandidateData
from saac_pipeline.utils import setup_logging
from .gemini_client import GeminiClient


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
