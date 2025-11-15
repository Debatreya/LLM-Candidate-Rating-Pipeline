"""Gemini AI client for content generation."""

import asyncio
import logging
from typing import Optional, List
import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold

from saac_pipeline.config import config
from saac_pipeline.utils import setup_logging


class GeminiClient:
    """Client for Google's Gemini AI API."""
    
    def __init__(self):
        self.logger = setup_logging()
        self.api_key = config.settings.gemini_api_key
        
        # Configure the Gemini SDK
        genai.configure(api_key=self.api_key)
        
        # Configure safety settings to be less restrictive for business use
        self.safety_settings = {
            HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
        }
        
    async def generate_content(
        self,
        prompt: str,
        model: str = "gemini-2.5-flash", # Use the latest model as requested
        temperature: float = 0.7,
        max_tokens: int = 8000 # Increased token limit for more detailed reports
    ) -> Optional[str]:
        """Generate content using Gemini SDK, with model fallback and retry logic."""

        # A focused list of models to try, prioritizing gemini-2.5-flash
        models_to_try = [model, "gemini-2.5-flash-lite", "gemini-2.5-pro"]

        for model_to_try in models_to_try:
            for attempt in range(3): # 3 retries per model
                try:
                    # Configure generation parameters
                    generation_config = genai.GenerationConfig(
                        temperature=temperature,
                        max_output_tokens=max_tokens,
                        top_p=0.8,
                        top_k=40
                    )
                    
                    # Initialize the model
                    model_instance = genai.GenerativeModel(
                        model_name=model_to_try,
                        generation_config=generation_config,
                        safety_settings=self.safety_settings
                    )
                    
                    # Generate content - run in executor for async compatibility
                    response = await asyncio.get_event_loop().run_in_executor(
                        None, 
                        model_instance.generate_content, 
                        prompt
                    )
                    
                    if response and response.text:
                        self.logger.info(f"Successfully generated content with model: {model_to_try}")
                        return response.text.strip()
                    else:
                        self.logger.warning(f"Model {model_to_try} returned empty response")
                        break
                        
                except Exception as e:
                    error_msg = str(e)
                    
                    if "quota" in error_msg.lower() or "rate" in error_msg.lower():
                        wait_time = (2 ** attempt) * 2
                        self.logger.warning(
                            f"Rate limited on model {model_to_try} (attempt {attempt + 1}/3). "
                            f"Retrying in {wait_time}s. Error: {error_msg}"
                        )
                        await asyncio.sleep(wait_time)
                        continue
                        
                    elif "not found" in error_msg.lower() or "invalid" in error_msg.lower():
                        self.logger.warning(f"Model {model_to_try} not available. Error: {error_msg}")
                        break
                        
                    else:
                        self.logger.error(f"Error with model {model_to_try} (attempt {attempt + 1}/3): {error_msg}")
                        if attempt == 2:  # Last attempt for this model
                            break
                        await asyncio.sleep(2)
                        continue
            
        self.logger.error("Failed to get a successful response from any Gemini model after all retries.")
        return None
