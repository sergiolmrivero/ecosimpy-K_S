# -*- coding: utf-8 -*-
"""Outputs of the K+S model: processing, validation statistics, accounting
tables and plots.

    process_outputs(runs_dir, results_dir, sim)   parquet -> DataFrames/CSV
    validation_table(macro)                       statistics of Tables 2-3
    sfc_report(accounts, macro)                   stock-flow consistency
    balance_sheet_table / transaction_flow_table  accounting matrices
    plot_macro(macro, results_dir)                macro series
"""

import importlib.util
import math
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

APP_DIR = Path(__file__).resolve().parents[1]

KEYS = ["scenario", "run", "step"]
META_COLS = {"simulation", "observer", "scenario", "run", "step", "time", "sim_time",
             "agent_name", "agent_role", "space_name"}
AGENT_TYPES = ["KGFirm", "CGFirm", "Household", "Government"]
SPACE_NAMES = ["Macro", "Labor_Market", "Capital_Market", "Consumption_Market",
               "Credit_Market", "National_Accounts"]

# values of the paper (Dosi, Fagiolo and Roventini, 2010, Tables 2-3)
PAPER = {
    "growth_Y": 0.0254, "growth_C": 0.0252, "growth_I": 0.0275,
    "sd_Y": 0.0809, "rel_sd_C": 0.8389, "rel_sd_I": 5.7880,
    "corr_L": 0.6692, "corr_U": -0.6607, "corr_AB": 0.7672, "corr_cpi": -0.1645,
    "corr_inflation": 0.4021, "corr_markup": -0.2040,
}


def _accounting_scheme():
    path = APP_DIR / "spaces" / "accounting_scheme.py"
    spec = importlib.util.spec_from_file_location("accounting_scheme", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def configure_environment():
    pd.options.mode.chained_assignment = None
    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 30)


#################################
### Reading the outputs
#################################

def observer_files(runs_dir, entity, sim=None, kind="agent"):
    """Parquet files of the observer of an agent type or of a space (those of
    the executed Simulation sim, or the most recent one in runs_dir)"""
    if sim is not None and getattr(sim, "observers", None):
        files = [Path(obs.filename) for obs in sim.observers.values()
                 if obs.entity_kind == kind and obs.observable_entity == entity
                 and Path(obs.filename).exists()]
        if files:
            return files
    files = sorted(Path(runs_dir).glob(f"*_{entity}_obs*.parquet"),
                   key=lambda file: file.stat().st_mtime)
    return files[-1:]


def load_observer(runs_dir, entity, sim=None, kind="agent"):
    files = observer_files(runs_dir, entity, sim, kind)
    if not files:
        return pd.DataFrame()
    return pd.concat([pd.read_parquet(file) for file in files], ignore_index=True)


def variables(data):
    return [column for column in data.columns if column not in META_COLS]


def agent_means(data):
    """Means across agents by scenario, run and period"""
    if data.empty:
        return data
    columns = variables(data)
    numeric = data[KEYS + columns].copy()
    for column in columns:
        numeric[column] = pd.to_numeric(numeric[column], errors="coerce")
    return numeric.groupby(KEYS, as_index=False).mean()


def process_outputs(runs_dir, results_dir, sim=None):
    """Reads the parquet files; saves the space series and the means of the
    agents by scenario, run and period in results_dir. Returns a dict
    {entity: DataFrame}"""
    results_dir = Path(results_dir)
    results_dir.mkdir(exist_ok=True)
    data = {}
    for space in SPACE_NAMES:
        frame = load_observer(runs_dir, space, sim, kind="space")
        if frame.empty:
            continue
        frame = frame[KEYS + variables(frame)].sort_values(KEYS).reset_index(drop=True)
        frame.to_csv(results_dir / f"{space.lower()}.csv", index=False)
        data[space] = frame
    for agent_type in AGENT_TYPES:
        frame = load_observer(runs_dir, agent_type, sim, kind="agent")
        if frame.empty:
            continue
        means = agent_means(frame)
        means.to_csv(results_dir / f"{agent_type.lower()}_means.csv", index=False)
        data[agent_type] = means
        data[agent_type + "_micro"] = frame
    print(f"Results saved in {results_dir}")
    return data


def merge_outputs(outputs):
    """Joins the outputs of several simulations (e.g. one per regime)"""
    data = {}
    for entity in dict.fromkeys(key for output in outputs for key in output):
        frames = [output[entity] for output in outputs if entity in output]
        data[entity] = pd.concat(frames, ignore_index=True)
    return data


