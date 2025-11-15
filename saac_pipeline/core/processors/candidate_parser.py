"""Candidate data parsing from CSV."""

import pandas as pd
from typing import List
import logging

from saac_pipeline.models import CandidateData
from saac_pipeline.utils import setup_logging, parse_skill_rating, normalize_column_names, normalize_github_url, normalize_linkedin_url


class CandidateParser:
    """Parses CSV data into CandidateData objects."""
    
    def __init__(self):
        self.logger = setup_logging()
    
    def parse_candidates(self, df: pd.DataFrame) -> List[CandidateData]:
        """Parse DataFrame into CandidateData objects."""
        df = self._normalize_dataframe(df)
        candidates = []
        
        for idx, row in df.iterrows():
            try:
                candidate_dict = {}
                
                # Map common fields
                candidate_dict.update(self._map_common_fields(row))
                
                # Map role-specific fields
                role = candidate_dict.get('Are you applying for?', '').lower()
                if 'develop' in role:
                    candidate_dict.update(self._map_developer_fields(row))
                elif 'design' in role:
                    candidate_dict.update(self._map_designer_fields(row))
                
                # Create CandidateData object
                if candidate_dict.get('roll_number') and candidate_dict.get('full_name'):
                    try:
                        candidate = CandidateData(**candidate_dict)
                        
                        # Normalize URLs after candidate creation
                        candidate = self._normalize_candidate_urls(candidate)
                        
                        candidates.append(candidate)
                    except Exception as model_error:
                        self.logger.error(f"Error creating CandidateData at row {idx}: {model_error}")
                        continue
                    
            except Exception as e:
                self.logger.error(f"Error parsing candidate at row {idx}: {e}")
                continue
        
        self.logger.info(f"Parsed {len(candidates)} valid candidates")
        return candidates
    
    def _normalize_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize column names and handle missing data."""
        df = normalize_column_names(df)
        df = df.fillna('')
        
        # Ensure required columns exist
        required_columns = ['timestamp', 'roll_number', 'full_name', 'email']
        for col in required_columns:
            if col not in df.columns:
                df[col] = ''
        
        return df
    
    def _map_common_fields(self, row: pd.Series) -> dict:
        """Map common fields that apply to all candidates."""
        field_mappings = {
            'timestamp': ['timestamp', 'Timestamp'],
            'email': ['email', 'Email Address', 'email_address'],
            'full_name': ['full_name', 'Full Name', 'name'],
            'roll_number': ['roll_number', 'Roll Number', 'roll_no'],
            'branch_code': ['branch_code', 'Branch code', 'branch'],
            'year_of_study': ['year_of_study', 'Year of Study', 'year'],
            'phone_number': ['phone_number', 'Phone Number', 'phone'],
            'Are you applying for?': ['Are you applying for?', 'role', 'position'],
            'Why do you want to join SAAC? (Max 150 words)': ['Why do you want to join SAAC? (Max 150 words)', 'motivation'],
            'How many hours per week can you commit to this project?': ['How many hours per week can you commit to this project?', 'time_commitment'],
            'Upload your Resume (File Type: PDF)': ['Upload your Resume (File Type: PDF)', 'resume_link'],
        }
        
        return self._extract_fields(row, field_mappings)
    
    def _map_developer_fields(self, row: pd.Series) -> dict:
        """Map developer-specific fields."""
        dev_mappings = {
            'github_url': ['GitHub Profile URL', 'github'],
            'nextjs_rating': ['Next.js / React.js proficiency (1=Beginner, 5=Expert)'],
            'typescript_rating': ['TypeScript proficiency (1=Beginner, 5=Expert)'],
            'complex_project_description': ['Describe your most complex development project'],
        }
        return self._extract_fields(row, dev_mappings, handle_ratings=True)
    
    def _map_designer_fields(self, row: pd.Series) -> dict:
        """Map designer-specific fields."""
        designer_mappings = {
            'designer_portfolio_url': ['Portfolio Link'],
            'figma_rating': ['Figma proficiency (1=Beginner, 5=Expert)'],
            'best_project_description': ['Describe your best UI/UX project'],
        }
        return self._extract_fields(row, designer_mappings, handle_ratings=True)
    
    def _extract_fields(self, row: pd.Series, field_mappings: dict, handle_ratings: bool = False) -> dict:
        """Extract fields from a row based on field mappings."""
        result = {}
        
        for target_field, possible_names in field_mappings.items():
            for column_name in possible_names:
                if column_name in row.index:
                    value = row[column_name]
                    
                    # Handle pandas Series
                    if isinstance(value, pd.Series):
                        value = value.iloc[0] if len(value) > 0 else None
                    
                    # Check if value is valid
                    if value is not None and pd.notna(value):
                        if handle_ratings and 'rating' in target_field and value:
                            result[target_field] = parse_skill_rating(value)
                        elif str(value).strip():
                            result[target_field] = str(value).strip()
                        break
        
        return result
    
    def _normalize_candidate_urls(self, candidate: CandidateData) -> CandidateData:
        """Normalize GitHub and LinkedIn URLs for candidates."""
        # Create a new candidate dict with normalized URLs
        candidate_dict = candidate.dict()
        
        # Normalize GitHub URL
        if candidate.github_url:
            normalized_github = normalize_github_url(candidate.github_url)
            if normalized_github:
                candidate_dict['github_url'] = normalized_github
                self.logger.debug(f"Normalized GitHub URL: {candidate.github_url} -> {normalized_github}")
        
        # Normalize LinkedIn URL
        if candidate.linkedin_url:
            normalized_linkedin = normalize_linkedin_url(candidate.linkedin_url)
            if normalized_linkedin:
                candidate_dict['linkedin_url'] = normalized_linkedin
                self.logger.debug(f"Normalized LinkedIn URL: {candidate.linkedin_url} -> {normalized_linkedin}")
        
        # Create new candidate with normalized URLs
        return CandidateData(**candidate_dict)
