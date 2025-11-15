"""Resume processing and text extraction."""

import asyncio
from pathlib import Path
from typing import Optional, Tuple
import logging
import pypdfium2 as pdfium
import docx

from saac_pipeline.models import CandidateData
from saac_pipeline.config import config
from saac_pipeline.utils import setup_logging, extract_drive_file_id
from saac_pipeline.services.google_drive import download_file_from_drive


class ResumeProcessor:
    """Handles resume downloading and text extraction."""

    def __init__(self):
        self.logger = setup_logging()

    async def process_resume(self, candidate: CandidateData) -> Tuple[Optional[str], Optional[Path]]:
        """Download and extract text from candidate's resume."""
        resume_url = candidate.resume_link
        if not resume_url or not resume_url.strip():
            self.logger.warning(f"No resume URL provided for {candidate.roll_number}")
            return None, None

        try:
            # Download resume
            resume_path = await self._download_resume(candidate, resume_url)
            if not resume_path or not resume_path.exists():
                self.logger.error(f"Failed to download resume for {candidate.roll_number}")
                return None, None

            # Extract text content
            resume_text = await self._extract_text_from_resume(resume_path)
            if not resume_text:
                self.logger.warning(f"No text extracted from resume for {candidate.roll_number}")
                return None, resume_path

            self.logger.info(f"Successfully processed resume for {candidate.roll_number}: {len(resume_text)} characters")
            return resume_text, resume_path

        except Exception as e:
            self.logger.error(f"Error processing resume for {candidate.roll_number}: {e}")
            return None, None

    async def _extract_text_from_resume(self, resume_path: Path) -> Optional[str]:
        """Extract text from a resume file (PDF or DOCX)."""
        if not resume_path.exists():
            self.logger.error(f"Resume file not found at {resume_path}")
            return None

        try:
            text = ""
            if resume_path.suffix.lower() == '.pdf':
                with pdfium.PdfDocument(resume_path) as doc:
                    for page in doc:
                        text += page.get_textpage().get_text_range()
            elif resume_path.suffix.lower() in ['.docx', '.doc']:
                document = docx.Document(resume_path)
                for para in document.paragraphs:
                    text += para.text + '\n'

            if not text.strip():
                self.logger.warning(f"No text could be extracted from {resume_path}")
                return None

            return text

        except Exception as e:
            self.logger.error(f"Error extracting text from {resume_path}: {e}")
            return None

    async def _download_resume(self, candidate: CandidateData, resume_url: str) -> Optional[Path]:
        """Download resume file from URL."""
        self.logger.info(f"Starting resume download for {candidate.roll_number} from {resume_url}")
        
        try:
            if "drive.google.com" in resume_url:
                file_id = extract_drive_file_id(resume_url)
                if not file_id:
                    self.logger.error(f"Could not extract Google Drive file ID from: {resume_url}")
                    return None
                
                resume_path = config.paths.get_resume_path(candidate.roll_number, 'pdf')
                self.logger.info(f"Downloading Google Drive file ID {file_id} for {candidate.roll_number}")
                
                success = await asyncio.to_thread(download_file_from_drive, file_id, str(resume_path))
                
                if success and resume_path.exists() and resume_path.stat().st_size > 0:
                    return resume_path
                else:
                    self.logger.error(f"Resume download from Google Drive failed for {candidate.roll_number}")
                    if resume_path.exists():
                        resume_path.unlink()
                    return None
            else:
                self.logger.error(f"Unsupported resume URL format: {resume_url}")
                return None

        except Exception as e:
            self.logger.error(f"Error downloading resume for {candidate.roll_number}: {e}")
            return None
