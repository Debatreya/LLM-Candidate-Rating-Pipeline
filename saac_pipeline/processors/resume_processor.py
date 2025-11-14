"""Resume processing and content extraction."""

import asyncio
import aiohttp
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
import logging
import PyPDF2
import io

from saac_pipeline.models import CandidateData
from saac_pipeline.config import config
from saac_pipeline.utils import (
    setup_logging, extract_drive_file_id, get_direct_drive_url,
    download_file, detect_file_extension, sanitize_filename
)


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
    
    async def _download_resume(self, candidate: CandidateData, resume_url: str) -> Optional[Path]:
        """Download resume file from URL."""
        
        try:
            # Handle Google Drive URLs
            if "drive.google.com" in resume_url:
                file_id = extract_drive_file_id(resume_url)
                if file_id:
                    download_url = get_direct_drive_url(file_id)
                else:
                    self.logger.error(f"Could not extract Google Drive file ID from: {resume_url}")
                    return None
            else:
                download_url = resume_url
            
            # Determine file extension
            async with aiohttp.ClientSession() as session:
                # Get headers first to determine content type
                try:
                    async with session.head(download_url, timeout=10) as response:
                        content_type = response.headers.get('content-type', '')
                        extension = detect_file_extension(content_type, download_url)
                except:
                    extension = 'pdf'  # Default to PDF
                
                # Create file path
                resume_path = config.paths.get_resume_path(candidate.roll_number, extension)
                
                # Download the file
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
                    return None
        
        except Exception as e:
            self.logger.error(f"Error downloading resume for {candidate.roll_number}: {e}")
            return None
    
    async def _extract_text_from_resume(self, resume_path: Path) -> Optional[str]:
        """Extract text content from resume file."""
        
        if not resume_path.exists():
            return None
        
        try:
            extension = resume_path.suffix.lower()
            
            if extension == '.pdf':
                return await self._extract_pdf_text(resume_path)
            elif extension in ['.doc', '.docx']:
                return await self._extract_doc_text(resume_path)
            elif extension == '.txt':
                return await self._extract_txt_text(resume_path)
            else:
                self.logger.warning(f"Unsupported resume format: {extension}")
                return None
                
        except Exception as e:
            self.logger.error(f"Error extracting text from {resume_path}: {e}")
            return None
    
    async def _extract_pdf_text(self, pdf_path: Path) -> Optional[str]:
        """Extract text from PDF file."""
        
        try:
            text_content = []
            
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                for page_num in range(len(pdf_reader.pages)):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text()
                    if text.strip():
                        text_content.append(text.strip())
            
            if text_content:
                full_text = '\n\n'.join(text_content)
                # Clean up the text
                full_text = self._clean_extracted_text(full_text)
                return full_text
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error extracting PDF text from {pdf_path}: {e}")
            return None
    
    async def _extract_doc_text(self, doc_path: Path) -> Optional[str]:
        """Extract text from DOC/DOCX file."""
        
        try:
            # Try to use python-docx for .docx files
            if doc_path.suffix.lower() == '.docx':
                try:
                    import docx
                    doc = docx.Document(doc_path)
                    text_content = []
                    
                    for paragraph in doc.paragraphs:
                        if paragraph.text.strip():
                            text_content.append(paragraph.text.strip())
                    
                    if text_content:
                        full_text = '\n\n'.join(text_content)
                        return self._clean_extracted_text(full_text)
                
                except ImportError:
                    self.logger.warning("python-docx not available, cannot extract DOCX text")
                except Exception as e:
                    self.logger.error(f"Error extracting DOCX text: {e}")
            
            # For .doc files or if docx extraction fails, we might need additional libraries
            # For now, return a placeholder
            self.logger.warning(f"DOC/DOCX text extraction not fully implemented for {doc_path}")
            return None
            
        except Exception as e:
            self.logger.error(f"Error extracting DOC text from {doc_path}: {e}")
            return None
    
    async def _extract_txt_text(self, txt_path: Path) -> Optional[str]:
        """Extract text from TXT file."""
        
        try:
            with open(txt_path, 'r', encoding='utf-8', errors='ignore') as file:
                text = file.read()
                return self._clean_extracted_text(text) if text.strip() else None
        
        except Exception as e:
            self.logger.error(f"Error extracting TXT text from {txt_path}: {e}")
            return None
    
    def _clean_extracted_text(self, text: str) -> str:
        """Clean and normalize extracted text."""
        
        if not text:
            return ""
        
        # Remove excessive whitespace
        import re
        text = re.sub(r'\s+', ' ', text)
        
        # Remove common PDF extraction artifacts
        text = re.sub(r'[^\w\s\-.,;:()\[\]{}\'\"@#$%&*+=<>?/\\]', ' ', text)
        
        # Remove excessive newlines
        text = re.sub(r'\n\s*\n', '\n\n', text)
        
        # Trim and return
        return text.strip()
    
    async def batch_process_resumes(
        self, 
        candidates: list[CandidateData],
        max_concurrent: int = 5
    ) -> Dict[str, Tuple[Optional[str], Optional[Path]]]:
        """Process multiple resumes concurrently."""
        
        semaphore = asyncio.Semaphore(max_concurrent)
        results = {}
        
        async def process_single(candidate: CandidateData) -> None:
            async with semaphore:
                try:
                    text, path = await self.process_resume(candidate)
                    results[candidate.roll_number] = (text, path)
                except Exception as e:
                    self.logger.error(f"Batch processing error for {candidate.roll_number}: {e}")
                    results[candidate.roll_number] = (None, None)
        
        # Create tasks for all candidates
        tasks = [process_single(candidate) for candidate in candidates]
        
        # Wait for all tasks to complete
        await asyncio.gather(*tasks, return_exceptions=True)
        
        self.logger.info(f"Batch processed {len(candidates)} resumes, {sum(1 for r in results.values() if r[0] is not None)} successful")
        
        return results
    
    def get_resume_stats(self, resume_text: Optional[str]) -> Dict[str, Any]:
        """Get statistics about the resume content."""
        
        if not resume_text:
            return {
                "character_count": 0,
                "word_count": 0,
                "has_contact": False,
                "has_experience": False,
                "has_education": False,
                "has_skills": False,
                "tech_keywords": []
            }
        
        # Basic stats
        character_count = len(resume_text)
        word_count = len(resume_text.split())
        
        # Content analysis
        text_lower = resume_text.lower()
        
        has_contact = any(keyword in text_lower for keyword in ['email', 'phone', 'contact', '@'])
        has_experience = any(keyword in text_lower for keyword in ['experience', 'work', 'internship', 'project'])
        has_education = any(keyword in text_lower for keyword in ['education', 'university', 'college', 'degree'])
        has_skills = any(keyword in text_lower for keyword in ['skills', 'technology', 'programming', 'languages'])
        
        # Technical keywords
        tech_keywords = []
        common_tech = [
            'javascript', 'python', 'java', 'react', 'nextjs', 'node.js', 'typescript',
            'html', 'css', 'sql', 'mongodb', 'git', 'github', 'docker', 'aws',
            'figma', 'photoshop', 'illustrator', 'ui', 'ux', 'design'
        ]
        
        for tech in common_tech:
            if tech in text_lower:
                tech_keywords.append(tech)
        
        return {
            "character_count": character_count,
            "word_count": word_count,
            "has_contact": has_contact,
            "has_experience": has_experience,
            "has_education": has_education,
            "has_skills": has_skills,
            "tech_keywords": tech_keywords
        }
