"""Run Risk Parity on a configured monthly dataset."""

from __future__ import annotations

import argparse

def main() -> None:
    parser = argparse.ArgumentParser(description="Run monthly Risk Parity walk-forward research.")
    parser.add_argument("--dataset", required=True, help="Configured dataset key, e.g. A or B.")
    args = parser.parse_args()
    from models.run_research import run_research

    output_dir = run_research(args.dataset, model_selection="risk_parity")
    print(f"Risk Parity outputs saved to: {output_dir}")


if __name__ == "__main__":
    main()
