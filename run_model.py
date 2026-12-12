# -*- coding: utf-8 -*-
"""Runs the K+S model (Dosi, Fagiolo and Roventini, 2010) with EcoSimpy

    python run_model.py                      # both regimes, scenario files as they are
    python run_model.py --regime normal      # scenarios/scenarios.json only
    python run_model.py --regime schumpeterian   # scenarios/scenarios_schumpeterian.json
    python run_model.py --calibrate          # rewrites the scenario files first
    python run_model.py --calibrate --steps 300 --runs 8
    python run_model.py --calibrate --regime schumpeterian --set g_gov=0.15
    python run_model.py --parallel 1         # runs in this process
    python run_model.py --no-plots

Regimes (one scenario file each):
    normal         scenarios/scenarios.json                Benchmark (Table 1)
    schumpeterian  scenarios/scenarios_schumpeterian.json  tr = phi = 0 with
                                                           autonomous public spending

Steps:
    1. config.json gets the paths of this folder (EcoSimpy needs absolute
       paths);
    2. (--calibrate) calibration/calibration.py writes the scenario files;
    3. the simulation of each regime runs; the observers write runs/*.parquet;
    4. the means by scenario, run and period are saved in results/<regime>/*.csv;
    5. stock-flow consistency checks, the statistics of Table 2/3 of the
       paper (growth rates, volatilities and correlations of the band-pass
       filtered series), the balance sheet and the transaction flow matrix
       are printed; the macro series are plotted in results/*.png.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
CONFIG_FILE = APP_DIR / "config.json"
REGIMES = {
    "normal": "scenarios.json",
    "schumpeterian": "scenarios_schumpeterian.json",
}


def write_config():
    """config.json with the absolute paths of this folder"""
    config = {
        "Description": "Configuration file for the K+S model (EcoSimpy)",
        "Version": "0.1.0",
        "License": "GPL-3.0",
        "paths": {
            "app": f"{APP_DIR}/",
            "runs": f"{APP_DIR}/runs/",
            "results": f"{APP_DIR}/results/",
            "models": f"{APP_DIR}/models/",
            "scenarios": f"{APP_DIR}/scenarios/",
        },
    }
    for folder in ("runs", "results"):
        (APP_DIR / folder).mkdir(exist_ok=True)
    with open(CONFIG_FILE, "w") as file:
        json.dump(config, file, indent=4)


def calibrate(steps=None, runs=None, regime="both", changes=()):
    command = [sys.executable, str(APP_DIR / "calibration" / "calibration.py"),
               "--regime", regime]
    if steps:
        command += ["--steps", str(steps)]
    if runs:
        command += ["--runs", str(runs)]
    if changes:
        command += ["--set", *changes]
    subprocess.run(command, check=True)


def run_simulation(scenarios_file="scenarios.json", parallel_runs=None, seed=None,
                   clean_run=True):
    """Executes the simulation (all scenarios and runs of scenarios_file);
    clean_run deletes the parquet files of previous runs"""
    import EcoSimpy

    simulation = EcoSimpy.Simulation(str(APP_DIR), "config.json",
                                     scenarios_file=scenarios_file,
                                     clean_run=clean_run, seed=seed)
    simulation.execute_simulation(parallel_runs=parallel_runs)
    return simulation


def run_regimes(regimes, parallel_runs=None, seed=None):
    """Runs each regime and processes its outputs into results/<regime>/;
    returns the data of all regimes together ({entity: DataFrame})"""
    from utils import ks_utils

    outputs = []
    for number, regime in enumerate(regimes):
        print(f"\n##### Regime {regime} ({REGIMES[regime]}) #####")
        simulation = run_simulation(REGIMES[regime], parallel_runs, seed,
                                    clean_run=(number == 0))
        outputs.append(ks_utils.process_outputs(APP_DIR / "runs",
                                                APP_DIR / "results" / regime,
                                                sim=simulation))
    return ks_utils.merge_outputs(outputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--regime", default="both", choices=[*REGIMES, "both"],
                        help="scenario file(s) to run")
    parser.add_argument("--calibrate", action="store_true",
                        help="rewrite the scenario files before running")
    parser.add_argument("--steps", type=int, help="periods of each run (with --calibrate)")
    parser.add_argument("--runs", type=int, help="runs of each scenario (with --calibrate)")
    parser.add_argument("--set", nargs="*", default=[], metavar="NAME=VALUE",
                        help="change parameters (with --calibrate), e.g. --set tr=0.2")
    parser.add_argument("--parallel", type=int, default=None,
                        help="processes for the runs (default: model.json)")
    parser.add_argument("--seed", type=int, default=None, help="seed (default: model.json)")
    parser.add_argument("--burn-in", type=int, default=100,
                        help="periods discarded in the statistics")
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args()

    sys.path.insert(0, str(APP_DIR))
    write_config()
    if args.calibrate:
        calibrate(args.steps, args.runs, args.regime, args.set)

    from utils import ks_utils
    ks_utils.configure_environment()
    regimes = list(REGIMES) if args.regime == "both" else [args.regime]
    data = run_regimes(regimes, args.parallel, args.seed)
    ks_utils.report(data, burn_in=args.burn_in)
    if not args.no_plots:
        ks_utils.plot_macro(data["Macro"], APP_DIR / "results", burn_in=0)


if __name__ == "__main__":
    main()
