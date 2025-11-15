"""Configuration management for the SAAC pipeline."""

import os
import json
from pathlib import Path
from typing import Optional, List
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class PipelineSettings(BaseModel):
    """Defines all settings for the pipeline, loaded from environment variables."""
    gemini_api_key: str
    google_drive_api_key: Optional[str] = None
    google_service_account_file: Optional[str] = None
    github_token: Optional[str] = None
    
    csv_url: Optional[str] = None

    max_concurrent_requests: int = 5
    request_delay_seconds: float = 1.0
    resume_download_timeout: int = 60

    log_level: str = "INFO"
    log_file: str = "pipeline.log"

    model_config = {
        'env_file': '.env',
        'env_file_encoding': 'utf-8',
        'extra': 'ignore'
    }

class PathConfig:
    """Manages all file system paths used by the pipeline."""
    def __init__(self, base_dir: Path):
        self.base: Path = base_dir
        self.input: Path = self.base / "Input"
        self.output: Path = self.base / "Output"
        self.resumes: Path = self.base / "Resumes"
        self.data_json: Path = self.base / "DATA.json"
        
        # Aliases for compatibility
        self.input_dir = self.input
        self.output_dir = self.output
        self.resumes_dir = self.resumes
        
        self.developer_reports: Path = self.output / "Developer"
        self.designer_reports: Path = self.output / "Designer"
        self.summary_csv: Path = self.output / "AI_screening.csv"
        self.screening_csv: Path = self.summary_csv  # Alias for compatibility

        self.create_dirs()

    def create_dirs(self):
        """Create all necessary directories if they don't exist."""
        for path in [self.input, self.output, self.resumes, self.developer_reports, self.designer_reports]:
            path.mkdir(parents=True, exist_ok=True)

    def get_resume_path(self, roll_number: str, extension: str) -> Path:
        """Get the standardized path for a candidate's resume."""
        return self.resumes / f"{roll_number}.{extension.lower()}"
        
    def get_report_path(self, roll_number: str, role: str) -> Path:
        """Get the standardized path for a candidate's report."""
        if role.lower() == "developer":
            return self.developer_reports / f"{roll_number}.txt"
        else:
            return self.designer_reports / f"{roll_number}.txt"

class Config:
    """Main configuration object, combining settings and paths."""
    def __init__(self):
        self.paths = PathConfig(Path(__file__).parent.parent.resolve())
        
        # Load CSV_URL from DATA.json if it exists
        csv_url_from_json = None
        if self.paths.data_json.exists():
            with open(self.paths.data_json, 'r') as f:
                data = json.load(f)
                csv_url_from_json = data.get("CSV_URL")

        # Initialize settings, giving priority to environment variables, then DATA.json
        settings_data = {
            'gemini_api_key': os.getenv("GEMINI_API_KEY", ""),
            'google_drive_api_key': os.getenv("GOOGLE_DRIVE_API_KEY"),
            'google_service_account_file': os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE"),
            'github_token': os.getenv("GITHUB_TOKEN"),
            'csv_url': os.getenv("CSV_URL", csv_url_from_json),
            'max_concurrent_requests': int(os.getenv("MAX_CONCURRENT_REQUESTS", "5")),
            'request_delay_seconds': float(os.getenv("REQUEST_DELAY_SECONDS", "1.0")),
            'resume_download_timeout': int(os.getenv("RESUME_DOWNLOAD_TIMEOUT", "60")),
            'log_level': os.getenv("LOG_LEVEL", "INFO"),
            'log_file': os.getenv("LOG_FILE", "pipeline.log")
        }
        self.settings = PipelineSettings(**settings_data)

    def validate(self) -> List[str]:
        """Validate that all required configurations are present."""
        issues = []
        if not self.settings.gemini_api_key:
            issues.append("GEMINI_API_KEY is required")
        if not self.settings.google_drive_api_key and not self.settings.google_service_account_file:
            issues.append("Either GOOGLE_DRIVE_API_KEY or GOOGLE_SERVICE_ACCOUNT_FILE is required")
        if not self.settings.csv_url:
            issues.append("CSV_URL is not configured in .env or DATA.json")
        return issues
        
    def get_csv_url(self) -> str:
        """Get the CSV URL from settings."""
        return self.settings.csv_url

# Singleton instance of the configuration
config = Config()
