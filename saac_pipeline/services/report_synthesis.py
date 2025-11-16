"""Report synthesis and generation."""

import json
from datetime import datetime
from typing import Dict, List, Optional
import logging

from saac_pipeline.models import (
    CandidateData, AnalysisResult, ScoringRubric, CandidateReport, 
    Role, ProcessingRecord, ProcessingStatus
)
from saac_pipeline.config import config
from saac_pipeline.utils import setup_logging
from saac_pipeline.services.ai import GeminiClient


class ReportSynthesizer:
    """Synthesizes analysis results into final reports."""
    
    def __init__(self, rubric: ScoringRubric):
        self.rubric = rubric
        self.gemini = GeminiClient()
        self.logger = setup_logging()
    
    async def synthesize_report(
        self,
        candidate: CandidateData,
        analysis_results: List[AnalysisResult],
        resume_text: Optional[str] = None
    ) -> CandidateReport:
        """Create final synthesized report from all analysis results."""
        
        start_time = datetime.now()
        
        # Prepare data for final synthesis
        analysis_summaries = {}
        for result in analysis_results:
            analysis_summaries[result.aspect] = result.summary
        
        # Get candidate's skill ratings
        skill_ratings = candidate.get_skill_ratings()
        
        # Create data sources tracking
        data_sources = self._create_data_sources_summary(candidate, analysis_results, resume_text)
        
        # Create final synthesis prompt
        synthesis_prompt = self._create_synthesis_prompt(
            candidate, analysis_summaries, skill_ratings, resume_text, data_sources
        )
        
        # Generate final report
        synthesis_response = await self.gemini.generate_content(
            synthesis_prompt, temperature=0.3, max_tokens=6000
        )
        
        if not synthesis_response:
            raise Exception("Failed to generate synthesis report")
        
        # Parse the response to extract structured data
        report_data = self._parse_synthesis_response(synthesis_response, candidate, data_sources)
        
        # Calculate processing duration
        processing_duration = (datetime.now() - start_time).total_seconds()
        report_data["processing_duration"] = processing_duration
        
        # Create final report
        report = CandidateReport(**report_data)
        
        return report
    
    def _create_synthesis_prompt(
        self,
        candidate: CandidateData,
        analysis_summaries: Dict[str, str],
        skill_ratings: Dict[str, int],
        resume_text: Optional[str],
        data_sources: Dict[str, str]
    ) -> str:
        """Create the final synthesis prompt."""
        
        rubric_json = {
            "total_points": self.rubric.total_points,
            "categories": {}
        }
        
        for key, category in self.rubric.categories.items():
            rubric_json["categories"][key] = {
                "name": category.name,
                "points": category.points,
                "scoring_guide": category.scoring_guide
            }
        
        # Check if resume was properly processed
        resume_processed = resume_text and len(resume_text.strip()) > 100
        
        prompt = f"""You are the final screening assistant for the SAAC. I am providing you with all data and AI-generated analysis for a single candidate. Your task is to synthesize everything into a final report with precise scoring.

**IMPORTANT SCORING GUIDELINES:**
- Use the FULL scoring range (0-100 points total)
- Most candidates should score between 30-80 points (avoid extreme low/high scores)
- Weight self-reported skills heavily when resume analysis is limited
- Give credit for detailed project descriptions and clear motivation
- {"RESUME WARNING: Resume processing failed or incomplete - rely heavily on form data" if not resume_processed else "Resume successfully processed"}

**SCORING RUBRIC (Strictly follow this):**
{json.dumps(rubric_json, indent=2)}

**CANDIDATE'S RAW DATA:**
- Name: {candidate.full_name}
- Roll Number: {candidate.roll_number}
- Role: {candidate.role.value}
- Motivation: {candidate.motivation}
- Time Commitment: {candidate.time_commitment}
- Email: {candidate.email}

**SELF-RATED SKILLS (Weight heavily if resume failed):**
{json.dumps(skill_ratings, indent=2)}

**PRE-ANALYSIS SUMMARIES:**
{json.dumps(analysis_summaries, indent=2)}

**DATA SOURCES STATUS:**
{json.dumps(data_sources, indent=2)}

**SCORING APPROACH:**
{"CRITICAL: Resume analysis failed - weight form responses at 70% and external analysis at 30%. Self-reported skills should be trusted unless contradicted by evidence." if not resume_processed else "Balance all sources of evidence equally"}

**SELF-REPORTED SKILLS ANALYSIS:**
{"IMPORTANT: Since resume processing failed, treat self-reported technical skills as primary evidence. A candidate rating themselves 4/5 in TypeScript, Git, APIs, Database should score well in technical categories unless other evidence contradicts this." if not resume_processed else "Use self-reported skills to validate other evidence sources."}

**INSTRUCTIONS:**
1. **CRITICAL**: Use the FULL 0-100 point range. Most qualified candidates should score 50-80 points.
2. **Self-Rated Skills**: Give significant weight to self-reported technical ratings. A candidate with 4/5 ratings should score well in technical categories.
3. **Form Data Priority**: When resume analysis is limited, prioritize detailed form responses, project descriptions, and self-ratings.
4. **Balanced Approach**: Consider ALL available evidence - form responses, GitHub analysis, project descriptions, motivation quality.
5. **Realistic Standards**: These are students, not senior developers. Adjust expectations accordingly.

**SCORING GUIDANCE:**
- Technical Skills: Self-ratings of 3-4/5 should get 60-80% of category points
- Project Portfolio: Detailed project descriptions (>100 words) should get substantial credit even without GitHub
- Motivation: Well-articulated responses (>100 words) showing clear understanding should score 70-90%
- Collaboration: Mix of Git knowledge ratings and team experience descriptions

**REQUIRED OUTPUT FORMAT (JSON):**
{{
    "final_score": [calculated total score],
    "category_scores": {{
        "category_key": [score for this category],
        ...
    }},
    "data_sources": {{
        "Resume": "Successfully analyzed: [brief summary]|Failed to process: [reason]|Not provided",
        "GitHub": "Successfully analyzed: [brief summary]|Profile inaccessible: [reason]|Not provided",
        "LinkedIn": "Successfully analyzed: [brief summary]|Profile inaccessible: [reason]|Not provided", 
        "Form Responses": "Comprehensive data provided|Limited responses|Incomplete data"
    }},
    "executive_summary": [
        "Bullet point 1 - key strength/weakness",
        "Bullet point 2 - another key insight", 
        "Bullet point 3 - final recommendation summary"
    ],
    "motivation_analysis": "Analysis of their motivation and cultural fit",
    "technical_analysis": "Analysis of their technical skills and competence",
    "project_analysis": "Analysis of their project portfolio and experience", 
    "collaboration_analysis": "Analysis of their collaboration and teamwork potential",
    "recommendation": "Strong Recommend for Interview|Borderline - Conditional Interview|Reject - Not a Fit",
    "red_flags": [
        "List any concerns or red flags",
        "Each as separate list item"
    ],
    "interview_questions": [
        "Personalized question 1 based on their specific background",
        "Personalized question 2 addressing any gaps or areas to probe",
        "Personalized question 3 to assess cultural fit"
    ],
    "scoring_justification": {{
        "category_key": "Detailed explanation of why this score was assigned based on evidence",
        ...
    }}
}}

Be thorough, fair, and evidence-based. Each score should be justified by specific evidence from the analysis."""

        return prompt
    
    def _create_data_sources_summary(
        self, 
        candidate: CandidateData, 
        analysis_results: List[AnalysisResult], 
        resume_text: Optional[str]
    ) -> Dict[str, str]:
        """Create a summary of what data sources were analyzed."""
        data_sources = {}
        
        # Resume Analysis
        if resume_text and len(resume_text.strip()) > 100:
            # Check if resume contains meaningful content
            if len(resume_text) > 500:
                data_sources["Resume"] = f"Successfully analyzed: {len(resume_text)} characters of resume content including experience and projects"
            else:
                data_sources["Resume"] = f"Partially processed: {len(resume_text)} characters, limited content available"
        else:
            data_sources["Resume"] = "Failed to process: Resume file may be corrupted, empty, or inaccessible"
        
        # GitHub Analysis
        github_analysis = next((r for r in analysis_results if r.aspect == "github_analysis"), None)
        if candidate.github_url:
            if github_analysis and "error" not in github_analysis.summary.lower():
                if "inaccessible" in github_analysis.summary.lower():
                    data_sources["GitHub"] = f"Profile inaccessible: {candidate.github_url} exists but may be private or empty"
                else:
                    data_sources["GitHub"] = f"Successfully analyzed: Profile activity and repositories from {candidate.github_url}"
            else:
                data_sources["GitHub"] = f"Analysis failed: Unable to access or analyze {candidate.github_url}"
        else:
            data_sources["GitHub"] = "Not provided: No GitHub URL submitted in application"
        
        # LinkedIn Analysis (currently not implemented but placeholder)
        if candidate.linkedin_url:
            data_sources["LinkedIn"] = f"Profile provided: {candidate.linkedin_url} (manual review recommended)"
        else:
            data_sources["LinkedIn"] = "Not provided: No LinkedIn URL submitted in application"
        
        # Form Responses Analysis
        response_quality = []
        if candidate.motivation and len(candidate.motivation) > 100:
            response_quality.append("detailed motivation")
        if (candidate.complex_project_description and len(candidate.complex_project_description) > 100) or \
           (candidate.best_project_description and len(candidate.best_project_description) > 100):
            response_quality.append("comprehensive project description")
        if candidate.additional_skills:
            response_quality.append("additional technical skills listed")
        if candidate.git_workflow_description:
            response_quality.append("team workflow described")
        
        if len(response_quality) >= 3:
            data_sources["Form Responses"] = f"Comprehensive data: {', '.join(response_quality)} plus complete skill ratings"
        elif len(response_quality) >= 1:
            data_sources["Form Responses"] = f"Adequate data: {', '.join(response_quality)} with self-reported skill ratings"
        else:
            data_sources["Form Responses"] = "Limited data: Basic information and skill ratings only"
        
        return data_sources
    
    def _parse_synthesis_response(
        self, response: str, candidate: CandidateData, data_sources: Dict[str, str]
    ) -> Dict:
        """Parse the synthesis response into structured data."""
        
        try:
            # Try to extract JSON from the response
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            
            if json_start != -1 and json_end != -1:
                json_str = response[json_start:json_end]
                parsed_data = json.loads(json_str)
                
                # Validate required fields and add metadata
                report_data = {
                    "full_name": candidate.full_name,
                    "roll_number": candidate.roll_number,
                    "role": candidate.role,
                    "timestamp": candidate.timestamp,
                    "processed_at": datetime.now(),
                    "max_score": self.rubric.total_points,
                    "analysis_results": [],  # We'll populate this separately if needed
                }
                
                # Add parsed data
                report_data.update(parsed_data)
                
                # Ensure data_sources is included (use AI response or fallback to our analysis)
                if "data_sources" not in report_data:
                    report_data["data_sources"] = data_sources
                
                # Fix category scores if they contain objects with justifications
                if "category_scores" in report_data:
                    fixed_scores = {}
                    for key, value in report_data["category_scores"].items():
                        if isinstance(value, dict) and "score" in value:
                            # Extract just the numeric score from objects like {'score': 30, 'justification': '...'}
                            fixed_scores[key] = int(value["score"])
                        elif isinstance(value, (int, float)):
                            fixed_scores[key] = int(value)
                        else:
                            # Fallback: try to convert to int
                            try:
                                fixed_scores[key] = int(str(value).split()[0])  # Extract first number
                            except:
                                fixed_scores[key] = 0
                    report_data["category_scores"] = fixed_scores
                
                # Ensure scores are valid
                if "final_score" not in report_data:
                    report_data["final_score"] = sum(report_data.get("category_scores", {}).values())
                
                if "category_scores" not in report_data:
                    # Fallback scoring if AI didn't provide category breakdown
                    total_categories = len(self.rubric.categories)
                    avg_score_per_category = report_data["final_score"] / total_categories
                    report_data["category_scores"] = {
                        key: int(avg_score_per_category * cat.points / (self.rubric.total_points / total_categories))
                        for key, cat in self.rubric.categories.items()
                    }
                
                return report_data
                
        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse synthesis JSON: {e}")
        
        # Fallback: create basic report structure if parsing fails
        self.logger.warning(f"Using fallback report generation for {candidate.roll_number}")
        
        return self._create_fallback_report(candidate, response, data_sources)
    
    def _create_fallback_report(self, candidate: CandidateData, response: str, data_sources: Dict[str, str]) -> Dict:
        """Create a fallback report if AI response parsing fails."""
        
        # Enhanced scoring based on available data
        skill_ratings = candidate.get_skill_ratings()
        avg_skill_rating = sum(skill_ratings.values()) / len(skill_ratings) if skill_ratings else 2.5
        
        # More generous baseline scoring (30-70 range instead of 0-60)
        base_score = int(30 + (avg_skill_rating / 5) * 40)  # Start at 30, up to 70 from skills
        
        # Bonus points for detailed responses
        if candidate.motivation and len(candidate.motivation) > 100:
            base_score += 8
        elif candidate.motivation and len(candidate.motivation) > 50:
            base_score += 5
            
        # GitHub/Portfolio bonus
        if candidate.github_url or candidate.designer_portfolio_url:
            base_score += 7
            
        # Project description bonus 
        project_desc = candidate.complex_project_description or candidate.best_project_description or ""
        if len(project_desc) > 200:
            base_score += 12
        elif len(project_desc) > 100:
            base_score += 8
        elif len(project_desc) > 50:
            base_score += 5
            
        # Time commitment bonus
        if "20+" in str(candidate.time_commitment) or "15" in str(candidate.time_commitment):
            base_score += 5
        
        # Team experience bonus for developers
        if candidate.role == Role.DEVELOPER and candidate.team_git_experience:
            if "yes" in candidate.team_git_experience.lower():
                base_score += 8
        
        # Cap at reasonable range
        final_score = min(max(base_score, 25), 85)
        
        # Distribute score across categories
        category_scores = {}
        points_per_category = final_score / len(self.rubric.categories)
        
        for key, category in self.rubric.categories.items():
            category_scores[key] = int(points_per_category * (category.points / (self.rubric.total_points / len(self.rubric.categories))))
        
        return {
            "full_name": candidate.full_name,
            "roll_number": candidate.roll_number,
            "role": candidate.role,
            "timestamp": candidate.timestamp,
            "processed_at": datetime.now(),
            "final_score": final_score,
            "category_scores": category_scores,
            "max_score": self.rubric.total_points,
            "analysis_results": [],
            "data_sources": data_sources,
            "executive_summary": [
                f"Candidate scored {final_score}/{self.rubric.total_points} points",
                f"Average skill self-rating: {avg_skill_rating:.1f}/5",
                "Recommend manual review due to automated analysis limitations"
            ],
            "motivation_analysis": candidate.motivation[:200] + "..." if candidate.motivation else "No motivation provided",
            "technical_analysis": f"Self-reported skills average {avg_skill_rating:.1f}/5. Manual technical assessment recommended.",
            "project_analysis": "Project details available but require manual review.",
            "collaboration_analysis": "Collaboration potential needs manual assessment.",
            "recommendation": "Manual Review Required",
            "red_flags": ["Automated analysis incomplete - requires manual review"],
            "interview_questions": [
                f"Can you elaborate on your experience with {candidate.role.value.lower()} technologies?",
                "Tell us more about your most challenging project and your specific role in it.",
                "How do you see yourself contributing to SAAC's mission and goals?"
            ]
        }


