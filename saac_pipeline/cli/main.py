"""Main CLI application for SAAC pipeline."""

import asyncio
import sys
from pathlib import Path
from typing import List, Optional
import logging

import typer
from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich import print as rprint

from saac_pipeline.core.orchestrator import PipelineOrchestrator
from saac_pipeline.models import Role
from saac_pipeline.config import config
from saac_pipeline.utils import setup_logging

app = typer.Typer(
    name="saac-pipeline",
    help="AI-powered induction pipeline for SAAC candidates",
    add_completion=False
)

console = Console()


def setup_cli_logging(verbose: bool = False) -> None:
    """Setup logging for CLI."""
    level = logging.DEBUG if verbose else logging.INFO
    logger = setup_logging()
    
    # Adjust log level
    logger.setLevel(level)
    for handler in logger.handlers:
        if isinstance(handler, logging.StreamHandler):
            handler.setLevel(level)


@app.command()
def run(
    roles: Optional[List[str]] = typer.Option(
        None, 
        "--role", 
        "-r", 
        help="Filter by role: developer, designer"
    ),
    max_candidates: Optional[int] = typer.Option(
        None, 
        "--max", 
        "-m", 
        help="Maximum number of candidates to process"
    ),
    dry_run: bool = typer.Option(
        False, 
        "--dry-run", 
        help="Show what would be processed without actually processing"
    ),
    verbose: bool = typer.Option(
        False, 
        "--verbose", 
        "-v", 
        help="Enable verbose logging"
    ),
    config_file: Optional[Path] = typer.Option(
        None,
        "--config",
        "-c",
        help="Path to custom configuration file"
    )
):
    """Run the SAAC induction pipeline."""
    
    setup_cli_logging(verbose)
    
    # Parse roles
    role_filter = None
    if roles:
        role_filter = []
        for role_str in roles:
            if role_str.lower() == "developer":
                role_filter.append(Role.DEVELOPER)
            elif role_str.lower() == "designer":
                role_filter.append(Role.DESIGNER)
            else:
                console.print(f"[red]Invalid role: {role_str}. Use 'developer' or 'designer'[/red]")
                raise typer.Exit(1)
    
    # Show configuration
    console.print(Panel.fit("🚀 SAAC AI-Powered Induction Pipeline", style="bold blue"))
    
    # Validate configuration
    issues = config.validate()
    if issues:
        console.print("[red]Configuration Issues:[/red]")
        for issue in issues:
            console.print(f"  • {issue}")
        console.print("\n[yellow]Please check your .env file and ensure all required API keys are set.[/yellow]")
        raise typer.Exit(1)
    
    # Show settings
    settings_table = Table(title="Pipeline Settings", show_header=True)
    settings_table.add_column("Setting", style="cyan")
    settings_table.add_column("Value", style="green")
    
    settings_table.add_row("CSV URL", (config.settings.csv_url[:50] + "...") if config.settings.csv_url else "Not configured")
    settings_table.add_row("Max Concurrent", str(config.settings.max_concurrent_requests))
    settings_table.add_row("Log Level", config.settings.log_level)
    if role_filter:
        settings_table.add_row("Role Filter", ", ".join([r.value if hasattr(r, 'value') else str(r) for r in role_filter]))
    if max_candidates:
        settings_table.add_row("Max Candidates", str(max_candidates))
    if dry_run:
        settings_table.add_row("Mode", "DRY RUN")
    
    console.print(settings_table)
    console.print()
    
    # Run pipeline
    async def run_pipeline():
        orchestrator = PipelineOrchestrator()
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            
            task = progress.add_task("Running pipeline...", total=None)
            
            try:
                results = await orchestrator.run_pipeline(
                    roles_filter=role_filter,
                    max_candidates=max_candidates,
                    dry_run=dry_run
                )
                
                progress.update(task, description="Pipeline completed!")
                
                # Show results
                results_table = Table(title="Pipeline Results", show_header=True)
                results_table.add_column("Metric", style="cyan")
                results_table.add_column("Count", style="green")
                
                results_table.add_row("Processed", str(results.get("processed", 0)))
                results_table.add_row("Failed", str(results.get("failed", 0)))
                results_table.add_row("Skipped", str(results.get("skipped", 0)))
                
                console.print(results_table)
                
                if results.get("processed", 0) > 0:
                    console.print(f"\n[green]✅ Pipeline completed successfully![/green]")
                    console.print(f"Reports saved to: {config.paths.output_dir}")
                    console.print(f"Summary CSV: {config.paths.screening_csv}")
                
            except Exception as e:
                progress.update(task, description="Pipeline failed!")
                console.print(f"\n[red]❌ Pipeline failed: {e}[/red]")
                if verbose:
                    import traceback
                    console.print(traceback.format_exc())
                raise typer.Exit(1)
    
    # Run the async pipeline
    try:
        asyncio.run(run_pipeline())
    except KeyboardInterrupt:
        console.print("\n[yellow]Pipeline interrupted by user[/yellow]")
        raise typer.Exit(1)


