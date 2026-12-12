# -*- coding: utf-8 -*-
"""Calibration of the K+S model: writes scenarios/scenarios.json

Parameters: Table 1 of Dosi, Fagiolo and Roventini (2010) ("benchmark
parameters"), plus the parameters the paper does not report (marked
"implementation" below and in README.md).

Initial values: all firms start equal (A = B = 1, w = 1) in the stationary
state of the model without technical change, where demand equals output:

    labor per unit of consumption good  lambda = 1/A + (1 + nu (1 + mu_1)) / (u_d eta B)
        (CG workers, KG workers producing the replacement machines K/eta,
         and researchers nu S_i / w)
    goods market   (1 + mu) Q w / A = w L + phi w (L^S - L) + g_gov w L^S,   L = lambda Q
    =>             Q = (phi + g_gov) L^S / ((1 + mu) / A - (1 - phi) lambda)

Each CG firm starts with D0 = Q / F2, capital K0 = D0 / u_d (machines of
ages 1 ... eta), inventories iota D0 and liquid assets equal to nw_periods
periods of production costs; each KG firm with sales S0 = p_k (K / eta) / F1.
The government account starts at minus the initial deposits (the initial
liquid assets are the counterpart of public debt).

Two scenario files (regimes):
    scenarios/scenarios.json                normal: Benchmark (Table 1)
    scenarios/scenarios_schumpeterian.json  pure Schumpeterian regime (tr = phi = 0)
                                            with autonomous public spending g_gov

Usage:
    python calibration/calibration.py                       # both files
    python calibration/calibration.py --regime normal --steps 400 --runs 8
    python calibration/calibration.py --regime schumpeterian --set g_gov=0.15
    python calibration/calibration.py --set tr=0.2 phi=0.6  # changes every scenario
"""

import argparse
import json
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]
MODEL_FILE = APP_DIR / "models" / "model.json"
SCENARIOS_DIR = APP_DIR / "scenarios"
SCENARIOS_FILE = SCENARIOS_DIR / "scenarios.json"

# Table 1 (benchmark parameters)
TABLE_1 = {
    "nu": (0.04, "R&D investment propensity"),
    "xi": (0.50, "R&D allocation to innovative search"),
    "zeta1": (0.30, "firm search capabilities (innovation)"),
    "zeta2": (0.30, "firm search capabilities (imitation)"),
    "alpha1": (3.0, "Beta distribution parameter (innovation)"),
    "beta1": (3.0, "Beta distribution parameter (innovation)"),
    "x_low": (-0.15, "Beta distribution support (innovation), lower"),
    "x_high": (0.15, "Beta distribution support (innovation), upper"),
    "gamma": (0.50, "new-customer sample parameter"),
    "m1": (0.04, "capital-good firm mark-up (mu_1)"),
    "iota": (0.10, "desired inventories"),
    "b": (3.0, "payback period"),
    "eta": (20, "physical scrapping age"),
    "upsilon": (0.04, "mark-up coefficient"),
    "omega1": (1.0, "competitiveness weight (price)"),
    "omega2": (1.0, "competitiveness weight (unfilled demand)"),
    "chi": (1.0, "replicator dynamics coefficient"),
    "Lambda": (2.0, "maximum debt/sales ratio"),
    "r": (0.01, "interest rate"),
    "phi1": (0.10, "uniform support, consumption-good entrant capital, lower"),
    "phi2": (0.90, "uniform support, consumption-good entrant capital, upper"),
    "phi3": (0.10, "uniform support, entrant stock of liquid assets, lower"),
    "phi4": (0.90, "uniform support, entrant stock of liquid assets, upper"),
    "alpha2": (2.0, "Beta distribution parameter (capital-good entrants technology)"),
    "beta2": (4.0, "Beta distribution parameter (capital-good entrants technology)"),
    "psi1": (1.0, "wage setting dAB weight"),
    "psi2": (0.0, "wage setting dcpi weight"),
    "psi3": (0.0, "wage setting dU weight"),
    "tr": (0.10, "tax rate"),
    "phi": (0.40, "unemployment subsidy rate"),
}

# parameters not reported in Table 1 (implementation choices, see README)
IMPLEMENTATION = {
    "LS": (250000.0, "labor supply L^S (workers)"),
    "w0": (1.0, "initial wage"),
    "A0": (1.0, "initial machine productivity A"),
    "B0": (1.0, "initial productivity of the KG firms B"),
    "mu0": (0.20, "initial mark-up of the CG firms"),
    "u_desired": (1.0, "desired capacity utilization (K^d = Q^d / u_d)"),
    "growth_cap": (0.25, "maximum growth rate of the capital stock (footnote 12)"),
    "f_min": (1e-4, "market share below which a CG firm exits"),
    "f_min_kg": (1e-4, "market share below which a KG firm exits"),
    "entry_grace": (4, "periods before a CG entrant may exit for lack of market share"),
    "kg_exit_periods": (20, "periods with near zero market share before a KG firm exits"),
    "nw_periods": (1.0, "initial liquid assets, in periods of production costs"),
    "cash_buffer": (1.0, "liquid assets kept before repaying debt, in periods of wage bill"),
    "c_wealth": (0.0, "share of the involuntary savings spent per period (0: eq. 15)"),
    "g_gov": (0.0, "autonomous public spending G = g_gov w L^S (0: as in the paper)"),
}

