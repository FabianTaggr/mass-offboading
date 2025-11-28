#!/usr/bin/env python3
"""
Equipment Offboarding CLI Tool

Resolves equipment IDs to DDTIDs and trakker IDs, then executes offboarding calls.
"""

import click
import pandas as pd
import requests
import logging
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table
from rich.logging import RichHandler

from parsers import get_parser, list_parsers

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    handlers=[RichHandler(rich_tracebacks=True)]
)
logger = logging.getLogger(__name__)
console = Console()

# API Configuration
# TODO: Update these URLs with your actual API base URLs
API_RESOLVE_BASE_URL = "https://api.trakk.se"  # Base URL for resolution API
API_RESOLVE_PATH = "/api/v1/trakkers/equipment"

API_OFFBOARD_BASE_URL = "https://mobile.api.prod.taggr.se"  # Base URL for offboarding API
API_OFFBOARD_PATH = "/decommission"


@click.group()
def cli():
    """Equipment Offboarding Tool

    Two-stage process:
    1. Resolve equipment IDs to DDTIDs and trakker IDs
    2. Execute offboarding calls
    """
    pass


@cli.command()
def list_parsers_cmd():
    """List available Excel parsers."""
    parsers = list_parsers()
    console.print("[bold cyan]Available parsers:[/bold cyan]")
    for parser_name in parsers:
        parser_instance = get_parser(parser_name)
        console.print(f"  - {parser_name}")
    console.print(f"\nUse with: [cyan]--parser {parsers[0]}[/cyan]")


@cli.command()
@click.argument('input_file', type=click.Path(exists=True, path_type=Path))
@click.option('--output', '-o', type=click.Path(path_type=Path), required=True,
              help='Output CSV file with resolved IDs')
@click.option('--token', '-t', required=True, help='Bearer token for API authentication')
@click.option('--parser', default='ramirent', help=f'Parser to use ({", ".join(list_parsers())})')
@click.option('--column', default='Object', help='Column name containing equipment IDs (default: Object)')
def resolve(input_file: Path, output: Path, token: str, parser: str, column: str):
    """Resolve equipment IDs to DDTIDs and trakker IDs.

    Reads an Excel file, extracts equipment IDs, and resolves them via API.
    Results are exported to a CSV file for review.
    """
    console.print(f"[bold blue]Reading Excel file:[/bold blue] {input_file}")
    console.print(f"[bold blue]Using parser:[/bold blue] {parser}")
    console.print(f"[bold blue]API endpoint:[/bold blue] {API_RESOLVE_BASE_URL}{API_RESOLVE_PATH}")

    try:
        # Parse Excel file using selected parser
        equipment_parser = get_parser(parser, column_name=column)
        equipment_ids = equipment_parser.parse(input_file)
        console.print(f"[green]Found {len(equipment_ids)} unique equipment IDs[/green]")

        # Resolve IDs
        results = []

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console
        ) as progress:
            task = progress.add_task(f"[cyan]Resolving equipment IDs...", total=len(equipment_ids))

            for equipment_id in equipment_ids:
                try:
                    # Call API to resolve
                    response = resolve_equipment_id(equipment_id, token)
                    results.append({
                        'equipment_id': equipment_id,
                        'ddtid': response.get('ddtid'),
                        'trakker_id': response.get('trakker_id'),
                        'status': 'success',
                        'error': ''
                    })
                except Exception as e:
                    logger.error(f"Failed to resolve {equipment_id}: {str(e)}")
                    results.append({
                        'equipment_id': equipment_id,
                        'ddtid': None,
                        'trakker_id': None,
                        'status': 'failed',
                        'error': str(e)
                    })

                progress.update(task, advance=1)

        # Save results
        results_df = pd.DataFrame(results)
        results_df.to_csv(output, index=False)

        # Print summary
        print_summary(results_df)
        console.print(f"\n[bold green]Results saved to:[/bold green] {output}")
        console.print("\n[yellow]Next steps:[/yellow]")
        console.print("1. Review the output file")
        console.print("2. Remove any rows you don't want to offboard")
        console.print(f"3. Run: [cyan]python offboard.py execute {output}[/cyan]")

    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")
        raise click.Abort()


