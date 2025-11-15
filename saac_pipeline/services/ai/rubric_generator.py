"""Rubric generation using AI."""

import json
from typing import List, Optional

from saac_pipeline.models import Role, ScoringRubric, RubricCategory
from saac_pipeline.utils import setup_logging
from .gemini_client import GeminiClient


class RubricGenerator:
    """Generates scoring rubrics using AI."""
    
    def __init__(self):
        self.gemini = GeminiClient()
        self.logger = setup_logging()
    
    async def generate_rubric(self, role: Role, form_headers: List[str]) -> Optional[ScoringRubric]:
        """Generate a scoring rubric for a specific role."""
        
        if role == Role.DEVELOPER:
            relevant_headers = [h for h in form_headers if any(keyword in h.lower() for keyword in [
                'next.js', 'typescript', 'tailwind', 'git', 'api', 'database', 'auth',
                'project', 'github', 'team', 'rebasing', 'merge', 'workflow'
            ])]
        else:  # Designer
            relevant_headers = [h for h in form_headers if any(keyword in h.lower() for keyword in [
                'figma', 'ui', 'ux', 'design', 'prototype', 'responsive', 'portfolio',
                'project', 'developer', 'handoff', 'web technologies'
            ])]
        
        prompt = f"""Act as the hiring manager for the 'Student Academic Activities Council' (SAAC), a college club responsible for developing, designing, and managing the official college website.

We are screening {role.value} applicants. Based on the form headers provided below, create a detailed marking scheme that totals **100 points**.

The scoring should be broken down into 4-5 key categories (e.g., 'Core Technical Skills', 'Project Portfolio & Proof of Work', 'Collaboration & Teamwork', 'Culture Fit & Motivation').

Form Headers for {role.value}:
{chr(10).join(f'- {header}' for header in relevant_headers)}

The output **must** be a valid JSON object that defines the categories, their point-weighting, and what to look for in each category to assign a low, medium, or high score.

Required JSON format:
{{
  "total_points": 100,
  "role": "{role.value}",
  "categories": {{
    "category_key": {{
      "name": "Category Display Name",
      "points": 30,
      "scoring_guide": "Detailed description of what to look for and how to score this category. Include specific criteria for low (0-30%), medium (31-70%), and high (71-100%) scores."
    }}
  }}
}}

Ensure the categories sum to exactly 100 points and provide comprehensive scoring guidelines."""

        response = await self.gemini.generate_content(prompt, temperature=0.3)
        
        if response:
            try:
                # Extract JSON from response
                json_start = response.find('{')
                json_end = response.rfind('}') + 1
                
                if json_start != -1 and json_end != -1:
                    json_str = response[json_start:json_end]
                    rubric_data = json.loads(json_str)
                    
                    # Convert to ScoringRubric object
                    categories = {}
                    for key, cat_data in rubric_data.get("categories", {}).items():
                        categories[key] = RubricCategory(
                            name=cat_data["name"],
                            points=cat_data["points"],
                            scoring_guide=cat_data["scoring_guide"]
                        )
                    
                    rubric = ScoringRubric(
                        total_points=rubric_data.get("total_points", 100),
                        role=role,
                        categories=categories
                    )
                    
                    if rubric.validate_total_points():
                        self.logger.info(f"Generated rubric for {role.value} with {len(categories)} categories")
                        return rubric
                    else:
                        self.logger.error(f"Rubric points don't sum to 100 for {role.value}")
                        return None
                        
            except json.JSONDecodeError as e:
                self.logger.error(f"Failed to parse rubric JSON: {e}")
                self.logger.debug(f"Response was: {response}")
                return None
        
        return None
