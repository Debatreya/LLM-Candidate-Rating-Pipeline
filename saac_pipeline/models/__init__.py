"""Data models for SAAC pipeline."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Union, Any
from dataclasses import dataclass, field

from pydantic import BaseModel, Field, field_validator


class Role(str, Enum):
    """Candidate role enumeration."""
    DEVELOPER = "Developer"
    DESIGNER = "Designer"


class ProcessingStatus(str, Enum):
    """Processing status enumeration."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class SkillRating(BaseModel):
    """Represents a skill with its proficiency rating."""
    name: str
    rating: int = Field(..., ge=1, le=5)
    description: Optional[str] = None


class CandidateData(BaseModel):
    """Complete candidate data from the form."""
    
    # Common fields
    timestamp: str
    email: str
    full_name: str
    roll_number: str
    branch_code: str
    year_of_study: str
    phone_number: str
    role: Role = Field(..., alias="Are you applying for?")
    motivation: str = Field(..., alias="Why do you want to join SAAC? (Max 150 words)")
    time_commitment: str = Field(..., alias="How many hours per week can you commit to this project?")
    resume_link: Optional[str] = Field(None, alias="Upload your Resume (File Type: PDF)")
    
    # Developer-specific fields
    github_url: Optional[str] = Field(None, alias="GitHub Profile URL")
    portfolio_url: Optional[str] = Field(None, alias="Portfolio/Personal Website")
    linkedin_url: Optional[str] = Field(None, alias="LinkedIn Profile")
    
    # Developer skills (1-5 ratings)
    nextjs_rating: Optional[int] = Field(None, alias="Next.js / React.js proficiency (1=Beginner, 5=Expert)")
    typescript_rating: Optional[int] = Field(None, alias="TypeScript proficiency (1=Beginner, 5=Expert)")
    tailwind_rating: Optional[int] = Field(None, alias="TailwindCSS proficiency (1=Beginner, 5=Expert)")
    git_rating: Optional[int] = Field(None, alias="Git & GitHub proficiency (1=Beginner, 5=Expert)")
    api_rating: Optional[int] = Field(None, alias="RESTful APIs / Server Actions proficiency (1=Beginner, 5=Expert)")
    database_rating: Optional[int] = Field(None, alias="Database (SQL/PostgreSQL/ORMs) proficiency (1=Beginner, 5=Expert)")
    auth_rating: Optional[int] = Field(None, alias="Authentication Systems (OAuth, JWT, NextAuth) proficiency (1=Beginner, 5=Expert)")
    
    additional_skills: Optional[str] = Field(None, alias="Additional Technical Skills")
    opensource_contributor: Optional[str] = Field(None, alias="Have you contributed to open-source projects?")
    opensource_repos: Optional[str] = Field(None, alias="If Yes, provide repository links")
    team_git_experience: Optional[str] = Field(None, alias="Have you worked in a team using Git before?")
    git_workflow_description: Optional[str] = Field(None, alias="If Yes, briefly describe the workflow your team used (Max 50 words)")
    
    # Git concept ratings
    rebasing_rating: Optional[int] = Field(None, alias="How well Are you familiar with these Git concepts? (1=Not familiar, 5=Expert) [Rebasing]")
    squashing_rating: Optional[int] = Field(None, alias="How well Are you familiar with these Git concepts? (1=Not familiar, 5=Expert) [Squashing Commits]")
    merge_conflicts_rating: Optional[int] = Field(None, alias="How well Are you familiar with these Git concepts? (1=Not familiar, 5=Expert) [Handling Merge Conflicts]")
    git_flow_rating: Optional[int] = Field(None, alias="How well Are you familiar with these Git concepts? (1=Not familiar, 5=Expert) [Git Flow / Feature Branching]")
    
    complex_project_description: Optional[str] = Field(None, alias="Describe your most complex development project: (Max 200 words) - Tech stack used - Your specific role - Challenges faced and how you solved them - Link to GitHub repo (if available) - Live demo link (if available)")
    project_technologies: Optional[str] = Field(None, alias="Have you worked with any of these in your projects?")
    
    # Designer-specific fields
    designer_portfolio_url: Optional[str] = Field(None, alias="Portfolio Link")
    figma_profile: Optional[str] = Field(None, alias="Figma Profile")
    
    # Designer skills (1-5 ratings)
    figma_rating: Optional[int] = Field(None, alias="Figma proficiency (1=Beginner, 5=Expert)")
    ui_design_rating: Optional[int] = Field(None, alias="UI Design proficiency (1=Beginner, 5=Expert)")
    ux_research_rating: Optional[int] = Field(None, alias="UX Design & User Research proficiency (1=Beginner, 5=Expert)")
    prototyping_rating: Optional[int] = Field(None, alias="Prototyping & Interactions proficiency (1=Beginner, 5=Expert)")
    design_systems_rating: Optional[int] = Field(None, alias="Design Systems proficiency (1=Beginner, 5=Expert)")
    responsive_design_rating: Optional[int] = Field(None, alias="Responsive Design proficiency (1=Beginner, 5=Expert)")
    
    design_approach: Optional[str] = Field(None, alias="How do you approach a new design project? (Max 150 words)")
    design_concepts_familiarity: Optional[str] = Field(None, alias="Are you familiar with these concepts?")
    worked_with_developers: Optional[str] = Field(None, alias="Have you worked with developers before?")
    design_handoff_process: Optional[str] = Field(None, alias="If Yes, how did you hand off designs?")
    web_tech_understanding: Optional[str] = Field(None, alias="Do you understand basic web technologies?")
    best_project_description: Optional[str] = Field(None, alias="Describe your best UI/UX project: (Max 200 words)")
    design_platforms: Optional[str] = Field(None, alias="Have you designed for any of these?")
    
    model_config = {
        "populate_by_name": True
    }
    
    @field_validator('role', mode='before')
    @classmethod
    def validate_role(cls, v):
        if isinstance(v, str):
            if 'developer' in v.lower():
                return Role.DEVELOPER
            elif 'designer' in v.lower():
                return Role.DESIGNER
        return v
    
    def get_skill_ratings(self) -> Dict[str, int]:
        """Get all skill ratings for the candidate's role."""
        if self.role == Role.DEVELOPER:
            return {
                "Next.js/React.js": self.nextjs_rating or 0,
                "TypeScript": self.typescript_rating or 0,
                "TailwindCSS": self.tailwind_rating or 0,
                "Git & GitHub": self.git_rating or 0,
                "RESTful APIs": self.api_rating or 0,
                "Database": self.database_rating or 0,
                "Authentication": self.auth_rating or 0,
                "Rebasing": self.rebasing_rating or 0,
                "Squashing": self.squashing_rating or 0,
                "Merge Conflicts": self.merge_conflicts_rating or 0,
                "Git Flow": self.git_flow_rating or 0,
            }
        else:  # Designer
            return {
                "Figma": self.figma_rating or 0,
                "UI Design": self.ui_design_rating or 0,
                "UX Research": self.ux_research_rating or 0,
                "Prototyping": self.prototyping_rating or 0,
                "Design Systems": self.design_systems_rating or 0,
                "Responsive Design": self.responsive_design_rating or 0,
            }


