# 🚀 SAAC AI-Powered Induction Pipeline

A comprehensive automated screening system for Student Academic Activities Council (SAAC) candidate evaluation using advanced AI analysis.

## ✨ Features

- 🤖 **AI-Powered Analysis**: Uses Google's Gemini AI for intelligent resume and application evaluation
- 📊 **Dynamic Scoring Rubrics**: Auto-generated, role-specific rubrics (Developer/Designer) totaling 100 points
- 🔄 **Incremental Processing**: Smart duplicate detection and resume tracking
- 📁 **Organized Output**: Structured reports with detailed analysis and recommendations
- 🌐 **Multi-Source Integration**: Processes Google Sheets, Drive files, and GitHub profiles
- 🚀 **Modern Architecture**: Built with uv, async processing, and type safety

## 🏗️ Architecture Overview

The pipeline follows a **multi-phase analysis approach**:

### Phase 1: AI-Generated Rubrics (One-Time Setup)
- Generates custom 100-point scoring rubrics for Developers and Designers
- Based on actual form fields and role requirements
- Ensures consistent, fair evaluation across all candidates

### Phase 2: Per-Candidate Processing Pipeline
1. **Data Collection**: Resume download, GitHub analysis, form parsing
2. **Multi-Prompt Analysis Chain**: 
   - Resume Analysis
   - GitHub Profile Assessment (Developers)
   - Portfolio Evaluation (Designers)  
   - Project Deep-Dive Analysis
   - Collaboration & Teamwork Assessment
3. **Final Synthesis**: AI combines all analysis into final scored report

### Phase 3: Report Generation & Storage
- Detailed individual reports (`roll_number.txt`)
- Comprehensive summary CSV with tracking
- Interview questions and red flags identification

## 📋 CSV Data Structure Support

The system processes the complete SAAC induction form with:

**Common Fields**: Timestamp, Contact Info, Role, Motivation, Time Commitment

**Developer Fields**: 
- Technical Skills (Next.js, TypeScript, TailwindCSS, APIs, Databases, Auth)
- Git Proficiency (Rebasing, Squashing, Merge Conflicts, Workflows)
- GitHub Profile & Project Descriptions
- Team Collaboration Experience

**Designer Fields**:
- Design Skills (Figma, UI/UX, Prototyping, Design Systems)
- Portfolio & Project Showcases
- Developer Collaboration Experience
- Design Process & Methodology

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

# Initialize configuration
uv run python3 -m saac_pipeline init
```

### Configuration

Edit `.env` file with your API keys:

```bash
# Google AI (Gemini) API - REQUIRED
GEMINI_API_KEY=your_actual_gemini_api_key_here

# Google Drive API - REQUIRED for resume access  
GOOGLE_DRIVE_API_KEY=your_actual_google_drive_api_key_here
# OR alternatively use Service Account:
# GOOGLE_SERVICE_ACCOUNT_FILE=/path/to/service-account-key.json

# GitHub Token - OPTIONAL (enhances repo analysis)
GITHUB_TOKEN=your_github_personal_access_token_here

# CSV Data Source (automatically loaded from DATA.json)
# CSV_URL is set automatically from DATA.json, no need to modify
```

### Detailed API Setup Guides

#### 🔑 Google AI (Gemini) API - **REQUIRED**
1. Visit [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Sign in with your Google account
3. Click "Create API Key" 
4. Copy the generated API key
5. Add to your `.env` file:
   ```
   GEMINI_API_KEY=AIzaSy... (your actual key)
   ```

#### 🔒 Google Drive API - **REQUIRED** 
Choose one of the following methods:

**Method A: API Key (Simpler)**
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable the Google Drive API
4. Go to "Credentials" → "Create Credentials" → "API Key"  
5. Restrict the key to Google Drive API (recommended)
6. Add to `.env`:
   ```
   GOOGLE_DRIVE_API_KEY=AIzaSy... (your actual key)
   ```

**Method B: Service Account (More Secure)**
1. In Google Cloud Console, create a Service Account
2. Download the JSON key file 
3. Place it securely in your project
4. Add to `.env`:
   ```
   GOOGLE_SERVICE_ACCOUNT_FILE=/absolute/path/to/service-account-key.json
   ```

#### 🐙 GitHub Token - **OPTIONAL**
For enhanced GitHub repository analysis:
1. Go to GitHub Settings → Developer settings → Personal access tokens → Tokens (classic)
2. Generate new token with `public_repo` scope
3. Add to `.env`:
   ```
   GITHUB_TOKEN=ghp_... (your actual token)
   ```

## 🎯 Usage

### Basic Commands

```bash
# Validate configuration
uv run python3 -m saac_pipeline validate

