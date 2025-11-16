"""Utility functions for SAAC pipeline."""

import logging
import asyncio
import aiohttp
import pandas as pd
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from urllib.parse import urlparse
import re

from saac_pipeline.config import config


def setup_logging() -> logging.Logger:
    """Set up logging configuration."""
    logger = logging.getLogger("saac_pipeline")
    logger.setLevel(getattr(logging, config.settings.log_level.upper()))
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    
    # File handler
    file_handler = logging.FileHandler(config.paths.base / config.settings.log_file)
    file_handler.setLevel(logging.DEBUG)
    
    # Formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    console_handler.setFormatter(formatter)
    file_handler.setFormatter(formatter)
    
    # Add handlers
    if not logger.handlers:
        logger.addHandler(console_handler)
        logger.addHandler(file_handler)
    
    return logger


async def download_file(
    session: aiohttp.ClientSession,
    url: str,
    destination: Path,
    timeout: int = 60  # Increased timeout for larger files
) -> bool:
    """
    Download a file from a URL to a destination, with special handling for Google Drive links.
    """
    logger = logging.getLogger("saac_pipeline")
    download_url = url

    # Check if the URL is a Google Drive link and transform it
    if "drive.google.com" in url:
        file_id = extract_drive_file_id(url)
        if file_id:
            download_url = get_direct_drive_url(file_id)
            logger.info(f"Google Drive link detected. Using direct download URL: {download_url}")
        else:
            logger.warning(f"Could not extract Google Drive file ID from {url}. Proceeding with original URL.")

    try:
        # First attempt to download the file
        async with session.get(download_url, timeout=timeout, allow_redirects=True) as response:
            if response.status == 200:
                # Check if we got an HTML page (like a confirmation page) instead of a file
                if 'text/html' in response.headers.get('Content-Type', ''):
                    content = await response.text()
                    # Look for the confirmation link on the virus scan page
                    confirm_match = re.search(r'href="(/uc\?export=download&amp;confirm=([a-zA-Z0-9_-]+))"', content)
                    if confirm_match:
                        confirm_path = confirm_match.group(1).replace("&amp;", "&")
                        # The base URL for the confirmation link is the same as the initial request's host
                        base_url = f"{response.url.scheme}://{response.url.host}"
                        confirm_url = f"{base_url}{confirm_path}"
                        
                        logger.info(f"Google Drive requires confirmation. Following redirect to: {confirm_url}")

                        # Make the second request to the confirmation URL
                        async with session.get(confirm_url, timeout=timeout, allow_redirects=True) as final_response:
                            if final_response.status == 200:
                                file_content = await final_response.read()
                                with open(destination, 'wb') as f:
                                    f.write(file_content)
                                logger.info(f"Successfully downloaded file from {url} to {destination}")
                                return True
                            else:
                                logger.error(f"Failed to download after confirmation from {confirm_url}. Status: {final_response.status}")
                                return False
                    else:
                        logger.warning(f"Downloaded an HTML file from {url}, but could not find a confirmation link.")
                        # Save the HTML for debugging
                        with open(destination.with_suffix('.html'), 'w') as f:
                            f.write(content)
                        return False

                # If not HTML, assume it's the file content and write it
                file_content = await response.read()
                with open(destination, 'wb') as f:
                    f.write(file_content)
                logger.info(f"Successfully downloaded file from {url} to {destination}")
                return True
            else:
                logger.error(f"Failed to download {download_url}. Status: {response.status}")
                return False
    except asyncio.TimeoutError:
        logger.error(f"Timeout error when trying to download {download_url}")
        return False
    except Exception as e:
        logger.error(f"An unexpected error occurred while downloading {download_url}: {e}")
        return False