class AnalysisResult(BaseModel):
    """Result of AI analysis for a specific aspect."""
    aspect: str
    summary: str
    score: Optional[int] = None
    strengths: List[str] = []
    weaknesses: List[str] = []
    evidence: Dict[str, Any] = {}


class RubricCategory(BaseModel):
    """A scoring category in the rubric."""
    name: str
    points: int
    scoring_guide: str
    keywords: List[str] = []


class ScoringRubric(BaseModel):
    """Complete scoring rubric for a role."""
    total_points: int = 100
    role: Role
    categories: Dict[str, RubricCategory]
    
    def validate_total_points(self) -> bool:
        """Ensure categories sum to total points."""
        return sum(cat.points for cat in self.categories.values()) == self.total_points


class CandidateReport(BaseModel):
    """Complete evaluation report for a candidate."""
    
    # Candidate info
    full_name: str
    roll_number: str
    role: Role
    timestamp: str
    
    # Scoring
    final_score: int
    category_scores: Dict[str, int]
    max_score: int = 100
    
    # Analysis results
    analysis_results: List[AnalysisResult]
    
    # Data sources analyzed
    data_sources: Optional[Dict[str, str]] = None
    
    # Summary sections
    executive_summary: List[str]
    motivation_analysis: str
    technical_analysis: str
    project_analysis: str
    collaboration_analysis: str
    
    # Recommendations
    recommendation: str  # "Strong Recommend", "Borderline", "Reject"
    red_flags: List[str]
    interview_questions: List[str]
    
    # Metadata
    processed_at: datetime
    processing_duration: Optional[float] = None
    
    model_config = {
        "use_enum_values": False
    }
    
    def to_report_text(self) -> str:
        """Generate a formatted text report."""
        lines = []
        lines.append("=" * 80)
        lines.append(f"SAAC CANDIDATE EVALUATION REPORT")
        lines.append("=" * 80)
        lines.append(f"Candidate: {self.full_name}")
        lines.append(f"Roll Number: {self.roll_number}")
        lines.append(f"Role: {self.role}")
        lines.append(f"Processed: {self.processed_at.strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")
        
        # Sources Analyzed
        if self.data_sources:
            lines.append("SOURCES ANALYZED:")
            for source, status in self.data_sources.items():
                lines.append(f"  • {source}: {status}")
            lines.append("")
        
        # Final Score
        lines.append(f"FINAL SCORE: {self.final_score}/{self.max_score}")
        lines.append("")
        
        # Score Breakdown
        lines.append("SCORE BREAKDOWN:")
        for category, score in self.category_scores.items():
            lines.append(f"  • {category}: {score} points")
        lines.append("")
        
        # Executive Summary
        lines.append("EXECUTIVE SUMMARY:")
        for point in self.executive_summary:
            lines.append(f"  • {point}")
        lines.append("")
        
        # Detailed Analysis
        lines.append("DETAILED ANALYSIS:")
        lines.append("")
        lines.append(f"Motivation & Fit:")
        lines.append(f"  {self.motivation_analysis}")
        lines.append("")
        
        lines.append(f"Technical Prowess:")
        lines.append(f"  {self.technical_analysis}")
        lines.append("")
        
        lines.append(f"Project Portfolio:")
        lines.append(f"  {self.project_analysis}")
        lines.append("")
        
        lines.append(f"Collaboration Potential:")
        lines.append(f"  {self.collaboration_analysis}")
        lines.append("")
        
        # Red Flags
        if self.red_flags:
            lines.append("🚩 RED FLAGS / CONCERNS:")
            for flag in self.red_flags:
                lines.append(f"  • {flag}")
            lines.append("")
        
        # Interview Questions
        lines.append("💡 SUGGESTED INTERVIEW QUESTIONS:")
        for question in self.interview_questions:
            lines.append(f"  • {question}")
        lines.append("")
        
        # Recommendation
        lines.append(f"RECOMMENDATION: {self.recommendation}")
        lines.append("")
        lines.append("=" * 80)
        
        return "\n".join(lines)


class ProcessingRecord(BaseModel):
    """Record of a processed candidate for tracking."""
    timestamp: str
    roll_number: str
    full_name: str
    final_score: int
    status: ProcessingStatus
    processed_at: datetime
    error_message: Optional[str] = None
    
    model_config = {
        "use_enum_values": False
    }


@dataclass
class GitHubRepoInfo:
    """Information about a GitHub repository."""
    name: str
    description: Optional[str]
    language: Optional[str]
    languages: Dict[str, int] = field(default_factory=dict)
    stars: int = 0
    forks: int = 0
    last_updated: Optional[str] = None
    topics: List[str] = field(default_factory=list)
    readme_content: Optional[str] = None