# policy experiments (section 4 of the paper)
# regimes: scenario file and its scenarios {name: (parameter changes, description)}
# (other experiments: python calibration/calibration.py --set name=value)
REGIMES = {
    "normal": ("scenarios.json", {
        "Benchmark": ({}, "benchmark parameters (Table 1)"),
    }),
    "schumpeterian": ("scenarios_schumpeterian.json", {
        "Schumpeterian": ({"tr": 0.0, "phi": 0.0, "g_gov": 0.10},
                          "zero tax, zero subsidy, autonomous public spending "
                          "G = 0.1 w L^S"),
    }),
}


def deterministic(value, description=None, observed=False):
    var = {"var_type": "deterministic", "var_value": value}
    if observed is not None:
        var["observed"] = observed
    if description:
        var["description"] = description
    return var


def model_sizes():
    """F1, F2 and number of households from models/model.json"""
    with open(MODEL_FILE) as file:
        model = json.load(file)
    sizes = {spec["agent_type"]: int(spec["no_of_agents"]) for spec in model["agents"].values()}
    return sizes["KGFirm"], sizes["CGFirm"], sizes["Household"]


def stationary_state(p, F1, F2):
    """Initial values (see the module docstring)"""
    w, A, B = p["w0"], p["A0"], p["B0"]
    u_d, eta = p["u_desired"], p["eta"]
    lam = 1.0 / A + (1.0 + p["nu"] * (1.0 + p["m1"])) / (u_d * eta * B)
    Q = ((p["phi"] + p["g_gov"]) * p["LS"]
         / ((1.0 + p["mu0"]) / A - (1.0 - p["phi"]) * lam))
    L = lam * Q
    if L > p["LS"] or Q <= 0:
        # without unemployment benefits and public spending there is no
        # stationary state with unemployment: start at 90% employment
        Q = 0.9 * p["LS"] / lam
        L = lam * Q
    D0 = Q / F2
    K0 = D0 / u_d
    machine_price = (1.0 + p["m1"]) * w / B
    machines = F2 * K0 / eta
    S0 = machine_price * machines / F1
    kg_wage_bill = (machines / F1) * w / B + p["nu"] * S0
    return {
        "Q": Q, "L": L, "U": 1.0 - L / p["LS"],
        "D0": D0, "K0": K0, "machine_price0": machine_price,
        "NW0_cg": p["nw_periods"] * w / A * D0,
        "S0": S0, "NW0_kg": p["nw_periods"] * kg_wage_bill,
    }


def observed(names, description=""):
    return {name: deterministic(0.0, description, observed=True) for name in names}


def agents_init(p, init, n_households, F2):
    kg = {
        "A0": deterministic(p["A0"], "initial machine productivity"),
        "B0": deterministic(p["B0"], "initial productivity of production"),
        "NW0": deterministic(init["NW0_kg"], "initial liquid assets"),
        "S0": deterministic(init["S0"], "initial (last period) sales"),
    }
    kg.update(observed(["A", "B", "p", "c", "S", "Q", "orders", "RD", "innovated",
                        "imitated", "market_share", "NW", "Deb", "profits", "taxes",
                        "labor", "n_clients", "age", "generation", "exiting"]))
    cg = {
        "K0": deterministic(init["K0"], "initial capital (machines)"),
        "A0": deterministic(p["A0"], "initial machine productivity"),
        "machine_price0": deterministic(init["machine_price0"], "price of the initial machines"),
        "D0": deterministic(init["D0"], "initial (last period) demand"),
        "NW0": deterministic(init["NW0_cg"], "initial liquid assets"),
        "mu0": deterministic(p["mu0"], "initial mark-up"),
        "f0": deterministic(1.0 / F2, "initial market share"),
    }
    cg.update(observed(["K", "pi", "c", "mu", "p", "f", "De", "Qd", "Q", "D", "sales",
                        "l", "inventories", "EI", "RI", "I_delivered", "I_value",
                        "NW", "Deb", "profits", "taxes", "labor", "age", "generation",
                        "exiting", "production_rationed", "capital_value"]))
    hh = {
        "labor_capacity": deterministic(p["LS"] / n_households, "workers in the group",
                                        observed=True),
        "deposits0": deterministic(0.0, "initial deposits"),
    }
    hh.update(observed(["deposits", "employed", "wage_income", "dole_income", "budget",
                        "consumption"]))
    gov = observed(["deposits", "taxes", "dole", "gov_spending", "entry_transfers",
                    "liquidations", "fin_profits", "deficit", "debt"])
    return {"KGFirm": kg, "CGFirm": cg, "Household": hh, "Government": gov}


