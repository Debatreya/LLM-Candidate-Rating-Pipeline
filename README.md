# 🚀 SAAC AI-Powered Induction Pipeline

A modern, well-structured automated screening system for Student Academic Activities Council (SAAC) candidate evaluation using advanced AI analysis.

## ✨ Features

- 🤖 **AI-Powered Analysis**: Uses Google's Gemini AI for intelligent resume and application evaluation
- 📊 **Dynamic Scoring Rubrics**: Auto-generated, role-specific rubrics (Developer/Designer) totaling 100 points
- 🔄 **Incremental Processing**: Smart duplicate detection and resume tracking
- 📁 **Organized Output**: Structured reports with detailed analysis and recommendations
- 🌐 **Multi-Source Integration**: Processes Google Sheets, Drive files, and GitHub profiles
- 🏗️ **Clean Architecture**: Modern, modular codebase with clear separation of concerns

## 🏗️ Project Structure

```
saac_pipeline/
├── __init__.py                 # Main package initialization
├── __main__.py                 # Module entry point
├── config.py                   # Configuration management
│
├── cli/                        # Command Line Interface
│   ├── __init__.py
│   └── main.py                 # CLI commands and interface
│
├── core/                       # Core Business Logic
│   ├── __init__.py
│   ├── orchestrator.py         # Main pipeline orchestrator
│   └── processors/             # Data processing modules
│       ├── __init__.py
│       ├── csv_processor.py    # CSV data fetching & processing
│       ├── candidate_parser.py # Candidate data parsing
│       └── resume_processor.py # Resume download & text extraction
│
├── services/                   # External Service Integrations
│   ├── __init__.py
│   ├── gemini_client.py        # Google Gemini AI client
│   ├── google_drive.py         # Google Drive API integration
│   └── report_synthesis.py     # AI report generation
│
├── models/                     # Data Models & Types
│   └── __init__.py             # Pydantic models for data structures
│
└── utils/                      # Utility Functions
    └── __init__.py             # Helper functions and utilities
```

## 🚀 Quick Start

### Prerequisites
- Python 3.9+
- uv package manager
- Google AI (Gemini) API key
- Google Drive API access (for resume files)

### Installation

```bash
# Install uv if not already installed
curl -LsSf https://astral.sh/uv/install.sh | sh

# Navigate to your project directory
cd "/path/to/your/SAAC Induction"

# Install dependencies
uv sync
```

### Configuration

Edit `.env` file with your API keys:

```bash
# Google AI (Gemini) API - REQUIRED
GEMINI_API_KEY=your_actual_gemini_api_key_here

# Google Drive API - REQUIRED for resume access  
GOOGLE_SERVICE_ACCOUNT_FILE=/path/to/service-account-key.json
# OR alternatively use API key:
# GOOGLE_DRIVE_API_KEY=your_google_drive_api_key_here

# GitHub Token - OPTIONAL (enhances repo analysis)
GITHUB_TOKEN=your_github_personal_access_token_here

# CSV Data Source (automatically loaded from DATA.json)
CSV_URL=https://docs.google.com/spreadsheets/d/your-sheet-url/pub?output=csv

# Pipeline Configuration (optional)
MAX_CONCURRENT_REQUESTS=5
REQUEST_DELAY_SECONDS=1.0
RESUME_DOWNLOAD_TIMEOUT=60
LOG_LEVEL=INFO
```

### API Setup Guides

