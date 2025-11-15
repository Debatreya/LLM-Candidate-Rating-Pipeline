"""Data processing and CSV handling."""

import pandas as pd
import asyncio
import aiohttp
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
import logging

from saac_pipeline.models import CandidateData, ProcessingRecord, ProcessingStatus, Role
from saac_pipeline.config import config
from saac_pipeline.utils import setup_logging, normalize_column_names, parse_skill_rating


class DataProcessor:
    """Handles CSV data loading and candidate processing."""
    
    def __init__(self):
        self.logger = setup_logging()
        self.processed_records: Dict[str, ProcessingRecord] = {}
        self._load_existing_records()
    
    def _load_existing_records(self) -> None:
        """Load existing processing records from CSV."""
        if config.paths.screening_csv.exists():
            try:
                df = pd.read_csv(config.paths.screening_csv)
                for _, row in df.iterrows():
                    record = ProcessingRecord(
                        timestamp=row['timestamp'],
                        roll_number=str(row['roll_number']),
                        full_name=row['full_name'],
                        final_score=row.get('final_score', 0),
                        status=ProcessingStatus(row.get('status', 'completed')),
                        processed_at=pd.to_datetime(row.get('processed_at', datetime.now())),
                        error_message=row.get('error_message')
                    )
                    self.processed_records[row['roll_number']] = record
                    
                self.logger.info(f"Loaded {len(self.processed_records)} existing records")
            except Exception as e:
                self.logger.error(f"Error loading existing records: {e}")
    
    async def fetch_csv_data(self) -> pd.DataFrame:
        """Fetch CSV data from Google Sheets."""
        csv_url = config.get_csv_url()
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(csv_url) as response:
                    if response.status == 200:
                        content = await response.text()
                        
                        # Save as SAAC.csv in Input folder
                        saac_csv_path = config.paths.input_dir / "SAAC.csv"
                        with open(saac_csv_path, 'w', encoding='utf-8') as f:
                            f.write(content)
                        self.logger.info(f"Saved CSV data to {saac_csv_path}")
                        
                        # Also save timestamped backup
                        backup_path = config.paths.input_dir / f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                        with open(backup_path, 'w', encoding='utf-8') as f:
                            f.write(content)
                        
                        # Parse CSV
                        from io import StringIO
                        df = pd.read_csv(StringIO(content))
                        
                        self.logger.info(f"Fetched CSV with {len(df)} rows")
                        return df
                    else:
                        raise Exception(f"Failed to fetch CSV: Status {response.status}")
        
        except Exception as e:
            self.logger.error(f"Error fetching CSV data: {e}")
            
            # Try to load existing SAAC.csv first
            saac_csv_path = config.paths.input_dir / "SAAC.csv"
            if saac_csv_path.exists():
                self.logger.info(f"Loading existing SAAC.csv from {saac_csv_path}")
                return pd.read_csv(saac_csv_path)
            
            # Try to load from timestamped backup
            backup_files = list(config.paths.input_dir.glob("backup_*.csv"))
            if backup_files:
                latest_backup = max(backup_files, key=lambda x: x.stat().st_mtime)
                self.logger.info(f"Loading from backup: {latest_backup}")
                return pd.read_csv(latest_backup)
            
            raise Exception(f"Unable to fetch CSV data and no backup files found: {e}")
    
    def normalize_csv_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize and clean CSV data."""
        # Normalize column names
        df = normalize_column_names(df)
        
        # Remove empty rows
        df = df.dropna(how='all')
        
        # Handle missing values
        df = df.fillna('')
        
        # Ensure required columns exist
        required_columns = ['timestamp', 'roll_number', 'full_name', 'email']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            self.logger.warning(f"Missing required columns: {missing_columns}")
            # Create empty columns for missing ones
            for col in missing_columns:
                df[col] = ''
        
        return df
    
    def parse_candidates(self, df: pd.DataFrame) -> List[CandidateData]:
        """Parse DataFrame into CandidateData objects."""
        candidates = []
        
        for idx, row in df.iterrows():
            try:
                # Create a dictionary with all possible field mappings
                candidate_dict = {}
                
                # Map common fields - key is the target field name for the model
                field_mappings = {
                    'timestamp': ['timestamp', 'Timestamp'],
                    'email': ['email', 'Email Address', 'email_address'],
                    'full_name': ['full_name', 'Full Name', 'name'],
                    'roll_number': ['roll_number', 'Roll Number', 'roll_no'],
                    'branch_code': ['branch_code', 'Branch code', 'branch'],
                    'year_of_study': ['year_of_study', 'Year of Study', 'year'],
                    'phone_number': ['phone_number', 'Phone Number', 'phone'],
                    # After normalization, these fields get renamed
                    'Are you applying for?': ['Are you applying for?', 'role', 'position'],
                    'Why do you want to join SAAC? (Max 150 words)': ['Why do you want to join SAAC? (Max 150 words)', 'motivation'],
                    'How many hours per week can you commit to this project?': ['How many hours per week can you commit to this project?', 'time_commitment', 'hours_per_week'],
                    'Upload your Resume (File Type: PDF)': ['Upload your Resume (File Type: PDF)', 'resume_link', 'resume'],
                }
                
                # Map all possible column names
                for target_field, possible_names in field_mappings.items():
                    found = False
                    for column_name in possible_names:
                        if column_name in row.index:
                            value = row[column_name]
                            # Ensure we get scalar value if it's a Series
                            if hasattr(value, 'iloc'):
                                value = value.iloc[0] if len(value) > 0 else None
                            elif isinstance(value, pd.Series):
                                value = value.iloc[0] if len(value) > 0 else None
                            
                            # Check if value is valid
                            if value is not None and pd.notna(value) and str(value).strip():
                                candidate_dict[target_field] = str(value).strip()
                                # Debug for time commitment specifically
                                if 'hours' in column_name.lower():
                                    self.logger.info(f"DEBUG: Found time commitment field {target_field} from column {column_name} with value {candidate_dict[target_field]}")
                                found = True
                                break
                    if not found and 'hours' in str(target_field).lower():
                        self.logger.info(f"DEBUG: Could not find time commitment field {target_field}, possible names: {possible_names}")
                        self.logger.info(f"DEBUG: Available columns containing 'hour': {[col for col in row.index if 'hour' in col.lower()]}")
                
                # Map developer-specific fields
                dev_mappings = {
                    'github_url': ['GitHub Profile URL', 'github'],
                    'portfolio_url': ['Portfolio/Personal Website', 'portfolio'],
                    'linkedin_url': ['LinkedIn Profile', 'linkedin'],
                    'nextjs_rating': ['Next.js / React.js proficiency (1=Beginner, 5=Expert)'],
                    'typescript_rating': ['TypeScript proficiency (1=Beginner, 5=Expert)'],
                    'tailwind_rating': ['TailwindCSS proficiency (1=Beginner, 5=Expert)'],
                    'git_rating': ['Git & GitHub proficiency (1=Beginner, 5=Expert)'],
                    'api_rating': ['RESTful APIs / Server Actions proficiency (1=Beginner, 5=Expert)'],
                    'database_rating': ['Database (SQL/PostgreSQL/ORMs) proficiency (1=Beginner, 5=Expert)'],
                    'auth_rating': ['Authentication Systems (OAuth, JWT, NextAuth) proficiency (1=Beginner, 5=Expert)'],
                    'additional_skills': ['Additional Technical Skills'],
                    'opensource_contributor': ['Have you contributed to open-source projects?'],
                    'opensource_repos': ['If Yes, provide repository links'],
                    'team_git_experience': ['Have you worked in a team using Git before?'],
                    'git_workflow_description': ['If Yes, briefly describe the workflow your team used (Max 50 words)'],
                    'rebasing_rating': ['How well Are you familiar with these Git concepts? (1=Not familiar, 5=Expert) [Rebasing]'],
                    'squashing_rating': ['How well Are you familiar with these Git concepts? (1=Not familiar, 5=Expert) [Squashing Commits]'],
                    'merge_conflicts_rating': ['How well Are you familiar with these Git concepts? (1=Not familiar, 5=Expert) [Handling Merge Conflicts]'],
                    'git_flow_rating': ['How well Are you familiar with these Git concepts? (1=Not familiar, 5=Expert) [Git Flow / Feature Branching]'],
                    'complex_project_description': ['Describe your most complex development project: (Max 200 words) - Tech stack used - Your specific role - Challenges faced and how you solved them - Link to GitHub repo (if available) - Live demo link (if available)'],
                    'project_technologies': ['Have you worked with any of these in your projects?'],
                }
                
                for field, possible_names in dev_mappings.items():
                    for name in possible_names:
                        if name in row.index:
                            value = row[name]
                            # Ensure we get scalar value if it's a Series
                            if hasattr(value, 'iloc'):
                                value = value.iloc[0] if len(value) > 0 else None
                            elif isinstance(value, pd.Series):
                                value = value.iloc[0] if len(value) > 0 else None
                            
                            if value is not None and pd.notna(value):
                                if 'rating' in field and value:
                                    candidate_dict[field] = parse_skill_rating(value)
                                elif str(value).strip():
                                    candidate_dict[field] = str(value).strip()
                                break
                
                # Map designer-specific fields
                designer_mappings = {
                    'designer_portfolio_url': ['Portfolio Link'],
                    'figma_profile': ['Figma Profile'],
                    'figma_rating': ['Figma proficiency (1=Beginner, 5=Expert)'],
                    'ui_design_rating': ['UI Design proficiency (1=Beginner, 5=Expert)'],
                    'ux_research_rating': ['UX Design & User Research proficiency (1=Beginner, 5=Expert)'],
                    'prototyping_rating': ['Prototyping & Interactions proficiency (1=Beginner, 5=Expert)'],
                    'design_systems_rating': ['Design Systems proficiency (1=Beginner, 5=Expert)'],
                    'responsive_design_rating': ['Responsive Design proficiency (1=Beginner, 5=Expert)'],
                    'design_approach': ['How do you approach a new design project? (Max 150 words)'],
                    'design_concepts_familiarity': ['Are you familiar with these concepts?'],
                    'worked_with_developers': ['Have you worked with developers before?'],
                    'design_handoff_process': ['If Yes, how did you hand off designs?'],
                    'web_tech_understanding': ['Do you understand basic web technologies?'],
                    'best_project_description': ['Describe your best UI/UX project: (Max 200 words)'],
                    'design_platforms': ['Have you designed for any of these?'],
                }
                
                for field, possible_names in designer_mappings.items():
                    for name in possible_names:
                        if name in row.index:
                            value = row[name]
                            # Ensure we get scalar value if it's a Series
                            if hasattr(value, 'iloc'):
                                value = value.iloc[0] if len(value) > 0 else None
                            elif isinstance(value, pd.Series):
                                value = value.iloc[0] if len(value) > 0 else None
                            
                            if value is not None and pd.notna(value):
                                if 'rating' in field and value:
                                    candidate_dict[field] = parse_skill_rating(value)
                                elif str(value).strip():
                                    candidate_dict[field] = str(value).strip()
                                break
                
                # Create CandidateData object
                if candidate_dict.get('roll_number') and candidate_dict.get('full_name'):
                    try:
                        candidate = CandidateData(**candidate_dict)
                        candidates.append(candidate)
                    except Exception as model_error:
                        self.logger.error(f"Error creating CandidateData at row {idx}: {model_error}")
                        self.logger.error(f"Candidate dict keys: {list(candidate_dict.keys())}")
                        continue
                    
            except Exception as e:
                self.logger.error(f"Error parsing candidate at row {idx}: {e}")
                import traceback
                self.logger.error(f"Traceback: {traceback.format_exc()}")
                continue
        
        self.logger.info(f"Parsed {len(candidates)} valid candidates")
        return candidates
    
    def get_unprocessed_candidates(self, candidates: List[CandidateData]) -> List[CandidateData]:
        """Filter out already processed candidates."""
        unprocessed = []
        
        for candidate in candidates:
            if candidate.roll_number not in self.processed_records:
                unprocessed.append(candidate)
            else:
                existing = self.processed_records[candidate.roll_number]
                if existing.status in [ProcessingStatus.FAILED, ProcessingStatus.PENDING]:
                    # Retry failed or pending candidates
                    unprocessed.append(candidate)
        
        self.logger.info(f"Found {len(unprocessed)} unprocessed candidates")
        return unprocessed
    
    def save_processing_record(self, record: ProcessingRecord) -> None:
        """Save a processing record."""
        self.processed_records[record.roll_number] = record
        
        # Update CSV file
        records_list = []
        for r in self.processed_records.values():                records_list.append({
                'timestamp': r.timestamp,
                'roll_number': str(r.roll_number),
                'full_name': r.full_name,
                'final_score': r.final_score,
                'status': r.status.value if hasattr(r.status, 'value') else str(r.status),
                'processed_at': r.processed_at.isoformat(),
                'error_message': r.error_message
            })
        
        df = pd.DataFrame(records_list)
        df.to_csv(config.paths.screening_csv, index=False)
        
        self.logger.debug(f"Saved processing record for {record.roll_number}")
    
    def get_processing_stats(self) -> Dict[str, int]:
        """Get processing statistics."""
        stats = {
            'total': len(self.processed_records),
            'completed': 0,
            'failed': 0,
            'pending': 0,
            'in_progress': 0
        }
        
        for record in self.processed_records.values():
            if record.status == ProcessingStatus.COMPLETED:
                stats['completed'] += 1
            elif record.status == ProcessingStatus.FAILED:
                stats['failed'] += 1
            elif record.status == ProcessingStatus.PENDING:
                stats['pending'] += 1
            elif record.status == ProcessingStatus.IN_PROGRESS:
                stats['in_progress'] += 1
        
        return stats
    
    def group_candidates_by_role(self, candidates: List[CandidateData]) -> Dict[Role, List[CandidateData]]:
        """Group candidates by their role."""
        grouped = {Role.DEVELOPER: [], Role.DESIGNER: []}
        
        for candidate in candidates:
            if candidate.role in grouped:
                grouped[candidate.role].append(candidate)
        
        return grouped
