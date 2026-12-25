"""Frozen study design shared by sampling, analysis, audit and figures."""
from pathlib import Path
import tomllib

with (Path(__file__).resolve().parents[1] / "experiment.toml").open("rb") as f:
    CONFIG = tomllib.load(f)
SUB = CONFIG["submissions"]
SEED = CONFIG["seed"]
N = CONFIG["tasks"]
if list(SUB) != ["sweagent", "openhands"] or N != 60:
    raise ValueError("The released sample and audit labels require the original paired_60 design.")
