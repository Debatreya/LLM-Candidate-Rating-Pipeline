"""Compatibility import for gemini_client."""

# For backward compatibility, import from the new ai module
from .ai.gemini_client import GeminiClient
from .ai.rubric_generator import RubricGenerator
from .ai.resume_analyzer import ResumeAnalyzer
from .ai.github_analyzer import GitHubAnalyzer
from .ai.project_analyzer import ProjectAnalyzer
from .ai.collaboration_analyzer import CollaborationAnalyzer

__all__ = [
    "GeminiClient",
    "RubricGenerator",
    "ResumeAnalyzer", 
    "GitHubAnalyzer",
    "ProjectAnalyzer",
    "CollaborationAnalyzer"
]
