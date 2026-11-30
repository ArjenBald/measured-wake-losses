"""Build the hourly panel and check the metered data against the independent Dryad copy.

    python scripts/06_build_panel.py               -> <data_dir>/interim/panel_hourly.parquet
                                                      results/data_dryad_check.csv
    python scripts/06_build_panel.py --skip-dryad
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wakeloss import panel, validation  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-dryad", action="store_true")
    a = ap.parse_args()
    panel.build()
    if not a.skip_dryad:
        print(validation.dryad_check().to_string(index=False))


if __name__ == "__main__":
    main()