# Check pipeline status
uv run python3 -m saac_pipeline status

# Run complete pipeline
uv run python3 -m saac_pipeline run

# Dry run (preview what would be processed)
uv run python3 -m saac_pipeline run --dry-run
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

# Retry failed candidates
uv run python3 -m saac_pipeline retry-failed
```

### Maintenance Commands

```bash
# Clean up outputs
uv run python3 -m saac_pipeline clean

# View help
uv run python3 -m saac_pipeline --help
```

## 📁 Project Structure

```
SAAC Induction/
├── 📊 DATA.json                    # Data source configuration
├── 🔧 .env                         # Environment variables
├── 📦 pyproject.toml               # Project dependencies
├── 
├── 📂 saac_pipeline/               # Main package
│   ├── 🎯 main.py                  # CLI interface
│   ├── 🎛️ orchestrator.py           # Pipeline coordinator
│   ├── ⚙️ config.py                # Configuration management
│   ├── 📋 models/                  # Data models & types
│   ├── 🔄 processors/              # Data processing
│   ├── 🤖 ai/                      # AI analysis modules
│   └── 🛠️ utils/                   # Utility functions
├── 
├── 📂 Input/                       # CSV backup files
├── 📂 Output/                      # Generated reports
│   ├── 📂 Developer/               # Developer reports
│   ├── 📂 Designer/                # Designer reports
│   └── 📊 AI_screening.csv         # Summary tracking
└── 📂 Resumes/                     # Downloaded resume files
```

## 📋 Output Format

### Individual Candidate Reports

Each candidate gets a comprehensive report (`{roll_number}.txt`):

```
================================================================================
SAAC CANDIDATE EVALUATION REPORT
================================================================================
Candidate: John Doe
Roll Number: 2023001
Role: Developer
Processed: 2025-11-15 10:30:00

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

DETAILED ANALYSIS:
  Motivation & Fit: Shows genuine passion for web development...
  Technical Prowess: Self-rated skills align with project evidence...
  Project Portfolio: E-commerce platform demonstrates complexity...
  Collaboration Potential: Strong Git knowledge and team experience...

🚩 RED FLAGS / CONCERNS:
  • Authentication systems knowledge could be stronger
  • Limited open-source contribution history

💡 SUGGESTED INTERVIEW QUESTIONS:
  • Can you walk us through your e-commerce project architecture?
  • How would you handle authentication in a Next.js application?
  • Describe a challenging Git merge conflict you resolved

RECOMMENDATION: Strong Recommend for Interview
```

### Summary Tracking CSV

`AI_screening.csv` maintains processing state:

| timestamp | roll_number | full_name | final_score | status | processed_at | error_message |
|-----------|-------------|-----------|-------------|---------|--------------|---------------|
| 2025-11-15 10:30:00 | 2023001 | John Doe | 78 | completed | 2025-11-15 12:45:00 | |
| 2025-11-15 11:45:00 | 2023002 | Jane Smith | 85 | completed | 2025-11-15 13:20:00 | |

## 🔧 Troubleshooting

### Common Issues

**Configuration Validation Fails**
```bash
# Check your .env file
uv run python3 -m saac_pipeline validate