@cli.command()
@click.argument('input_file', type=click.Path(exists=True, path_type=Path))
@click.option('--token', '-t', required=True, help='Bearer token for API authentication')
@click.option('--dry-run', is_flag=True, help='Simulate offboarding without making actual calls')
@click.option('--reason', required=True, help='Offboarding reason (e.g., damaged, lost, stolen)')
@click.option('--latitude', default=None, type=float, help='Location latitude')
@click.option('--longitude', default=None, type=float, help='Location longitude')
@click.option('--update-position', is_flag=True, default=False, help='Update initial position')
@click.option('--log-file', type=click.Path(path_type=Path), help='Log file for results')
def execute(input_file: Path, token: str, dry_run: bool, reason: str, latitude: Optional[float],
            longitude: Optional[float], update_position: bool, log_file: Optional[Path]):
    """Execute offboarding calls for resolved equipment.

    Reads the resolved CSV file and executes offboarding calls.
    Use --dry-run to test without making actual API calls.
    """
    # Handle location defaults and update_position logic
    lat_provided = latitude is not None
    long_provided = longitude is not None

    # Set defaults for latitude/longitude if not provided
    if latitude is None:
        latitude = 0.0
    if longitude is None:
        longitude = 0.0

    # Auto-enable update_position if both lat and long were explicitly provided
    if lat_provided and long_provided and not update_position:
        update_position = True
        console.print("[cyan]Info: Auto-enabling position update since coordinates were provided[/cyan]")

    if dry_run:
        console.print("[bold yellow]DRY RUN MODE - No actual API calls will be made[/bold yellow]\n")

    console.print(f"[bold blue]Reading resolved data:[/bold blue] {input_file}")
    console.print(f"[bold blue]API endpoint:[/bold blue] {API_OFFBOARD_BASE_URL}{API_OFFBOARD_PATH}")
    console.print(f"[bold blue]Reason:[/bold blue] {reason}")
    console.print(f"[bold blue]Location:[/bold blue] ({latitude}, {longitude})")
    console.print(f"[bold blue]Update position:[/bold blue] {update_position}")

    try:
        # Read CSV file
        df = pd.read_csv(input_file)

        # Filter to only successful resolutions
        valid_df = df[df['status'] == 'success'].copy()
        console.print(f"[green]Found {len(valid_df)} equipment items to offboard[/green]")

        if len(valid_df) == 0:
            console.print("[yellow]No valid equipment to offboard[/yellow]")
            return

        # Execute offboarding
        results = []

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console
        ) as progress:
            task = progress.add_task(
                f"[cyan]{'[DRY RUN] ' if dry_run else ''}Offboarding equipment...",
                total=len(valid_df)
            )

            for _, row in valid_df.iterrows():
                try:
                    if not dry_run:
                        offboard_response = execute_offboarding(
                            device_id=row['ddtid'],
                            trakker_id=str(row['trakker_id']),
                            token=token,
                            reason=reason,
                            latitude=latitude,
                            longitude=longitude,
                            update_position=update_position
                        )
                        results.append({
                            **row.to_dict(),
                            'offboard_status': 'success',
                            'offboard_error': ''
                        })
                    else:
                        results.append({
                            **row.to_dict(),
                            'offboard_status': 'dry_run',
                            'offboard_error': ''
                        })
                except Exception as e:
                    logger.error(f"Failed to offboard {row['equipment_id']}: {str(e)}")
                    results.append({
                        **row.to_dict(),
                        'offboard_status': 'failed',
                        'offboard_error': str(e)
                    })

                progress.update(task, advance=1)

        # Print summary
        results_df = pd.DataFrame(results)
        print_offboard_summary(results_df, dry_run)

        # Save log if requested
        if log_file:
            results_df.to_csv(log_file, index=False)
            console.print(f"\n[bold green]Log saved to:[/bold green] {log_file}")

    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {str(e)}")
        raise click.Abort()


