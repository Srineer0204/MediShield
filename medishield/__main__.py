"""Command-line entry point for MediShield."""

import argparse
import sys
from pathlib import Path
from time import perf_counter

from .config import PipelineConfig
from .ingestion import IngestionError, ingest


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage and normalize clinical CSV files.")
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--database", type=Path)
    parser.add_argument("--shift-dates", action="store_true",
                        help="Shift patient timelines into a new snapshot (outputs/shifted.duckdb).")
    parser.add_argument("--init-key", action="store_true",
                        help="Provision a local secret for a new database on first run.")
    args = parser.parse_args()
    default = Path("outputs/shifted.duckdb") if args.shift_dates else PipelineConfig.database
    started = perf_counter()
    try:
        ingest(
            PipelineConfig(args.input_dir, args.database or default), protect_clinical=True,
            initialize_key=args.init_key, shift_dates=args.shift_dates,
        )
    except IngestionError as error:
        print(f"Ingestion failed. {error}", file=sys.stderr)
        return 1
    print(f"Pipeline complete in {perf_counter() - started:.3f} seconds.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
