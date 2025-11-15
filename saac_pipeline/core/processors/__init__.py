"""Core processors for the SAAC pipeline."""

from .csv_processor import CSVProcessor
from .candidate_parser import CandidateParser
from .resume_processor import ResumeProcessor

__all__ = ['CSVProcessor', 'CandidateParser', 'ResumeProcessor', 'DataProcessor']


class DataProcessor(CSVProcessor):
    """Unified data processor that combines CSV processing and candidate parsing."""
    
    def __init__(self):
        super().__init__()
        self.candidate_parser = CandidateParser()
    
    def parse_candidates(self, df):
        """Parse candidates using the dedicated parser."""
        return self.candidate_parser.parse_candidates(df)
