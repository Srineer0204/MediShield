"""Paths for one ingestion run, relative to the caller's working directory."""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PipelineConfig:
    input_dir: Path
    database: Path = Path("outputs/medishield.duckdb")