def extract_drive_file_id(url: str) -> Optional[str]:
    """Extract Google Drive file ID from various URL formats."""
    patterns = [
        r'/file/d/([a-zA-Z0-9-_]+)',
        r'id=([a-zA-Z0-9-_]+)',
        r'/open\?id=([a-zA-Z0-9-_]+)',
        r'/view\?usp=sharing.*id=([a-zA-Z0-9-_]+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def get_direct_drive_url(file_id: str) -> str:
    """Convert Google Drive file ID to direct download URL."""
    return f"https://drive.google.com/uc?export=download&id={file_id}"


def extract_github_username(url: str) -> Optional[str]:
    """Extract GitHub username from GitHub URL."""
    patterns = [
        r'github\.com/([^/]+)/?$',
        r'github\.com/([^/]+)/[^/]+',
    ]
    
    # Don't convert to lowercase! GitHub usernames are case-sensitive
    for pattern in patterns:
        match = re.search(pattern, url, re.IGNORECASE)
        if match:
            username = match.group(1)
            # Filter out common GitHub paths (case-insensitive check)
            if username.lower() not in ['orgs', 'settings', 'notifications', 'explore']:
                return username  # Return original case
    return None


def normalize_github_url(input_url: str) -> Optional[str]:
    """Convert GitHub username or partial URL to full GitHub URL."""
    if not input_url or not input_url.strip():
        return None
    
    input_url = input_url.strip()
    
    # If it's already a full GitHub URL, return as-is
    if input_url.startswith('https://github.com/') or input_url.startswith('http://github.com/'):
        return input_url
    
    # If it's github.com/username, add https
    if input_url.startswith('github.com/'):
        return f"https://{input_url}"
    
    # If it's just a username (no spaces, no special chars except allowed ones)
    if re.match(r'^[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?$', input_url):
        return f"https://github.com/{input_url}"
    
    return None


def normalize_linkedin_url(input_url: str) -> Optional[str]:
    """Convert LinkedIn username or partial URL to full LinkedIn URL."""
    if not input_url or not input_url.strip():
        return None
    
    input_url = input_url.strip()
    
    # If it's already a full LinkedIn URL, return as-is
    if 'linkedin.com' in input_url.lower():
        return input_url
    
    # If it's just a username (no spaces, no special chars except allowed ones)
    if re.match(r'^[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?$', input_url):
        return f"https://www.linkedin.com/in/{input_url}"
    
    return None


def clean_text(text: str) -> str:
    """Clean and normalize text input."""
    if not text:
        return ""
    
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Remove special characters that might interfere with processing
    text = re.sub(r'[^\w\s\-.,;:()\[\]{}\'\"@#$%&*+=<>?/\\]', '', text)
    
    return text.strip()


def validate_email(email: str) -> bool:
    """Validate email address format."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def extract_hours_commitment(text: str) -> Optional[int]:
    """Extract numerical hours from commitment text."""
    if not text:
        return None
    
    # Look for patterns like "10 hours", "5-8 hours", "more than 15"
    patterns = [
        r'(\d+)\s*hours?',
        r'(\d+)\s*hrs?',
        r'(\d+)\s*h\b',
        r'more\s+than\s+(\d+)',
        r'(\d+)\s*-\s*\d+',  # Take the first number from range
        r'(\d+)',  # Any number
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text.lower())
        if match:
            try:
                return int(match.group(1))
            except (ValueError, IndexError):
                continue
    
    return None


def parse_skill_rating(value: Any) -> int:
    """Parse and validate skill rating (1-5)."""
    try:
        if isinstance(value, str):
            # Handle text like "4 - Good" or "Expert (5)"
            numbers = re.findall(r'\d+', value)
            if numbers:
                rating = int(numbers[0])
            else:
                # Handle text descriptions
                value_lower = value.lower()
                if 'expert' in value_lower or 'advanced' in value_lower:
                    rating = 5
                elif 'intermediate' in value_lower or 'good' in value_lower:
                    rating = 3
                elif 'beginner' in value_lower or 'basic' in value_lower:
                    rating = 1
                else:
                    rating = 0
        else:
            rating = int(value)
        
        # Clamp to valid range
        return max(0, min(5, rating))
        
    except (ValueError, TypeError):
        return 0


def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize column names to match expected format."""
    # Create a mapping of possible variations to standard names
    column_mapping = {}
    
    # Define standard column patterns
    patterns = {
        'timestamp': r'timestamp',
        'email': r'email.*address',
        'full_name': r'full.*name|name',
        'roll_number': r'roll.*number|roll.*no',
        'branch_code': r'branch.*code|branch',
        'year_of_study': r'year.*study|year',
        'phone_number': r'phone.*number|phone|mobile',
        'role': r'applying.*for|role',
        'motivation': r'why.*join.*saac',
        'time_commitment': r'hours.*per.*week|time.*commit',
        'github_url': r'github.*profile.*url|github.*url',
        'resume_link': r'upload.*resume|resume.*file',
    }
    
    # Match column names to patterns
    for col in df.columns:
        col_lower = col.lower()
        for standard_name, pattern in patterns.items():
            if re.search(pattern, col_lower):
                column_mapping[col] = standard_name
                break
    
    # Rename columns
    df_renamed = df.rename(columns=column_mapping)
    return df_renamed


def chunk_list(lst: List[Any], chunk_size: int) -> List[List[Any]]:
    """Split a list into chunks of specified size."""
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]


async def rate_limited_request(
    semaphore: asyncio.Semaphore,
    session: aiohttp.ClientSession,
    url: str,
    **kwargs
) -> Optional[aiohttp.ClientResponse]:
    """Make a rate-limited HTTP request."""
    async with semaphore:
        try:
            await asyncio.sleep(config.settings.request_delay_seconds)
            response = await session.get(url, **kwargs)
            return response
        except Exception as e:
            logger = logging.getLogger("saac_pipeline")
            logger.error(f"Request failed for {url}: {e}")
            return None


def format_score_breakdown(scores: Dict[str, int], max_scores: Dict[str, int]) -> str:
    """Format score breakdown for display."""
    lines = []
    total_score = sum(scores.values())
    max_total = sum(max_scores.values())
    
    lines.append(f"Total Score: {total_score}/{max_total}")
    lines.append("Breakdown:")
    
    for category, score in scores.items():
        max_score = max_scores.get(category, 0)
        percentage = (score / max_score * 100) if max_score > 0 else 0
        lines.append(f"  {category}: {score}/{max_score} ({percentage:.1f}%)")
    
    return "\n".join(lines)


def sanitize_filename(filename: str) -> str:
    """Sanitize filename for safe filesystem usage."""
    # Replace invalid characters
    invalid_chars = r'[<>:"/\\|?*]'
    sanitized = re.sub(invalid_chars, '_', filename)
    
    # Remove leading/trailing dots and spaces
    sanitized = sanitized.strip('. ')
    
    # Limit length
    if len(sanitized) > 200:
        sanitized = sanitized[:200]
    
    return sanitized or "unnamed"


def detect_file_extension(content_type: str, url: str) -> str:
    """Detect file extension from content type or URL."""
    # Content type mapping
    content_type_mapping = {
        'application/pdf': 'pdf',
        'application/msword': 'doc',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
        'text/plain': 'txt',
    }
    
    if content_type in content_type_mapping:
        return content_type_mapping[content_type]
    
    # Try to extract from URL
    parsed_url = urlparse(url)
    path = parsed_url.path.lower()
    
    if path.endswith('.pdf'):
        return 'pdf'
    elif path.endswith('.doc'):
        return 'doc'
    elif path.endswith('.docx'):
        return 'docx'
    elif path.endswith('.txt'):
        return 'txt'
    
    # Default to pdf for resumes
    return 'pdf'