#### 🔑 Google AI (Gemini) API - **REQUIRED**
1. Visit [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Sign in and click "Create API Key" 
3. Copy the generated API key to your `.env` file

#### 🔒 Google Drive API - **REQUIRED** 
Choose one method:

**Method A: Service Account (Recommended)**
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable the Google Drive API
4. Create a Service Account and download the JSON key file
5. Add the file path to your `.env`:
   ```
   GOOGLE_SERVICE_ACCOUNT_FILE=/path/to/service-account-key.json
   ```

**Method B: API Key**
1. In Google Cloud Console, go to "Credentials" → "Create Credentials" → "API Key"  
2. Restrict the key to Google Drive API
3. Add to `.env`:
   ```
   GOOGLE_DRIVE_API_KEY=AIzaSy... (your actual key)
   ```

#### 🐙 GitHub Token - **OPTIONAL**
1. Go to GitHub Settings → Developer settings → Personal access tokens
2. Generate new token with `public_repo` scope
3. Add to `.env`:
   ```
   GITHUB_TOKEN=ghp_... (your actual token)
   ```

## 🎯 Usage

### Basic Commands

```bash
# Run complete pipeline
uv run python3 -m saac_pipeline run

# Check pipeline status
uv run python3 -m saac_pipeline status

# Validate configuration
uv run python3 -m saac_pipeline validate

# View help
uv run python3 -m saac_pipeline --help
```

### Advanced Options

```bash
# Process only developers
uv run python3 -m saac_pipeline run --role developer

# Process only designers  
uv run python3 -m saac_pipeline run --role designer

# Limit to 10 candidates
uv run python3 -m saac_pipeline run --max 10

# Verbose logging
uv run python3 -m saac_pipeline run --verbose

# Dry run (preview what would be processed)
uv run python3 -m saac_pipeline run --dry-run
```

## 📊 Data Processing Flow

```mermaid
graph TD
    A[Fetch CSV Data] --> B[Parse & Validate Candidates]
    B --> C[Filter Unprocessed]
    C --> D[Generate AI Rubrics]
    D --> E[Process Candidates Batch]
    E --> F[Download Resume]
    F --> G[Extract Resume Text]
    G --> H[Run AI Analysis Chain]
    H --> I[Generate Final Report]
    I --> J[Save Results]
    J --> K[Update Tracking CSV]
```

## 📋 Output Format

### Individual Reports
Each candidate gets a comprehensive report (`Output/{Role}/{roll_number}.txt`):

```
================================================================================
SAAC CANDIDATE EVALUATION REPORT
================================================================================
Candidate: John Doe (2023001)
Role: Developer | Processed: 2025-11-15 10:30:00

FINAL SCORE: 78/100

SCORE BREAKDOWN:
  • Technical Skills: 28/35 points
  • Project Portfolio: 25/30 points  
  • Collaboration & Git: 15/20 points
  • Motivation & Fit: 10/15 points

EXECUTIVE SUMMARY:
  • Strong technical foundation with solid React/Next.js experience
  • Impressive project portfolio demonstrating full-stack capabilities
  • Excellent collaboration skills with proven Git workflow experience

RECOMMENDATION: Strong Recommend for Interview
```

### Summary Tracking
`Output/AI_screening.csv` maintains processing state and scores for all candidates.

## 🔧 Architecture Benefits

### Clean Separation of Concerns
- **CLI Layer**: Command-line interface and user interaction
- **Core Layer**: Business logic and data processing
- **Services Layer**: External API integrations (Gemini, Google Drive)
- **Models Layer**: Data structures and validation
- **Utils Layer**: Shared utility functions

### Modular Design
- Each component has a single responsibility
- Easy to test, maintain, and extend
- Clear import paths and dependencies
- No circular dependencies

### Scalable Structure
- Easy to add new processors or services
- Configuration centralized in one place
- Logging and error handling standardized
- Ready for future enhancements

## 🛠️ Development

### Adding New Features

**New Processor:**
```python
# saac_pipeline/core/processors/new_processor.py
from saac_pipeline.utils import setup_logging

class NewProcessor:
    def __init__(self):
        self.logger = setup_logging()
    
    def process(self, data):
        # Your processing logic
        pass
```

**New Service Integration:**
```python
# saac_pipeline/services/new_service.py
from saac_pipeline.config import config

class NewServiceClient:
    def __init__(self):
        self.api_key = config.settings.new_service_key
    
    async def call_api(self):
        # Your service integration
        pass
```

### Running Tests
```bash
# Install dev dependencies
uv sync --group dev

# Run tests
uv run pytest

# Type checking
uv run mypy saac_pipeline

# Code formatting
uv run black saac_pipeline
uv run ruff check saac_pipeline
```

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

## 🙋‍♀️ Support

For questions or issues:
1. Check the troubleshooting section
2. Review existing GitHub issues
3. Create a new issue with detailed description

---

**Made with ❤️ for SAAC by the development team**