def resolve_equipment_id(equipment_id: str, token: str) -> dict:
    """Resolve equipment ID to DDTID and trakker ID via API.

    Args:
        equipment_id: Equipment ID to resolve
        token: Bearer token for authentication

    Returns:
        Dictionary with ddtid (GlobalDeviceId) and trakker_id (TrakkerId)

    Raises:
        requests.RequestException: If API call fails
    """
    headers = {
        'Authorization': f'Bearer {token}',
        'accept': '*/*'
    }

    url = f"{API_RESOLVE_BASE_URL}{API_RESOLVE_PATH}/{equipment_id}"
    response = requests.get(url, headers=headers, timeout=10)
    response.raise_for_status()

    data = response.json()

    # Map API response fields to our expected format
    return {
        'ddtid': data.get('GlobalDeviceId'),
        'trakker_id': data.get('TrakkerId')
    }


def execute_offboarding(device_id: str, trakker_id: str, token: str,
                        reason: str, latitude: float = 0.0,
                        longitude: float = 0.0, update_position: bool = False) -> dict:
    """Execute offboarding call for equipment.

    Args:
        device_id: Device ID (DDTID/GlobalDeviceId)
        trakker_id: trakker ID
        token: Bearer token for authentication
        reason: Offboarding reason (required, e.g., damaged, lost, stolen)
        latitude: Location latitude (default: 0.0)
        longitude: Location longitude (default: 0.0)
        update_position: Update initial position (default: False)

    Returns:
        API response

    Raises:
        requests.RequestException: If API call fails
    """
    headers = {
        'Authorization': f'Bearer {token}',
        'accept': '*/*',
        'Accept-Language': 'jp,en,en'
    }

    # Prepare multipart/form-data
    form_data = {
        'DeviceId': (None, device_id),
        'TrakkerId': (None, trakker_id),
        'Reason': (None, reason),
        'Location.Latitude': (None, str(latitude)),
        'Location.Longitude': (None, str(longitude)),
        'Location.UpdateInitialPosition': (None, str(update_position).lower()),
        'Photo': (None, '')  # Empty photo
    }

    url = f"{API_OFFBOARD_BASE_URL}{API_OFFBOARD_PATH}"
    response = requests.post(
        url,
        files=form_data,
        headers=headers,
        timeout=10
    )
    response.raise_for_status()

    # Try to parse JSON response, return empty dict if not JSON
    try:
        return response.json()
    except ValueError:
        return {'status': 'success', 'response_text': response.text}


def print_summary(df: pd.DataFrame):
    """Print summary statistics for resolution results."""
    table = Table(title="Resolution Summary")
    table.add_column("Status", style="cyan")
    table.add_column("Count", style="magenta", justify="right")

    success_count = len(df[df['status'] == 'success'])
    failed_count = len(df[df['status'] == 'failed'])

    table.add_row("Success", str(success_count))
    table.add_row("Failed", str(failed_count))
    table.add_row("Total", str(len(df)))

    console.print(table)

    if failed_count > 0:
        console.print(f"\n[yellow]Warning: {failed_count} equipment IDs failed to resolve[/yellow]")


def print_offboard_summary(df: pd.DataFrame, dry_run: bool):
    """Print summary statistics for offboarding results."""
    table = Table(title="Offboarding Summary" + (" (DRY RUN)" if dry_run else ""))
    table.add_column("Status", style="cyan")
    table.add_column("Count", style="magenta", justify="right")

    if dry_run:
        table.add_row("Would offboard", str(len(df)))
    else:
        success_count = len(df[df['offboard_status'] == 'success'])
        failed_count = len(df[df['offboard_status'] == 'failed'])

        table.add_row("Success", str(success_count))
        table.add_row("Failed", str(failed_count))
        table.add_row("Total", str(len(df)))

    console.print(table)

    if not dry_run and len(df[df['offboard_status'] == 'failed']) > 0:
        failed_count = len(df[df['offboard_status'] == 'failed'])
        console.print(f"\n[yellow]Warning: {failed_count} equipment items failed to offboard[/yellow]")


if __name__ == '__main__':
    cli()