# Test Gemini API access
curl "https://generativelanguage.googleapis.com/v1beta/models?key=$GEMINI_API_KEY"
```

**Resume Download Fails**
- Verify Google Drive API access
- Check resume file permissions
- Ensure proper Drive file ID extraction

**AI Analysis Errors**  
- Check Gemini API quota/billing
- Verify API key permissions
- Review request rate limits

### Debugging

```bash
# Enable verbose logging
uv run python3 -m saac_pipeline run --verbose

# Check log files
tail -f pipeline.log

# Validate specific candidate data
uv run python3 -m saac_pipeline run --max 1 --dry-run
```

## 🔄 Processing Flow

```mermaid
graph TD
    A[Fetch CSV Data] --> B[Parse & Validate Candidates]
    B --> C[Filter Unprocessed]
    C --> D[Generate AI Rubrics]
    D --> E[Process Candidates Batch]
    E --> F[Download Resume]
    F --> G[Run Analysis Chain]
    G --> H[Generate Final Report]
    H --> I[Save Results]
    I --> J[Update Tracking CSV]
```

## 🤖 AI Analysis Chain

For each candidate, the system runs multiple specialized analysis prompts:

1. **Resume Analysis**: Extracts relevant skills and experience
2. **GitHub Analysis** (Developers): Evaluates code quality and activity  
3. **Portfolio Analysis** (Designers): Assesses design work and process
4. **Project Deep-Dive**: Analyzes complexity and candidate's role
5. **Collaboration Assessment**: Reviews teamwork and communication skills
6. **Final Synthesis**: Combines all analyses into scored report

## 📊 Scoring Methodology

### Developer Rubric (100 points)
- **Technical Skills** (35 pts): Next.js, TypeScript, APIs, databases
- **Project Portfolio** (30 pts): GitHub activity, project complexity
- **Collaboration & Git** (20 pts): Team experience, Git proficiency  
- **Motivation & Fit** (15 pts): Commitment, cultural alignment

### Designer Rubric (100 points)
- **Design Skills** (35 pts): Figma, UI/UX, prototyping, systems
- **Portfolio & Projects** (30 pts): Design quality, process demonstration
- **Developer Collaboration** (20 pts): Handoff experience, tech understanding
- **Motivation & Approach** (15 pts): Design thinking, commitment

## 🔒 Privacy & Security

- Resume files stored locally with roll number naming
- No sensitive data logged or transmitted unnecessarily  
- API keys secured via environment variables
- Processing records maintain audit trail

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

### Development Setup

```bash
# Install dev dependencies
uv sync --group dev

# Run tests
uv run pytest

# Format code
uv run black .
uv run ruff check .

# Type checking
uv run mypy saac_pipeline
```

## 📋 Complete Environment Variables Reference

### Required Variables
```bash
# Google AI (Gemini) API - REQUIRED for AI analysis
GEMINI_API_KEY=your_actual_gemini_api_key_here

# Google Drive API - REQUIRED for resume access (choose one method)
GOOGLE_DRIVE_API_KEY=your_google_drive_api_key_here
# OR
GOOGLE_SERVICE_ACCOUNT_FILE=/path/to/service-account-key.json
```

### Optional Variables
```bash
# GitHub Token - OPTIONAL (enhances GitHub repository analysis)
GITHUB_TOKEN=your_github_personal_access_token_here

# Pipeline Performance Settings - OPTIONAL (has sensible defaults)
MAX_CONCURRENT_REQUESTS=5
REQUEST_DELAY_SECONDS=1.0
RESUME_DOWNLOAD_TIMEOUT=30

# Logging Configuration - OPTIONAL (has sensible defaults)
LOG_LEVEL=INFO
LOG_FILE=pipeline.log
```

### Automatically Configured
```bash
# CSV Data Source - Automatically loaded from DATA.json
# No need to manually set this - it's read from DATA.json file
CSV_URL=https://docs.google.com/spreadsheets/d/...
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