def accounting_variables():
    """Observed variables of National_Accounts (spaces/accounting_scheme.py,
    loaded without importing the spaces package and EcoSimpy)"""
    import importlib.util
    path = APP_DIR / "spaces" / "accounting_scheme.py"
    spec = importlib.util.spec_from_file_location("accounting_scheme", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.observed_variables()


def spaces_init():
    return {
        "Labor_Market": observed(["w", "w_u", "LD", "LD_cg", "LD_kg", "L", "U", "rationing",
                                  "wage_bill", "dole_bill", "AB"]),
        "Capital_Market": observed(["orders_units", "delivered_units", "investment_value",
                                    "avg_price", "A_max", "B_max", "A_avg", "B_avg", "hhi",
                                    "innovators", "imitators", "rd_total", "n_exits"]),
        "Consumption_Market": observed(["C_budget", "C_value", "C_real", "G_value", "G_real",
                                        "sales_value", "sales_real", "D_total",
                                        "unfilled_demand", "cpi", "inflation", "avg_markup",
                                        "hhi", "n_exits", "E_avg"]),
        "Credit_Market": observed(["total_loans", "total_deposits", "gov_account",
                                   "fin_net_worth", "new_loans", "repayments", "interest",
                                   "writeoffs"]),
        "National_Accounts": observed(accounting_variables()),
        "Macro": observed(["Y_real", "Q_cg", "Q_kg", "C_real", "G_real", "I_real", "dN",
                           "identity_gap", "C", "G", "G_gdp", "I", "dN_value", "GDP", "K", "inventories", "g_Y", "g_C",
                           "g_I", "w", "L", "LD", "U", "AB", "cpi", "inflation", "markup",
                           "real_wage", "wage_share", "A_max", "B_max", "A_avg", "loans",
                           "cg_liquid_assets", "kg_liquid_assets", "profits_cg",
                           "profits_kg", "gov_deficit", "gov_debt", "deficit_gdp",
                           "debt_gdp", "exits_cg", "exits_kg", "hhi_cg", "hhi_kg"]),
    }


def scenario(params, steps, runs, n_households, F1, F2):
    init = stationary_state(params, F1, F2)
    variables = {name: deterministic(value, TABLE_1.get(name, IMPLEMENTATION.get(name, ("", "")))[1],
                                     observed=None)
                 for name, value in params.items()}
    variables["F1"] = deterministic(F1, "number of capital-good firms", observed=None)
    variables["F2"] = deterministic(F2, "number of consumption-good firms", observed=None)
    return {
        "scenario_type": "Scenario",
        "scenario_parameters": {
            "no_of_runs": runs,
            "reset_each_run": True,
            "reset_spaces_each_run": True,
            "step_unit": "step",
            "step_interval": 1,
            "no_of_steps": steps,
        },
        "scenario_variables": {"Scenario": variables},
        "spaces_init": spaces_init(),
        "agents_init": agents_init(params, init, n_households, F2),
    }, init


def calibrate(steps=600, runs=4, regime="both", changes=None, write=True):
    """Builds the scenarios of a regime ("normal", "schumpeterian" or
    "both") with the parameters of Table 1 and IMPLEMENTATION changed by
    changes ({name: value}, applied to every scenario after the changes of
    the regime); writes the scenario files if write. Returns {scenario:
    initial stationary state}"""
    F1, F2, n_households = model_sizes()
    base = {name: value for name, (value, _) in {**TABLE_1, **IMPLEMENTATION}.items()}
    overrides = {}
    for name, value in (changes or {}).items():
        if name not in base:
            raise ValueError(f"unknown parameter {name}")
        overrides[name] = int(float(value)) if isinstance(base[name], int) else float(value)
    regimes = list(REGIMES) if regime == "both" else [regime]
    states = {}
    for name_of_regime in regimes:
        if name_of_regime not in REGIMES:
            raise ValueError(f"unknown regime {name_of_regime}")
        file_name, definitions = REGIMES[name_of_regime]
        scenarios = {}
        for name, (scenario_changes, description) in definitions.items():
            params = {**base, **scenario_changes, **overrides}
            if overrides:
                description += ", changed: " + ", ".join(
                    f"{name} = {value}" for name, value in overrides.items())
            scenarios[name], states[name] = scenario(params, steps, runs, n_households, F1, F2)
            init = states[name]
            print(f"{name} ({description}): Q0 = {init['Q']:.1f}, L0 = {init['L']:.1f}, "
                  f"U0 = {init['U']:.3f}, K0/firm = {init['K0']:.2f}")
        if write:
            SCENARIOS_DIR.mkdir(exist_ok=True)
            with open(SCENARIOS_DIR / file_name, "w") as file:
                json.dump({"scenarios": scenarios}, file, indent=2)
            print(f"Written {SCENARIOS_DIR / file_name}")
    return states


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--steps", type=int, default=600, help="periods of each run")
    parser.add_argument("--runs", type=int, default=4, help="Monte Carlo runs")
    parser.add_argument("--regime", default="both", choices=[*REGIMES, "both"],
                        help="scenario file(s) to write")
    parser.add_argument("--set", nargs="*", default=[], metavar="NAME=VALUE",
                        help="change parameters of every scenario, e.g. --set tr=0.2 phi=0.6")
    args = parser.parse_args()
    changes = dict(item.split("=", 1) for item in args.set)
    try:
        calibrate(args.steps, args.runs, args.regime, changes)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
