"""Resume content analysis using AI."""

from saac_pipeline.models import Role, AnalysisResult
from saac_pipeline.utils import setup_logging
from .gemini_client import GeminiClient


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
        
        prompt = f"""Analyze this {role.value.lower()}'s resume text. Extract and summarize:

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
