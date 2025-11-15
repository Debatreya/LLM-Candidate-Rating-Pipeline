import asyncio
import aiohttp
from pathlib import Path
from typing import Optional, Tuple
import logging
import pypdfium2 as pdfium
import docx

from saac_pipeline.models import CandidateData
from saac_pipeline.config import config
from saac_pipeline.utils import (
    setup_logging, extract_drive_file_id,
    download_file, detect_file_extension
)
from saac_pipeline.utils.google_drive import download_file_from_drive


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
                # Use pypdfium2 to open the PDF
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

        except pdfium.PdfiumError as pe:
            self.logger.error(f"Error extracting PDF text from {resume_path} with pypdfium2: {pe}")
            return f"Error extracting PDF: {pe}"
        except Exception as e:
            self.logger.error(f"An unexpected error occurred during text extraction from {resume_path}: {e}")
            return None

    async def _download_resume(self, candidate: CandidateData, resume_url: str) -> Optional[Path]:
        """Download resume file from URL."""
        self.logger.info(f"Starting resume download for {candidate.roll_number} from {resume_url}")
        
        try:
            # Handle Google Drive URLs
            if "drive.google.com" in resume_url:
                file_id = extract_drive_file_id(resume_url)
                if not file_id:
                    self.logger.error(f"Could not extract Google Drive file ID from: {resume_url}")
                    return None
                
                # For Google Drive, we don't know the extension beforehand.
                # We'll download it with a temporary name and then rename it.
                # Let's assume PDF for now as it's the most common.
                # A better approach would be to get metadata first.
                temp_path = config.paths.get_resume_path(candidate.roll_number, 'pdf')

                self.logger.info(f"Downloading Google Drive file ID {file_id} for {candidate.roll_number}")
                
                # The Google API client is not async, so we run it in a thread
                success = await asyncio.to_thread(
                    download_file_from_drive, file_id, temp_path
                )

                if success and temp_path.exists() and temp_path.stat().st_size > 0:
                    self.logger.debug(f"Downloaded resume for {candidate.roll_number}: {temp_path}")
                    return temp_path
                else:
                    self.logger.error(f"Resume download from Google Drive failed for {candidate.roll_number}")
                    if temp_path.exists():
                        temp_path.unlink()
                    return None

            # For non-Google Drive URLs, use the existing aiohttp method
            else:
                download_url = resume_url
                async with aiohttp.ClientSession() as session:
                    try:
                        async with session.head(download_url, timeout=10, allow_redirects=True) as response:
                            content_type = response.headers.get('content-type', '')
                            extension = detect_file_extension(content_type, download_url)
                    except asyncio.TimeoutError:
                        self.logger.warning(f"Timeout getting headers for {download_url}, defaulting to .pdf")
                        extension = 'pdf'
                    except Exception as e:
                        self.logger.warning(f"Could not determine file type for {download_url}: {e}. Defaulting to .pdf")
                        extension = 'pdf'

                    resume_path = config.paths.get_resume_path(candidate.roll_number, extension)

                    success = await download_file(
                        session,
                        download_url,
                        resume_path,
                        timeout=config.settings.resume_download_timeout
                    )

                    if success and resume_path.exists() and resume_path.stat().st_size > 0:
                        self.logger.debug(f"Downloaded resume for {candidate.roll_number}: {resume_path}")
                        return resume_path
                    else:
                        self.logger.error(f"Resume download failed or file is empty for {candidate.roll_number}")
                        if resume_path.exists():
                            resume_path.unlink()
                        return None

        except Exception as e:
            self.logger.error(f"Error downloading resume for {candidate.roll_number}: {e}")
            return None