@app.command()
def status():
    """Show pipeline status and statistics."""
    
    setup_cli_logging(False)
    
    orchestrator = PipelineOrchestrator()
    status_info = orchestrator.get_pipeline_status()
    
    console.print(Panel.fit("📊 Pipeline Status", style="bold blue"))
    
    # Processing statistics
    stats_table = Table(title="Processing Statistics", show_header=True)
    stats_table.add_column("Status", style="cyan")
    stats_table.add_column("Count", style="green")
    
    stats_table.add_row("Total Processed", str(status_info["total_processed"]))
    stats_table.add_row("Completed", str(status_info["completed"]))
    stats_table.add_row("Failed", str(status_info["failed"]))
    stats_table.add_row("Pending", str(status_info["pending"]))
    stats_table.add_row("In Progress", str(status_info["in_progress"]))
    
    console.print(stats_table)
    
    # Output files
    files_table = Table(title="Output Files", show_header=True)
    files_table.add_column("File Type", style="cyan")
    files_table.add_column("Status/Count", style="green")
    
    files_table.add_row("Screening CSV", "✅ Exists" if status_info["output_files"]["screening_csv"] else "❌ Missing")
    files_table.add_row("Developer Reports", str(status_info["output_files"]["developer_reports"]))
    files_table.add_row("Designer Reports", str(status_info["output_files"]["designer_reports"]))
    files_table.add_row("Resume Files", str(status_info["output_files"]["resume_files"]))
    
    console.print(files_table)
    
    # Rubrics status
    rubrics_table = Table(title="AI Rubrics", show_header=True)
    rubrics_table.add_column("Role", style="cyan")
    rubrics_table.add_column("Status", style="green")
    
    rubrics_table.add_row("Developer", "✅ Generated" if status_info["rubrics_generated"]["developer"] else "❌ Not Generated")
    rubrics_table.add_row("Designer", "✅ Generated" if status_info["rubrics_generated"]["designer"] else "❌ Not Generated")
    
    console.print(rubrics_table)


@app.command()
def validate():
    """Validate pipeline configuration."""
    
    setup_cli_logging(False)
    
    console.print(Panel.fit("🔍 Configuration Validation", style="bold blue"))
    
    validation = config.validate_configuration()
    
    if validation["valid"]:
        console.print("[green]✅ Configuration is valid![/green]")
        
        # Show current settings
        settings_table = Table(title="Current Settings", show_header=True)
        settings_table.add_column("Setting", style="cyan")
        settings_table.add_column("Value", style="green")
        
        for key, value in validation["settings"].items():
            if isinstance(value, str) and len(value) > 50:
                value = value[:47] + "..."
            settings_table.add_row(key.replace("_", " ").title(), str(value))
        
        console.print(settings_table)
    else:
        console.print("[red]❌ Configuration has issues:[/red]")
        for issue in validation["issues"]:
            console.print(f"  • {issue}")
        
        console.print(f"\n[yellow]Please check your .env file at: {config.paths.base / '.env'}[/yellow]")
        console.print("See .env.example for required environment variables.")
        
        raise typer.Exit(1)


