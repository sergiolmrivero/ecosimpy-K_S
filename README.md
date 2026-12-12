# "Schumpeter meeting Keynes" (K+S) model in EcoSimpy

**English** | [Português](README.pt.md)

[![Repository](https://img.shields.io/badge/GitHub-ecosimpy--K__S-181717?logo=github)](https://github.com/sergiolmrivero/ecosimpy-K_S)
[![Release](https://img.shields.io/github/v/release/sergiolmrivero/ecosimpy-K_S)](https://github.com/sergiolmrivero/ecosimpy-K_S/releases/latest)
![Python](https://img.shields.io/badge/python-%3E%3D3.13-blue?logo=python&logoColor=white)
[![License](https://img.shields.io/badge/license-GPL--3.0-green)](LICENSE)

**Libraries:**
[![EcoSimpy](https://img.shields.io/pypi/v/EcoSimpy?label=EcoSimpy&color=2E7D32)](https://pypi.org/project/EcoSimpy/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![PyArrow](https://img.shields.io/badge/PyArrow-D22128?logo=apache&logoColor=white)](https://arrow.apache.org/docs/python/)
[![Matplotlib](https://img.shields.io/badge/Matplotlib-11557C)](https://matplotlib.org/)
[![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![Jupyter](https://img.shields.io/badge/Jupyter-F37626?logo=jupyter&logoColor=white)](https://jupyter.org/)

Agent-based, stock-flow consistent implementation of the model of

> Dosi, G., Fagiolo, G. and Roventini, A. (2010). Schumpeter meeting Keynes: A
> policy-friendly model of endogenous growth and business cycles. *Journal of
> Economic Dynamics and Control*, 34, 1748–1767.

The architecture follows the benchmark model
[ecosimpy-benchmark](https://github.com/sergiolmrivero/ecosimpy-benchmark):
agents in `agents/`, markets and national accounts as *spaces* in `spaces/`,
the model in `models/model.json`, scenarios and initial values in two
scenario files (written by `calibration/calibration.py`), and observations
in parquet files in `runs/`.

## Repository and installation

Source code: <https://github.com/sergiolmrivero/ecosimpy-K_S>

```bash
git clone https://github.com/sergiolmrivero/ecosimpy-K_S.git
cd ecosimpy-K_S
pip install -r requirements.txt
```

## How to run

```bash
python run_model.py                         # both regimes, scenario files as they are
python run_model.py --regime normal         # only scenarios/scenarios.json
python run_model.py --regime schumpeterian  # only scenarios/scenarios_schumpeterian.json
python run_model.py --calibrate             # rewrites both files (600 periods, 4 runs)
python run_model.py --calibrate --steps 300 --runs 8
python run_model.py --calibrate --regime schumpeterian --set g_gov=0.15
python run_model.py --calibrate --set tr=0.2 phi=0.6  # policy experiments
python run_model.py --parallel 1 --no-plots
```

Or with the notebook [ks_model.ipynb](ks_model.ipynb) (in the format of
`benchmark.ipynb`): calibration, execution, consistency checks, validation
statistics, plots of aggregates, agents and markets, balance sheet and
transaction flow matrix (first and last period), and micro distributions
(firm size and growth).

### Regimes and scenario files

| Regime | File | Scenario | Parameters |
|---|---|---|---|
| normal | `scenarios/scenarios.json` | `Benchmark` | Table 1 (tr = 0.10, φ = 0.40), `g_gov` = 0 |
| schumpeterian | `scenarios/scenarios_schumpeterian.json` | `Schumpeterian` | tr = φ = 0, `g_gov` = 0.10 |

**Autonomous public spending** (an extension; not in the paper): in the
spending phase the government buys consumption goods worth
G = `g_gov` · w · L^S (a share of the full-employment wage bill, indexed to
the wage). The purchase goes through the same consumption-good market as the
households (same rule for splitting demand among firms, and the same
rationing when inventories run short), and it is financed by the
government's account at the financial system. In the transaction flow
matrix it is the row "Government spending" (government → CG firms, current
account), and the identity becomes Y = C + G + I + ΔN. The stationary
initial state includes G:
Q = (φ + g_gov) L^S / ((1 + μ)/A − (1 − φ) λ).

`run_model.py` (1) writes the absolute paths of this folder to
`config.json`, (2) optionally recalibrates, (3) runs the simulation of each
regime (runs in parallel, `parallel_runs` from `model.json`), (4) saves the
means in `results/<regime>/*.csv`, (5) prints the consistency checks, the
validation statistics of Tables 2–3 of the paper, the balance sheet and the
transaction flow matrix, and (6) saves the plots in
`results/macro_<scenario>.png`. With 600 periods and 4 runs it takes about
30 s (both regimes).

Requirements: Python ≥ 3.13, [EcoSimpy](https://github.com/sergiolmrivero/EcoSimpy), numpy, pandas, pyarrow, matplotlib, scipy (and Jupyter for the notebook).

## Structure

```
ecosimpy-K_S/
├── run_model.py              runs the model (main script)
├── requirements.txt          dependencies (pip install -r requirements.txt)
├── ks_model.ipynb            notebook: execution and analysis
├── config.json               paths (rewritten by run_model.py)
├── models/model.json         agents, spaces and schedule (EventSchedule)
├── scenarios/scenarios.json  normal regime: parameters, initial values, observed variables
├── scenarios/scenarios_schumpeterian.json  Schumpeterian regime (tr = φ = 0, public spending)
├── calibration/calibration.py  Table 1 + stationary initial state
├── agents/
│   ├── equations.py          equations of the paper (pure, numbered functions)
│   ├── agents.py             EconomicAgent (EventAgent, deposits, payments)
│   ├── firm.py               finance, exit and entry (shared by the firms)
│   ├── kgfirm.py             capital-good firm
│   ├── cgfirm.py             consumption-good firm
│   ├── capital.py            machine vintages, brochures, orders
│   ├── household.py          workers/consumers
│   └── government.py         public sector
├── spaces/
│   ├── phases.py             sequence of events of each period
│   ├── market.py             labor, capital, consumption and credit markets
│   ├── accounts.py           national accounts (BS and TFM) and macro aggregates
│   └── accounting_scheme.py  rows and columns of the accounting matrices
├── utils/ks_utils.py         outputs, band-pass filter, validation, tables, plots
├── runs/                     observer parquet files
├── results/                  csv files and figures
└── papers/                   paper and LaTeX summary
```

## Agents and markets

| Agent | No. | File | Behavior |
|---|---:|---|---|
| KGFirm | F1 = 50 | `kgfirm.py` | R&D (ν S), innovation and imitation, choice of machine (6), price with fixed markup (1)–(2), brochures, production to order |
| CGFirm | F2 = 200 | `cgfirm.py` | Adaptive expectations (7), production and inventories (8), expansion (9) and replacement (10) investment, supplier choice, financing, variable markup (11) |
| Household | 500 | `household.py` | Each agent is a group of L^S/500 workers; receives wages or unemployment benefits and consumes its income (15) |
| Government | 1 | `government.py` | Profit tax (tr), unemployment benefits (φw), autonomous spending G = g_gov w L^S, funds for entrants, receives liquidations and the profits of the financial system |

| Space | Class | Role |
|---|---|---|
| Labor_Market | `LaborMarket` | wage (14); L = min(L^D, L^S) with proportional rationing; pays wages and benefits |
| Capital_Market | `CapitalMarket` | brochures (historical clients + γ·HC new ones), orders, delivery at the end of the period, entry of KG firms |
| Consumption_Market | `ConsumptionMarket` | competitiveness (12), market shares (13), demand D_j = C f_j / p_j, sales, entry of CG firms |
| Credit_Market | `CreditMarket` | passive financial system: loans (Deb ≤ Λ S), interest r, write-offs, profits to the government |
| National_Accounts | `NationalAccounts` | balance sheet and transaction flow matrix of each period, SFC checks |
| Macro | `MacroEconomy` | aggregates (sums of the micro variables) and the national accounts identity |

## Sequence of events (`spaces/phases.py`)

The model uses EcoSimpy's `EventSchedule` without *ticks*: in each period
every agent and every market schedules one event per phase; the phases
follow the priorities below, and the agents of the same phase act in random
order (`tie_break: random`). This reproduces the timeline of section 2.1 of
the paper:

| Priority | Phase | Step in the paper |
|---:|---|---|
| 0 | wage (14), opening of the period | — |
| 10 | KG: R&D, innovation, imitation, machine (3)–(6) | 1 |
| 20 | KG: brochures | 2 |
| 30 | CG: expected demand, production, investment, supplier, financing, price; orders | 3 |
| 35 | Capital market: orders to the KG firms | 3 |
| 40–45 | Labor demand; labor market | 4 |
| 50 | Production | 4 |
| 55–60 | Consumption (15) and public spending; consumption-good market (12)–(13) | 5 |
| 65 | Delivery and payment of the machines (used from t+1) | 7 |
| 70 | Profits, interest, taxes, debt | — |
| 80–85 | Exit and entry | 6 |
| 90–95 | Statistics, aggregates, closing of the accounts | — |

## Equations → code

| Equation of the paper | Function |
|---|---|
| (1)–(2) machine cost and price | `equations.kg_unit_cost`, `kg_price` |
| c(A, t) = w/A | `equations.machine_unit_cost` |
| (3) RD = ν S(t−1); IN, IM | `equations.rd_expenditure`, `rd_split` |
| (4)–(5) innovation/imitation probabilities | `equations.access_probability` |
| A^in, B^in with Beta(α1, β1) on [x̲1, x̄1] | `equations.innovation` |
| imitation by technological proximity | `equations.imitation_weights` |
| (6) choice of machine | `equations.best_technology` |
| (7)–(8) expected demand, production, inventories | `equations.expected_demand`, `desired_production` |
| (9) expansion investment | `equations.desired_capital`, `expansion_investment` |
| (10) replacement by payback | `equations.is_replaced` |
| (11) price, markup | `equations.cg_price`, `markup` |
| (12) competitiveness and its average | `equations.competitiveness`, `average_competitiveness` |
| (13) replicator | `equations.replicator` |
| profits and liquid assets | `equations.cg_profits`, `liquid_assets` |
| L = min(L^D, L^S) | `equations.employment` |
| (14) wage | `equations.wage` |
| (15) consumption, w^u = φw | `equations.consumption`, `unemployment_benefit` |
| ΣQ_i + ΣQ_j = C + G + I + ΔN | `MacroEconomy.statistics` (`identity_gap`) |

## Stock-flow consistency

The paper has no bank. To close the model, deposits (the liquid assets NW
of the firms and the households' money), loans (Deb) and the government's
account are held at a **passive financial system** (`Credit_Market`, sector
`fin`). It lends when liquid assets are not enough, charges r, writes off
the loans of exiting firms and transfers its result to the government, so
its net worth is always zero. Every transfer of money between agents goes
through `pay_to`/`transfer` and is recorded in the ledger of
`National_Accounts`.

Sectors: households (hh), CG and KG firms (current account CA and capital
account KA), government (gov) and financial system (fin). Rows of the
transaction flow matrix: consumption, government spending, investment,
change in inventories, wages, unemployment benefits, taxes, interest,
profits of the financial system, profits (retained — the model has no
dividends), funds for entrants, liquidation of exiting firms, loan
write-offs, and the changes in deposits, loans and the government's account.

Checks computed in every period (observed in `National_Accounts`):
`tfm_row_gap`, `tfm_column_gap` (every flow of a sector matches a change in
its stocks) and `bs_gap` (net worth of the financial system). In the default
run all of them stay below 1e-13 of GDP, and the identity
Y = C + G + I + ΔN below 1e-15 — that is, rounding error.

Machines (at historical cost) and inventories (at unit cost) are the net
worth of the economy. The destruction of capital and inventories of exiting
firms, the machines of entrants and scrapping are changes in volume (not
transactions), so they are not in the transaction flow matrix.

## Implementation choices (gaps in the paper)

The paper leaves several details unspecified. The choices below are the
"implementation" parameters in `calibration/calibration.py` and can be
changed with `--set`:

| Topic | Choice |
|---|---|
| L^S, initial values | L^S = 250 000; w = A = B = 1; initial markup μ0 = 0.20; equal firms in the stationary state without technical change (see the docstring of `calibration.py`) |
| Machines | 1 machine = 1 unit of output per period; vintages aged 1…η at the start |
| R&D effort in (4)–(5) | measured in researchers (RD/w), since "R&D expenditures are employed to hire researchers paying the market wage" |
| Competitiveness (12) | price relative to the average price, and unfilled demand as a share of demand; the replicator (13) divides by \|Ē\| (with E < 0, dividing by Ē would reverse the selection) |
| Wage (14) | multiplicative: w(t) = w(t−1)(1 + ψ1 ΔAB/AB + ψ2 Δcpi/cpi + ψ3 ΔU/U); the "+" printed in the paper (and in the `.tex`) is a typo; AB = output/employment of the consumption-good sector |
| Desired capital | K^d = Q^d / u_d (u_d = 1); expansion capped at 25% of K per period (footnote 12) |
| Consumption | budget = income of the period (eq. 15); what is not bought because of rationing stays as involuntary savings (`c_wealth` = 0) |
| Financing | production first, then expansion, then replacement (footnote 16); firms keep a liquidity buffer equal to the wage bill and use the rest of their deposits to repay debt; KG firms can borrow against their order book |
| Exit | CG firm: market share < 1e-4 (after 4 periods of life) or insolvency (payments beyond Λ S(t−1)); KG firm: insolvency or market share < 1e-4 for 20 consecutive periods |
| Entry | fixed number of firms: the same agent restarts as an entrant (new `generation`), with liquid assets paid by the government; KG: technology = frontier × (1 + x), x ~ Beta(2,4) on the innovation support; CG: capital = average × U(φ1, φ2) with the best machine of a sample of suppliers, market share 1/F2 |
| Households | 500 agents, each a group of workers hired in random order |

## Results (Benchmark scenario, 4 runs × 600 periods, discarding the first 100)

| Statistic | Model | Paper |
|---|---:|---:|
| average growth of Y | 0.0285 | 0.0254 |
| average growth of C | 0.0285 | 0.0252 |
| average growth of I | 0.0319 | 0.0275 |
| standard deviation of Y (Bpf) | 0.125 | 0.081 |
| relative sd of C | 0.73 | 0.84 |
| relative sd of I | 29.6 | 5.79 |
| correlation with Y: employment | 0.87 | 0.67 |
| correlation with Y: unemployment | −0.87 | −0.66 |
| correlation with Y: productivity | 0.65 | 0.77 |
| correlation with Y: prices | −0.59 | −0.16 |
| correlation with Y: inflation | 0.35 | 0.40 |
| correlation with Y: markup | 0.25 | −0.20 |

The model reproduces self-sustained endogenous growth (at the same rate for
Y, C and I), endogenous cycles, consumption less volatile than output,
procyclical employment, countercyclical unemployment, procyclical
productivity, countercyclical prices and procyclical inflation.

**Known differences:**

- Fluctuations are stronger than in the paper, mainly those of investment:
  aggregate investment gets close to zero in recessions (a pure accelerator
  with expectations D^e = D(t−1), and replacement concentrated when a
  supplier makes a technological leap), which inflates the standard
  deviation of filtered log investment. Unemployment ranges from 0 to ~40%
  (mean 17%).
- The average markup is slightly procyclical (paper: countercyclical).
- The growth rate is sensitive to the exit rule of the KG firms
  (`kg_exit_periods`): entrants drawn from the frontier sometimes overtake
  it, so more turnover speeds up technical progress (8 periods: ~3.8%;
  20: ~2.9%; 40: ~1.7%).
- Schumpeterian regime without any autonomous demand (tr = φ = 0,
  `g_gov` = 0): the economy collapses to zero output in a few periods,
  because zero output is an absorbing state (D^e = 0 ⇒ Q^d = 0). Letting
  households spend their savings (`c_wealth` > 0) does not help: without
  rationing, household deposits are ≈ 0. That is why the file of the
  Schumpeterian regime includes autonomous public spending (`g_gov` = 0.10).

**Schumpeterian regime with autonomous public spending** (600 periods,
4 runs, statistics after 100 periods), compared with the normal regime:

| Statistic | Normal | Schumpeterian |
|---|---|---|
| average growth of Y | 0.0285 | 0.0263 |
| standard deviation of Y (filtered) | 0.12 | 0.45 |
| relative sd of C | 0.73 | 1.00 |
| correlation with Y: employment | 0.87 | 0.98 |
| average unemployment | 0.17 | 0.25 |
| firm debt / GDP | 2.0 | 5.5 |
| average G / GDP | 0 | 0.12–0.16 (up to 0.66 in recessions) |

With G the economy does not collapse and keeps growing (growth depends on
the technical progress of the KG sector), but the cycles become about four
times stronger. Consumption becomes as volatile as output, since household
income is wages only, and unemployment reaches ~88% in deep recessions. This
points in the direction of the paper's conclusion: automatic stabilizers
(unemployment benefits and taxes) reduce volatility and unemployment.

## Outputs

| File | Contents |
|---|---|
| `runs/*_<Agent>_obs1_*.parquet` | one row per agent, scenario, run and period |
| `runs/*_<Space>_obs1_*.parquet` | market variables, national accounts (`bs__*`, `tfm__*`) and aggregates (`Macro`) |
| `results/<regime>/macro.csv`, `results/<regime>/<space>.csv` | series of the spaces |
| `results/<regime>/<agent>_means.csv` | means across agents by scenario, run and period |
| `results/macro_<scenario>.png` | macro plots |

The observed variables are those marked `"observed": true` in the scenario
files (written by `calibration.py`).

## License

GPL-3.0 — see [LICENSE](LICENSE).
