"""Pipeline orchestrator for coordinating the entire SAAC screening process."""

import asyncio
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

from saac_pipeline.models import CandidateData, Role, ProcessingRecord, ProcessingStatus, ScoringRubric, RubricCategory
from saac_pipeline.config import config
from saac_pipeline.utils import setup_logging
from saac_pipeline.core.processors import DataProcessor, ResumeProcessor
from saac_pipeline.services.ai import (
    RubricGenerator, ResumeAnalyzer, GitHubAnalyzer, 
    ProjectAnalyzer, CollaborationAnalyzer
)
from saac_pipeline.services.report_synthesis import ReportManager


class PipelineOrchestrator:
    """Main orchestrator for the SAAC induction pipeline."""
    
    def __init__(self):
        self.logger = setup_logging()
        self.data_processor = DataProcessor()
        self.resume_processor = ResumeProcessor()
        self.report_manager = ReportManager()
        
        # AI analyzers
        self.rubric_generator = RubricGenerator()
        self.resume_analyzer = ResumeAnalyzer()
        self.github_analyzer = GitHubAnalyzer()
        self.project_analyzer = ProjectAnalyzer()
        self.collaboration_analyzer = CollaborationAnalyzer()
        
        # Cache for rubrics
        self.rubrics: Dict[Role, ScoringRubric] = {}
    
    async def run_pipeline(
        self, 
        roles_filter: Optional[List[Role]] = None,
        max_candidates: Optional[int] = None,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """Run the complete pipeline process."""
        
        self.logger.info("Starting SAAC induction pipeline")
        
        try:
            # Step 1: Fetch and process CSV data
            self.logger.info("Fetching CSV data from Google Sheets")
            raw_df = await self.data_processor.fetch_csv_data()
            
            # Step 2: Normalize and parse data
            self.logger.info("Parsing candidate data")
            normalized_df = self.data_processor.normalize_csv_data(raw_df)
            candidates = self.data_processor.parse_candidates(normalized_df)
            
            self.logger.info(f"Found {len(candidates)} total candidates")
            
            # Step 3: Filter candidates
            unprocessed_candidates = self.data_processor.get_unprocessed_candidates(candidates)
            
            if roles_filter:
                unprocessed_candidates = [
                    c for c in unprocessed_candidates 
                    if c.role in roles_filter
                ]
                self.logger.info(f"Filtered to {len(unprocessed_candidates)} candidates by role")
            
            if max_candidates:
                unprocessed_candidates = unprocessed_candidates[:max_candidates]
                self.logger.info(f"Limited to {max_candidates} candidates")
            
            if not unprocessed_candidates:
                self.logger.info("No candidates to process")
                return {"processed": 0, "failed": 0, "skipped": len(candidates)}
            
            if dry_run:
                self.logger.info(f"DRY RUN: Would process {len(unprocessed_candidates)} candidates")
                for candidate in unprocessed_candidates:                role_str = candidate.role.value
                self.logger.info(f"  - {candidate.full_name} ({candidate.roll_number}) - {role_str}")
                return {
                    "processed": 0, 
                    "failed": 0, 
                    "skipped": 0, 
                    "would_process": len(unprocessed_candidates)
                }
            
            # Step 4: Generate rubrics for each role
            await self._ensure_rubrics_generated(unprocessed_candidates)
            
            # Step 5: Group candidates by role for processing
            candidates_by_role = self.data_processor.group_candidates_by_role(unprocessed_candidates)
            
            # Step 6: Process candidates
            results = {"processed": 0, "failed": 0, "skipped": 0}
            
            for role, role_candidates in candidates_by_role.items():
                if not role_candidates:
                    continue
                
                self.logger.info(f"Processing {len(role_candidates)} {role.value} candidates")
                role_results = await self._process_candidates_batch(role_candidates, self.rubrics[role])
                
                results["processed"] += role_results["processed"]
                results["failed"] += role_results["failed"]
            
            self.logger.info(f"Pipeline completed: {results}")
            return results
            
        except Exception as e:
            self.logger.error(f"Pipeline failed: {e}")
            raise
    
    async def _ensure_rubrics_generated(self, candidates: List[CandidateData]) -> None:
        """Ensure rubrics are generated for all required roles."""
        
        required_roles = set(candidate.role for candidate in candidates)
        
        for role in required_roles:
            if role not in self.rubrics:
                role_str = role.value
                self.logger.info(f"Generating rubric for {role_str}")
                
                # Get form headers (simplified - would need actual headers from CSV)
                form_headers = self._get_form_headers_for_role(role)
                
                try:
                    rubric = await self.rubric_generator.generate_rubric(role, form_headers)
                    if rubric:
                        self.rubrics[role] = rubric
                        self.logger.info(f"Generated rubric for {role_str} with {len(rubric.categories)} categories")
                    else:
                        self.logger.warning(f"Failed to generate rubric for {role_str}, using fallback")
                        self.rubrics[role] = self._create_fallback_rubric(role)
                        
                except Exception as e:
                    self.logger.error(f"Error generating rubric for {role_str}: {e}")
                    self.rubrics[role] = self._create_fallback_rubric(role)
    
    def _get_form_headers_for_role(self, role: Role) -> List[str]:
        """Get relevant form headers for a specific role."""
        
        if role == Role.DEVELOPER:
            return [
                "Next.js / React.js proficiency",
                "TypeScript proficiency", 
                "TailwindCSS proficiency",
                "Git & GitHub proficiency",
                "RESTful APIs / Server Actions proficiency",
                "Database proficiency",
                "Authentication Systems proficiency",
                "GitHub Profile URL",
                "Open source contributions",
                "Team Git experience", 
                "Git concepts familiarity",
                "Complex development project description"
            ]
        else:  # Designer
            return [
                "Figma proficiency",
                "UI Design proficiency",
                "UX Design & User Research proficiency", 
                "Prototyping & Interactions proficiency",
                "Design Systems proficiency",
                "Responsive Design proficiency",
                "Portfolio Link",
                "Design approach methodology",
                "Developer collaboration experience",
                "Design handoff process",
                "Web technologies understanding",
                "Best UI/UX project description"
            ]
    
    def _create_fallback_rubric(self, role: Role) -> ScoringRubric:
        """Create a fallback rubric if AI generation fails."""
        
        if role == Role.DEVELOPER:
            categories = {
                "technical_skills": RubricCategory(
                    name="Technical Skills & Proficiency",
                    points=35,
                    scoring_guide="Score 0-10: Basic skills (1-2 avg rating). Score 11-25: Intermediate skills (3 avg rating). Score 26-35: Advanced skills (4-5 avg rating). Weight self-ratings heavily if resume analysis failed."
                ),
                "project_portfolio": RubricCategory(
                    name="Project Portfolio & Experience", 
                    points=30,
                    scoring_guide="Score 0-8: No/minimal projects. Score 9-20: Basic projects with some complexity. Score 21-30: Advanced projects with detailed descriptions, GitHub links, or live demos."
                ),
                "collaboration": RubricCategory(
                    name="Collaboration & Teamwork",
                    points=20,
                    scoring_guide="Score 0-5: No team experience. Score 6-13: Some Git knowledge, basic team work. Score 14-20: Strong Git workflow understanding, clear team experience."
                ),
                "motivation": RubricCategory(
                    name="Motivation & Cultural Fit",
                    points=15,
                    scoring_guide="Score 0-4: Generic motivation. Score 5-10: Good understanding of SAAC. Score 11-15: Excellent motivation, high time commitment, clear alignment."
                )
            }
        else:  # Designer
            categories = {
                "design_skills": RubricCategory(
                    name="Design Skills & Tools",
                    points=35,
                    scoring_guide="Score 0-10: Basic design knowledge (1-2 avg rating). Score 11-25: Intermediate Figma/UI skills (3 avg rating). Score 26-35: Advanced design system knowledge (4-5 avg rating)."
                ),
                "portfolio": RubricCategory(
                    name="Portfolio & Project Quality",
                    points=30,
                    scoring_guide="Score 0-8: No portfolio/minimal projects. Score 9-20: Good portfolio with some complexity. Score 21-30: Excellent portfolio with detailed process, multiple projects."
                ),
                "collaboration": RubricCategory(
                    name="Developer Collaboration",
                    points=20,
                    scoring_guide="Score 0-5: No dev collaboration. Score 6-13: Some understanding of handoff/web tech. Score 14-20: Strong dev collaboration experience."
                ),
                "motivation": RubricCategory(
                    name="Motivation & Process",
                    points=15,
                    scoring_guide="Score 0-4: Generic design interest. Score 5-10: Good design process understanding. Score 11-15: Excellent systematic approach and motivation."
                )
            }
        
        return ScoringRubric(
            total_points=100,
            role=role,
            categories=categories
        )
    
    async def _process_candidates_batch(
        self, 
        candidates: List[CandidateData], 
        rubric: ScoringRubric
    ) -> Dict[str, int]:
        """Process a batch of candidates with the same role."""
        
        results = {"processed": 0, "failed": 0}
        
        # Process with concurrency control
        semaphore = asyncio.Semaphore(config.settings.max_concurrent_requests)
        tasks = []
        
        for candidate in candidates:
            task = self._process_single_candidate(candidate, rubric, semaphore)
            tasks.append(task)
        
        # Execute all tasks
        task_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for i, result in enumerate(task_results):
            candidate = candidates[i]
            
            if isinstance(result, Exception):
                self.logger.error(f"Failed to process {candidate.roll_number}: {result}")
                results["failed"] += 1
                
                # Save failed record
                failed_record = self.report_manager.create_processing_record(
                    candidate, error=str(result)
                )
                self.data_processor.save_processing_record(failed_record)
                
            else:
                results["processed"] += 1
        
        return results
    
    async def _process_single_candidate(
        self, 
        candidate: CandidateData, 
        rubric: ScoringRubric, 
        semaphore: asyncio.Semaphore
    ) -> None:
        """Process a single candidate through the complete pipeline."""
        
        async with semaphore:
            self.logger.info(f"Processing {candidate.full_name} ({candidate.roll_number})")
            
            # Mark as in progress
            in_progress_record = ProcessingRecord(
                timestamp=candidate.timestamp,
                roll_number=candidate.roll_number,
                full_name=candidate.full_name,
                final_score=0,
                status=ProcessingStatus.IN_PROGRESS,
                processed_at=datetime.now()
            )
            self.data_processor.save_processing_record(in_progress_record)
            
            try:
                # Step 1: Process resume
                resume_text, resume_path = await self.resume_processor.process_resume(candidate)
                
                # Step 2: Run AI analyses
                analysis_tasks = []
                
                # Resume analysis
                if resume_text:
                    analysis_tasks.append(
                        self.resume_analyzer.analyze_resume(resume_text, candidate.role)
                    )
                
                # GitHub analysis (for developers)
                if candidate.role == Role.DEVELOPER and candidate.github_url:
                    analysis_tasks.append(
                        self.github_analyzer.analyze_github_profile(candidate.github_url, candidate.role)
                    )
                
                # Project analysis
                project_description = (
                    candidate.complex_project_description 
                    if candidate.role == Role.DEVELOPER 
                    else candidate.best_project_description
                )
                if project_description:
                    analysis_tasks.append(
                        self.project_analyzer.analyze_project(project_description, candidate.role)
                    )
                
                # Collaboration analysis
                analysis_tasks.append(
                    self.collaboration_analyzer.analyze_collaboration(candidate)
                )
                
                # Execute all analyses
                analysis_results = await asyncio.gather(*analysis_tasks, return_exceptions=True)
                
                # Filter successful results
                valid_results = [
                    result for result in analysis_results 
                    if not isinstance(result, Exception)
                ]
                
                # Step 3: Generate final report
                report = await self.report_manager.generate_and_save_report(
                    candidate, valid_results, rubric, resume_text
                )
                
                # Step 4: Save successful record
                success_record = self.report_manager.create_processing_record(candidate, report)
                self.data_processor.save_processing_record(success_record)
                
                self.logger.info(f"Completed processing {candidate.roll_number} - Score: {report.final_score}/100")
                
            except Exception as e:
                self.logger.error(f"Error processing {candidate.roll_number}: {e}")
                raise
    
    async def reprocess_failed_candidates(self) -> Dict[str, Any]:
        """Reprocess candidates that previously failed."""
        
        failed_candidates = []
        for record in self.data_processor.processed_records.values():
            if record.status == ProcessingStatus.FAILED:
                failed_candidates.append(record.roll_number)
        
        if not failed_candidates:
            return {"message": "No failed candidates to reprocess", "reprocessed": 0}
        
        self.logger.info(f"Reprocessing {len(failed_candidates)} failed candidates")
        
        # Get fresh data and filter to failed candidates
        raw_df = await self.data_processor.fetch_csv_data()
        normalized_df = self.data_processor.normalize_csv_data(raw_df)
        all_candidates = self.data_processor.parse_candidates(normalized_df)
        
        candidates_to_retry = [
            c for c in all_candidates 
            if c.roll_number in failed_candidates
        ]
        
        if not candidates_to_retry:
            return {"message": "No matching candidates found for retry", "reprocessed": 0}
        
        # Process with retry logic
        results = await self.run_pipeline(max_candidates=len(candidates_to_retry))
        
        return {
            "message": f"Reprocessed {results.get('processed', 0)} candidates",
            "reprocessed": results.get("processed", 0),
            "still_failed": results.get("failed", 0)
        }
    
    def get_pipeline_status(self) -> Dict[str, Any]:
        """Get comprehensive pipeline status information."""
        
        # Processing statistics
        stats = self.data_processor.get_processing_stats()
        
        # File status
        output_files = {
            "screening_csv": config.paths.screening_csv.exists(),
            "developer_reports": len(list(config.paths.developer_reports.glob("*.txt"))),
            "designer_reports": len(list(config.paths.designer_reports.glob("*.txt"))),
            "resume_files": len(list(config.paths.resumes_dir.glob("*.*")))
        }
        
        # Rubrics status
        rubrics_generated = {
            "developer": Role.DEVELOPER in self.rubrics,
            "designer": Role.DESIGNER in self.rubrics
        }
        
        return {
            "total_processed": stats["total"],
            "completed": stats["completed"], 
            "failed": stats["failed"],
            "pending": stats["pending"],
            "in_progress": stats["in_progress"],
            "output_files": output_files,
            "rubrics_generated": rubrics_generated
        }