@app.command()
def init():
    """Initialize pipeline with sample configuration."""
    
    console.print(Panel.fit("🛠️ Pipeline Initialization", style="bold blue"))
    
    env_path = config.paths.base / ".env"
    
    if env_path.exists():
        overwrite = typer.confirm(f".env file already exists at {env_path}. Overwrite?")
        if not overwrite:
            console.print("[yellow]Initialization cancelled.[/yellow]")
            raise typer.Exit(0)
    
    # Copy .env.example to .env
    env_example = config.paths.base / ".env.example"
    if env_example.exists():
        import shutil
        shutil.copy(env_example, env_path)
        console.print(f"[green]✅ Created .env file at {env_path}[/green]")
        console.print("\n[yellow]Please edit the .env file and add your API keys:[/yellow]")
        console.print("  • GEMINI_API_KEY: Get from https://makersuite.google.com/app/apikey")
        console.print("  • GOOGLE_DRIVE_API_KEY: Get from Google Cloud Console")
        console.print("  • GITHUB_TOKEN: (Optional) Get from GitHub Settings > Developer settings")
    else:
        console.print("[red]❌ .env.example not found[/red]")
        raise typer.Exit(1)
    
    # Create initial CSV screening file if it doesn't exist
    if not config.paths.screening_csv.exists():
        import pandas as pd
        
        initial_df = pd.DataFrame(columns=[
            'timestamp', 'roll_number', 'full_name', 'final_score', 
            'status', 'processed_at', 'error_message'
        ])
        initial_df.to_csv(config.paths.screening_csv, index=False)
        console.print(f"[green]✅ Created initial screening CSV at {config.paths.screening_csv}[/green]")


@app.command()
def clean():
    """Clean up pipeline outputs and temporary files."""
    
    console.print(Panel.fit("🧹 Cleanup Pipeline Files", style="bold blue"))
    
    cleanup_options = [
        ("reports", "Delete all generated reports"),
        ("resumes", "Delete downloaded resume files"),
        ("screening_csv", "Reset screening CSV (keeps structure, removes data)"),
        ("all", "Delete everything (nuclear option)")
    ]
    
    console.print("Select what to clean up:")
    for i, (option, description) in enumerate(cleanup_options, 1):
        console.print(f"  {i}. {description}")
    
    choice = typer.prompt("Enter choice (1-4)", type=int)
    
    if choice < 1 or choice > 4:
        console.print("[red]Invalid choice[/red]")
        raise typer.Exit(1)
    
    option_key = cleanup_options[choice - 1][0]
    
    confirm = typer.confirm(f"Are you sure you want to clean up {option_key}?")
    if not confirm:
        console.print("[yellow]Cleanup cancelled.[/yellow]")
        raise typer.Exit(0)
    
    try:
        if option_key in ["reports", "all"]:
            # Remove report files
            for report_file in config.paths.developer_reports.glob("*.txt"):
                report_file.unlink()
            for report_file in config.paths.designer_reports.glob("*.txt"):
                report_file.unlink()
            console.print("[green]✅ Deleted report files[/green]")
        
        if option_key in ["resumes", "all"]:
            # Remove resume files
            for resume_file in config.paths.resumes_dir.glob("*.*"):
                resume_file.unlink()
            console.print("[green]✅ Deleted resume files[/green]")
        
        if option_key in ["screening_csv", "all"]:
            # Reset screening CSV
            import pandas as pd
            initial_df = pd.DataFrame(columns=[
                'timestamp', 'roll_number', 'full_name', 'final_score', 
                'status', 'processed_at', 'error_message'
            ])
            initial_df.to_csv(config.paths.screening_csv, index=False)
            console.print("[green]✅ Reset screening CSV[/green]")
        
        console.print(f"[green]🎉 Cleanup completed for: {option_key}[/green]")
        
    except Exception as e:
        console.print(f"[red]❌ Cleanup failed: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def retry_failed():
    """Retry processing of failed candidates."""
    
    setup_cli_logging(False)
    
    console.print(Panel.fit("🔄 Retry Failed Candidates", style="bold blue"))
    
    async def retry_pipeline():
        orchestrator = PipelineOrchestrator()
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            
            task = progress.add_task("Retrying failed candidates...", total=None)
            
            try:
                results = await orchestrator.reprocess_failed_candidates()
                
                progress.update(task, description="Retry completed!")
                
                console.print(f"[green]✅ Retry completed: {results}[/green]")
                
            except Exception as e:
                progress.update(task, description="Retry failed!")
                console.print(f"[red]❌ Retry failed: {e}[/red]")
                raise typer.Exit(1)
    
    try:
        asyncio.run(retry_pipeline())
    except KeyboardInterrupt:
        console.print("\n[yellow]Retry interrupted by user[/yellow]")
        raise typer.Exit(1)


def main():
    """Main entry point."""
    try:
        app()
    except Exception as e:
        console.print(f"[red]Fatal error: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    main()