class ReportManager:
    """Manages report generation and storage."""
    
    def __init__(self):
        self.logger = setup_logging()
    
    async def generate_and_save_report(
        self,
        candidate: CandidateData,
        analysis_results: List[AnalysisResult],
        rubric: ScoringRubric,
        resume_text: Optional[str] = None
    ) -> CandidateReport:
        """Generate a complete report and save it."""
        
        try:
            # Generate report
            synthesizer = ReportSynthesizer(rubric)
            report = await synthesizer.synthesize_report(
                candidate, analysis_results, resume_text
            )
            
            # Save report to file
            report_path = config.paths.get_report_path(candidate.roll_number, candidate.role.value)
            
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write(report.to_report_text())
            
            self.logger.info(f"Saved report for {candidate.roll_number} to {report_path}")
            
            return report
            
        except Exception as e:
            self.logger.error(f"Error generating report for {candidate.roll_number}: {e}")
            raise
    
    def create_processing_record(
        self,
        candidate: CandidateData,
        report: Optional[CandidateReport] = None,
        error: Optional[str] = None
    ) -> ProcessingRecord:
        """Create a processing record for tracking."""
        
        if report:
            status = ProcessingStatus.COMPLETED
            final_score = report.final_score
            error_message = None
        elif error:
            status = ProcessingStatus.FAILED
            final_score = 0
            error_message = error
        else:
            status = ProcessingStatus.PENDING
            final_score = 0
            error_message = None
        
        return ProcessingRecord(
            timestamp=candidate.timestamp,
            roll_number=candidate.roll_number,
            full_name=candidate.full_name,
            final_score=final_score,
            status=status,
            processed_at=datetime.now(),
            error_message=error_message
        )
