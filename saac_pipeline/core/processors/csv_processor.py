"""CSV data fetching and processing."""

import pandas as pd
import aiohttp
from datetime import datetime
from typing import Dict, List
import logging

from saac_pipeline.models import ProcessingRecord, ProcessingStatus
from saac_pipeline.config import config
from saac_pipeline.utils import setup_logging


class CSVProcessor:
    """Handles CSV data loading and processing."""
    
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
                    self.processed_records[str(row['roll_number'])] = record
                    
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
                        
                        # Save CSV files
                        saac_csv_path = config.paths.input_dir / "SAAC.csv"
                        with open(saac_csv_path, 'w', encoding='utf-8') as f:
                            f.write(content)
                        self.logger.info(f"Saved CSV data to {saac_csv_path}")
                        
                        # Save timestamped backup
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        backup_path = config.paths.input_dir / f"backup_{timestamp}.csv"
                        with open(backup_path, 'w', encoding='utf-8') as f:
                            f.write(content)
                        
                        # Parse CSV
                        from io import StringIO
                        df = pd.read_csv(StringIO(content))
                        self.logger.info(f"Fetched CSV with {len(df)} rows")
                        return df
                    else:
                        self.logger.error(f"Failed to fetch CSV data: HTTP {response.status}")
                        raise Exception(f"HTTP {response.status}")
        except Exception as e:
            self.logger.error(f"Error fetching CSV data: {e}")
            raise
    
    def get_unprocessed_candidates(self, all_candidates: List) -> List:
        """Filter out already processed candidates."""
        unprocessed = []
        for candidate in all_candidates:
            if candidate.roll_number not in self.processed_records:
                unprocessed.append(candidate)
            else:
                existing_record = self.processed_records[candidate.roll_number]
                if existing_record.status == ProcessingStatus.FAILED:
                    unprocessed.append(candidate)
                    
        return unprocessed
    
    def save_processing_records(self, records: List[ProcessingRecord]) -> None:
        """Save processing records to CSV."""
        for record in records:
            self.processed_records[record.roll_number] = record
        
        records_data = []
        for record in self.processed_records.values():
            records_data.append({
                'timestamp': record.timestamp,
                'roll_number': record.roll_number,
                'full_name': record.full_name,
                'final_score': record.final_score,
                'status': record.status.value,
                'processed_at': record.processed_at,
                'error_message': record.error_message
            })
        
        df = pd.DataFrame(records_data)
        df.to_csv(config.paths.screening_csv, index=False)
        self.logger.info(f"Saved {len(records)} processing records")
    
    def normalize_csv_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize CSV data - delegate to candidate parser."""
        from .candidate_parser import CandidateParser
        parser = CandidateParser()
        return parser._normalize_dataframe(df)
    
    def get_unprocessed_candidates(self, candidates: List) -> List:
        """Filter out already processed candidates."""
        unprocessed = []
        for candidate in candidates:
            if candidate.roll_number not in self.processed_records:
                unprocessed.append(candidate)
            else:
                existing_record = self.processed_records[candidate.roll_number]
                # Retry failed candidates
                if existing_record.status == ProcessingStatus.FAILED:
                    unprocessed.append(candidate)
        return unprocessed
    
    def save_processing_record(self, record: ProcessingRecord) -> None:
        """Save a single processing record."""
        self.save_processing_records([record])
    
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
    
    def group_candidates_by_role(self, candidates: List) -> Dict:
        """Group candidates by their role."""
        from saac_pipeline.models import Role
        grouped = {Role.DEVELOPER: [], Role.DESIGNER: []}
        
        for candidate in candidates:
            if candidate.role in grouped:
                grouped[candidate.role].append(candidate)
        
        return grouped
