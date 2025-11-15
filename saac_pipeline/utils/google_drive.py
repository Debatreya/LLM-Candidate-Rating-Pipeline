"""Google Drive API utility functions."""

import logging
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload
from google.oauth2.service_account import Credentials
import io
import os
from saac_pipeline.config import config

logger = logging.getLogger(__name__)

def get_drive_service():
    """Build and return a Google Drive service object."""
    try:
        # Check if we have a service account file
        service_account_file = config.settings.google_service_account_file or config.settings.google_drive_api_key
        
        if service_account_file and os.path.exists(service_account_file):
            # Use service account authentication
            logger.info(f"Using service account file: {service_account_file}")
            credentials = Credentials.from_service_account_file(
                service_account_file,
                scopes=['https://www.googleapis.com/auth/drive.readonly']
            )
            service = build('drive', 'v3', credentials=credentials)
            return service
        elif config.settings.google_drive_api_key and not os.path.exists(config.settings.google_drive_api_key):
            # Use API key authentication (if it's actually an API key, not a file path)
            api_key = config.settings.google_drive_api_key
            logger.info(f"Using API key authentication")
            service = build('drive', 'v3', developerKey=api_key)
            return service
        else:
            logger.error("No valid Google Drive authentication configured")
            return None
            
    except Exception as e:
        logger.error(f"Failed to create Google Drive service: {e}")
        return None

def download_file_from_drive(file_id: str, destination_path: str) -> bool:
    """
    Downloads a file from Google Drive using its file ID.
    First tries authenticated access, then falls back to public access if permission denied.
    """
    service = get_drive_service()
    if not service:
        logger.warning(f"Could not create Google Drive service, trying public access for file {file_id}")
        return _download_publicly_shared_file(file_id, destination_path)

    try:
        request = service.files().get_media(fileId=file_id)
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        
        done = False
        while not done:
            status, done = downloader.next_chunk()
            logger.info(f"Download {int(status.progress() * 100)}%.")

        # Go to the beginning of the BytesIO buffer
        fh.seek(0)

        with open(destination_path, 'wb') as f:
            f.write(fh.read())
        
        logger.info(f"Successfully downloaded file with ID {file_id} to {destination_path}")
        return True

    except HttpError as error:
        if error.resp.status == 404 or error.resp.status == 403:
            logger.warning(f"File {file_id} not accessible via service account (status {error.resp.status}), trying public access")
            return _download_publicly_shared_file(file_id, destination_path)
        else:
            logger.error(f"An HTTP error occurred while downloading file {file_id}: {error}")
            return False
    except Exception as e:
        logger.error(f"An unexpected error occurred while downloading file {file_id}: {e}")
        logger.warning(f"Trying public access for file {file_id}")
        return _download_publicly_shared_file(file_id, destination_path)


def _download_publicly_shared_file(file_id: str, destination_path: str) -> bool:
    """
    Download a publicly shared Google Drive file using direct URL access.
    This method doesn't require authentication but only works for publicly shared files.
    """
    import aiohttp
    import asyncio
    import re
    
    async def _async_download():
        download_url = f"https://drive.google.com/uc?export=download&id={file_id}"
        
        try:
            async with aiohttp.ClientSession() as session:
                # First attempt to download
                async with session.get(download_url, timeout=60, allow_redirects=True) as response:
                    if response.status == 200:
                        # Check if we got an HTML page (confirmation page) instead of a file
                        content_type = response.headers.get('Content-Type', '')
                        if 'text/html' in content_type:
                            content = await response.text()
                            # Look for the confirmation link
                            confirm_match = re.search(r'href="(/uc\?export=download&amp;confirm=([a-zA-Z0-9_-]+)&amp;id=' + file_id + ')"', content)
                            if confirm_match:
                                confirm_path = confirm_match.group(1).replace("&amp;", "&")
                                confirm_url = f"https://drive.google.com{confirm_path}"
                                
                                logger.info(f"Following Google Drive confirmation link for file {file_id}")
                                # Make the second request to get the actual file
                                async with session.get(confirm_url, timeout=60, allow_redirects=True) as final_response:
                                    if final_response.status == 200:
                                        file_content = await final_response.read()
                                        with open(destination_path, 'wb') as f:
                                            f.write(file_content)
                                        logger.info(f"Successfully downloaded file {file_id} via public access to {destination_path}")
                                        return True
                                    else:
                                        logger.error(f"Failed to download after confirmation. Status: {final_response.status}")
                                        return False
                            else:
                                logger.error(f"Could not find confirmation link for file {file_id}")
                                return False
                        else:
                            # Direct file download
                            file_content = await response.read()
                            with open(destination_path, 'wb') as f:
                                f.write(file_content)
                            logger.info(f"Successfully downloaded file {file_id} via public access to {destination_path}")
                            return True
                    else:
                        logger.error(f"Failed to access file {file_id} publicly. Status: {response.status}")
                        return False
        except Exception as e:
            logger.error(f"Error downloading file {file_id} via public access: {e}")
            return False
    
    # Run the async download in a new event loop if needed
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If we're already in an event loop, we need to use run_in_executor
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, _async_download())
                return future.result(timeout=120)
        else:
            return asyncio.run(_async_download())
    except Exception as e:
        logger.error(f"Error running async download for file {file_id}: {e}")
        return False
