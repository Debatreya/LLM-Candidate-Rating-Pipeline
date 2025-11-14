"""Configuration management for SAAC pipeline."""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional

from pydantic import BaseModel, Field
from dotenv import load_dotenv
import os


class Settings(BaseModel):
    """Application settings with environment variable support."""
    
    # API Configuration
    gemini_api_key: str
    google_drive_api_key: Optional[str] = None
    google_service_account_file: Optional[str] = None
    github_token: Optional[str] = None
    
    # Data Source
    csv_url: str
    
    # Pipeline Configuration
    max_concurrent_requests: int = 5
    request_delay_seconds: float = 1.0
    resume_download_timeout: int = 30
    
    # Logging
    log_level: str = "INFO"
    log_file: str = "pipeline.log"
    
    @classmethod
    def from_env(cls) -> 'Settings':
        """Create settings from environment variables."""
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
            google_drive_api_key=os.getenv("GOOGLE_DRIVE_API_KEY"),
            google_service_account_file=os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE"),
            github_token=os.getenv("GITHUB_TOKEN"),
            csv_url=os.getenv("CSV_URL", ""),
            max_concurrent_requests=int(os.getenv("MAX_CONCURRENT_REQUESTS", "5")),
            request_delay_seconds=float(os.getenv("REQUEST_DELAY_SECONDS", "1.0")),
            resume_download_timeout=int(os.getenv("RESUME_DOWNLOAD_TIMEOUT", "30")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            log_file=os.getenv("LOG_FILE", "pipeline.log")
        )


class ProjectPaths:
    """Centralized path management for the project."""
    
    def __init__(self, base_path: Optional[Path] = None):
        self.base = base_path or Path.cwd()
        
        # Input paths
        self.input_dir = self.base / "Input"
        self.data_json = self.base / "DATA.json"
        
        # Output paths
        self.output_dir = self.base / "Output"
        self.developer_reports = self.output_dir / "Developer"
        self.designer_reports = self.output_dir / "Designer"
        self.screening_csv = self.output_dir / "AI_screening.csv"
        
        # Resume storage
        self.resumes_dir = self.base / "Resumes"
        
        # Ensure directories exist
        self._create_directories()
    
    def _create_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        dirs_to_create = [
            self.input_dir,
            self.output_dir,
            self.developer_reports,
            self.designer_reports,
            self.resumes_dir
        ]
        
        for directory in dirs_to_create:
            directory.mkdir(parents=True, exist_ok=True)
    
    def get_resume_path(self, roll_number: str, extension: str = "pdf") -> Path:
        """Get the path for a resume file."""
        return self.resumes_dir / f"{roll_number}.{extension}"
    
    def get_report_path(self, roll_number: str, role: str) -> Path:
        """Get the path for a candidate report."""
        if role.lower() == "developer":
            return self.developer_reports / f"{roll_number}.txt"
        else:
            return self.designer_reports / f"{roll_number}.txt"


class ConfigManager:
    """Manages configuration data and settings."""
    
    def __init__(self, base_path: Optional[Path] = None):
        # Load environment variables
        load_dotenv()
        
        # Initialize settings and paths
        self.settings = Settings.from_env()
        self.paths = ProjectPaths(base_path)
        
        # Load data configuration
        self._load_data_config()
    
    def _load_data_config(self) -> None:
        """Load configuration from DATA.json."""
        try:
            with open(self.paths.data_json, 'r') as f:
                content = f.read()
                # Remove comments from JSON
                lines = content.split('\n')
                clean_lines = [line for line in lines if not line.strip().startswith('//')]
                clean_content = '\n'.join(clean_lines)
                
                self.data_config = json.loads(clean_content)
                
                # Override CSV URL if present in DATA.json
                if "formRespCSV" in self.data_config:
                    self.settings.csv_url = self.data_config["formRespCSV"]
                    
        except FileNotFoundError:
            raise FileNotFoundError(f"DATA.json not found at {self.paths.data_json}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in DATA.json: {e}")
    
    def get_csv_url(self) -> str:
        """Get the CSV URL from configuration."""
        return self.settings.csv_url
    
    def validate_configuration(self) -> Dict[str, Any]:
        """Validate the configuration and return status."""
        issues = []
        
        # Check required API keys
        if not self.settings.gemini_api_key:
            issues.append("GEMINI_API_KEY is required")
        
        # Check Google Drive access
        if not self.settings.google_drive_api_key and not self.settings.google_service_account_file:
            issues.append("Either GOOGLE_DRIVE_API_KEY or GOOGLE_SERVICE_ACCOUNT_FILE is required")
        
        # Check file paths
        if self.settings.google_service_account_file:
            service_file = Path(self.settings.google_service_account_file)
            if not service_file.exists():
                issues.append(f"Service account file not found: {service_file}")
        
        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "settings": {
                "csv_url": self.settings.csv_url,
                "max_concurrent": self.settings.max_concurrent_requests,
                "log_level": self.settings.log_level
            }
        }


# Global configuration instance
config = ConfigManager()