#################################
### Validation statistics (paper, Tables 2-3)
#################################

def bk_filter(series, low=6, high=32, K=12):
    """Baxter-King band-pass filter (6, 32, 12), as in the paper ("Bpf");
    returns the filtered series (K observations lost at each end)"""
    x = np.asarray(series, dtype=float)
    a, b = 2 * np.pi / high, 2 * np.pi / low
    weights = np.empty(2 * K + 1)
    weights[K] = (b - a) / np.pi
    for k in range(1, K + 1):
        weights[K + k] = weights[K - k] = (np.sin(b * k) - np.sin(a * k)) / (np.pi * k)
    weights -= weights.mean()          # the weights sum to zero
    if len(x) <= 2 * K:
        return np.array([])
    return np.convolve(x, weights, mode="valid")


def _run_statistics(run, burn_in):
    run = run[run.step >= burn_in].sort_values("step")
    stats = {}
    for name, column in (("Y", "Y_real"), ("C", "C_real"), ("I", "I_real")):
        values = run[column].to_numpy()
        values = values[values > 0]
        stats[f"growth_{name}"] = (np.diff(np.log(values)).mean() if len(values) > 1
                                   else np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        log = {column: np.log(run[column].clip(lower=1e-12).to_numpy())
               for column in ("Y_real", "C_real", "I_real", "L", "AB", "cpi")}
    bpf = {column: bk_filter(values) for column, values in log.items()}
    bpf["U"] = bk_filter(run["U"].to_numpy())
    bpf["inflation"] = bk_filter(run["inflation"].to_numpy())
    bpf["markup"] = bk_filter(run["markup"].to_numpy())
    y = bpf["Y_real"]
    if len(y) == 0 or np.std(y) == 0:
        return stats
    stats["sd_Y"] = np.std(y)
    stats["rel_sd_C"] = np.std(bpf["C_real"]) / np.std(y)
    stats["rel_sd_I"] = np.std(bpf["I_real"]) / np.std(y)
    for name, column in (("L", "L"), ("U", "U"), ("AB", "AB"), ("cpi", "cpi"),
                         ("inflation", "inflation"), ("markup", "markup")):
        series = bpf[column]
        stats[f"corr_{name}"] = (np.corrcoef(y, series)[0, 1] if np.std(series) > 0
                                 else np.nan)
    stats["mean_U"] = run["U"].mean()
    stats["mean_markup"] = run["markup"].mean()
    stats["mean_I_Y"] = (run["I_real"] / run["Y_real"]).mean()
    stats["mean_debt_gdp"] = run["debt_gdp"].mean()
    return stats


def validation_table(macro, burn_in=100):
    """Statistics of each run (after burn_in periods); mean and standard
    deviation across runs, by scenario, with the values of the paper"""
    rows = []
    for (scenario, run_nr), run in macro.groupby(["scenario", "run"]):
        rows.append({"scenario": scenario, "run": run_nr, **_run_statistics(run, burn_in)})
    per_run = pd.DataFrame(rows)
    tables = {}
    for scenario, frame in per_run.groupby("scenario"):
        stats = frame.drop(columns=["scenario", "run"])
        table = pd.DataFrame({"mean": stats.mean(), "sd (runs)": stats.std()})
        table["paper"] = [PAPER.get(name, np.nan) for name in table.index]
        tables[scenario] = table
    return tables


#################################
### Stock-flow consistency and accounting tables
#################################

def sfc_report(accounts, macro):
    """Largest consistency gaps, relative to GDP"""
    merged = accounts.merge(macro[KEYS + ["GDP", "identity_gap", "Y_real"]], on=KEYS)
    gdp = merged["GDP"].abs().replace(0, np.nan)
    return pd.Series({
        "TFM rows (max |sum| / GDP)": (merged["tfm_row_gap"].abs() / gdp).max(),
        "TFM columns (max |sum| / GDP)": (merged["tfm_column_gap"].abs() / gdp).max(),
        "Fin. system net worth (max / GDP)": (merged["bs_gap"].abs() / gdp).max(),
        "Y - (C + G + I + dN) (max / Y)": (merged["identity_gap"].abs()
                                       / merged["Y_real"].replace(0, np.nan)).max(),
    })


def _period_values(accounts, period=None, scenario=None):
    frame = accounts if scenario is None else accounts[accounts.scenario == scenario]
    period = frame.step.max() if period is None else period
    return frame[frame.step == period].mean(numeric_only=True), period


def balance_sheet_table(accounts, period=None, scenario=None):
    """Aggregate balance sheet at the end of the period (mean across runs)"""
    scheme = _accounting_scheme()
    values, period = _period_values(accounts, period, scenario)
    table = pd.DataFrame(0.0, index=[label for _, label, _ in scheme.BS_ROWS],
                         columns=[label for _, label in scheme.SECTORS])
    for row, label, sectors in scheme.BS_ROWS:
        for sector in sectors:
            sector_label = dict(scheme.SECTORS)[sector]
            table.loc[label, sector_label] = values.get(scheme.bs_var(row, sector), 0.0)
    table["Total"] = table.sum(axis=1)
    return table


def transaction_flow_table(accounts, period=None, scenario=None):
    """Transaction flow matrix of the period (mean across runs)"""
    scheme = _accounting_scheme()
    values, period = _period_values(accounts, period, scenario)
    columns = [f"{label} {kind}".strip() for _, label, kind in scheme.TFM_COLUMNS]
    keys = [column for column, _, _ in scheme.TFM_COLUMNS]
    table = pd.DataFrame(0.0, index=[label for _, label, _ in scheme.TFM_ROWS], columns=columns)
    for row, label, row_columns in scheme.TFM_ROWS:
        for column in row_columns:
            table.loc[label, columns[keys.index(column)]] = values.get(
                scheme.tfm_var(row, column), 0.0)
    table["Total"] = table.sum(axis=1)
    table.loc["Total"] = table.sum(axis=0)
    return table


#################################
### Report and plots
#################################

def report(data, burn_in=100):
    macro = data.get("Macro")
    accounts = data.get("National_Accounts")
    if macro is None or macro.empty:
        print("No observations of the Macro space")
        return
    print("\n=== Stock-flow consistency (should be ~0) ===")
    if accounts is not None:
        print(sfc_report(accounts, macro).to_string(float_format=lambda v: f"{v:.2e}"))
    print(f"\n=== Validation statistics (after {burn_in} periods; paper: Tables 2-3) ===")
    for scenario, table in validation_table(macro, burn_in).items():
        print(f"\n--- {scenario} ---")
        print(table.to_string(float_format=lambda v: f"{v:.4f}"))
    if accounts is not None:
        for scenario in accounts.scenario.unique():
            period = int(accounts.step.max())
            print(f"\n=== Balance sheet, end of period {period} ({scenario}, mean of runs) ===")
            print(balance_sheet_table(accounts, period, scenario)
                  .to_string(float_format=lambda v: f"{v:,.1f}"))
            print(f"\n=== Transaction flow matrix, period {period} ({scenario}) ===")
            print(transaction_flow_table(accounts, period, scenario)
                  .to_string(float_format=lambda v: f"{v:,.1f}"))


MACRO_PANELS = [
    ("log output, consumption, investment", ["Y_real", "C_real", "I_real"], "log"),
    ("unemployment rate", ["U"], None),
    ("output growth (log diff.)", ["g_Y"], None),
    ("log wage and price index", ["w", "cpi"], "log"),
    ("average mark-up (CG)", ["markup"], None),
    ("log productivity: frontier and average", ["A_max", "A_avg"], "log"),
    ("public debt / GDP", ["debt_gdp"], None),
    ("firms exiting per period", ["exits_cg", "exits_kg"], None),
    ("investment / output (real)", ["I_Y"], None),
]


def plot_macro(macro, results_dir, burn_in=0):
    """One panel per macro variable: thin lines are the runs; one figure per
    scenario, saved in results_dir"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    macro = macro[macro.step >= burn_in].copy()
    macro["I_Y"] = macro["I_real"] / macro["Y_real"].replace(0, np.nan)
    files = []
    for scenario, frame in macro.groupby("scenario"):
        fig, axes = plt.subplots(3, 3, figsize=(15, 10))
        for ax, (title, columns, scale) in zip(axes.flat, MACRO_PANELS):
            for color, column in zip(("C0", "C1", "C2"), columns):
                for i, (_, run) in enumerate(frame.groupby("run")):
                    values = run[column].to_numpy(dtype=float)
                    if scale == "log":
                        values = np.log(np.where(values > 0, values, np.nan))
                    ax.plot(run["step"], values, color=color, lw=0.8, alpha=0.6,
                            label=column if i == 0 else None)
            ax.set_title(title, fontsize=10)
            if len(columns) > 1:
                ax.legend(fontsize=8)
        fig.suptitle(f"K+S model - {scenario}")
        fig.tight_layout()
        file = Path(results_dir) / f"macro_{scenario}.png"
        fig.savefig(file, dpi=110)
        plt.close(fig)
        files.append(file)
        print(f"Figure saved: {file}")
    return files


#################################
### Notebook helpers
#################################

KERNEL_BANDWIDTH = 3.0   # standard deviation of the Gaussian kernel, in periods (None: no smoothing)
CI_LEVEL = 0.95          # confidence interval across runs


def _smooth(values, bandwidth):
    if not bandwidth:
        return values
    radius = int(3 * bandwidth)
    kernel = np.exp(-0.5 * (np.arange(-radius, radius + 1) / bandwidth) ** 2)
    valid = ~np.isnan(values)
    filled = np.where(valid, values, 0.0)
    numerator = np.convolve(filled, kernel, mode="same")
    denominator = np.convolve(valid.astype(float), kernel, mode="same")
    with np.errstate(invalid="ignore", divide="ignore"):
        return numerator / denominator


def plot_grid(data, title, columns=None, ncol=4, bandwidth=KERNEL_BANDWIDTH,
              ci_level=CI_LEVEL, log=(), burn_in=0, scenario=None):
    """One panel per variable: thin lines are the runs (smoothed by a
    Gaussian kernel), the thick line the mean across runs and the band the
    confidence interval of the mean. data has the columns scenario, run,
    step and the variables (e.g. the means of process_outputs); log: the
    variables plotted in logs"""
    import matplotlib.pyplot as plt
    from scipy import stats

    if data is None or data.empty:
        return None
    frame = data[data.step >= burn_in]
    if scenario is not None:
        frame = frame[frame.scenario == scenario]
    columns = columns or [column for column in variables(frame)
                          if pd.api.types.is_numeric_dtype(frame[column])
                          and frame[column].nunique() > 1]
    nrow = math.ceil(len(columns) / ncol)
    fig, axes = plt.subplots(nrow, ncol, figsize=(4 * ncol, 2.8 * nrow), squeeze=False)
    for ax, column in zip(axes.flat, columns):
        for color, (scen, scen_frame) in zip(("C0", "C1", "C2", "C3"),
                                             frame.groupby("scenario")):
            wide = scen_frame.pivot_table(index="step", columns="run", values=column)
            values = wide.to_numpy(dtype=float)
            if column in log:
                values = np.log(np.where(values > 0, values, np.nan))
            smoothed = np.column_stack([_smooth(values[:, i], bandwidth)
                                        for i in range(values.shape[1])])
            for i in range(smoothed.shape[1]):
                ax.plot(wide.index, smoothed[:, i], color=color, lw=0.5, alpha=0.4)
            with warnings.catch_warnings():
                # periods where the variable is undefined in every run (log of 0)
                warnings.simplefilter("ignore", RuntimeWarning)
                mean = np.nanmean(smoothed, axis=1)
                std = np.nanstd(smoothed, axis=1, ddof=1)
            ax.plot(wide.index, mean, color=color, lw=1.8, label=scen)
            n = smoothed.shape[1]
            if n > 1:
                half = stats.t.ppf(0.5 + ci_level / 2, n - 1) * std / np.sqrt(n)
                ax.fill_between(wide.index, mean - half, mean + half, color=color, alpha=0.2)
        ax.set_title(f"log {column}" if column in log else column, fontsize=9)
        ax.tick_params(labelsize=7)
    for ax in list(axes.flat)[len(columns):]:
        ax.set_visible(False)
    if frame.scenario.nunique() > 1:
        axes.flat[0].legend(fontsize=7)
    fig.suptitle(title)
    fig.tight_layout()
    return fig


def style_accounting_table(table, caption):
    """Accounting table for display in a notebook (thousands separators,
    the totals in bold, zeros as blanks)"""
    def fmt(value):
        return "" if abs(value) < 1e-9 * max(1.0, table.abs().max().max()) else f"{value:,.1f}"
    styler = table.style.format(fmt).set_caption(caption)
    styler = styler.set_properties(subset=["Total"], **{"font-weight": "bold"})
    if "Total" in table.index:
        styler = styler.set_properties(subset=pd.IndexSlice[["Total"], :],
                                       **{"font-weight": "bold"})
    return styler.set_table_styles([{"selector": "caption",
                                     "props": "font-weight: bold; font-size: 1.1em"}])
