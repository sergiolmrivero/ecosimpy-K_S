# -*- coding: utf-8 -*-
"""Accounting scheme of the aggregate balance sheet and transaction flow
matrix of the K+S model (Dosi, Fagiolo and Roventini, 2010).

This module has no dependencies, so that calibration/calibration.py and
utils/ks_utils.py can read it without importing EcoSimpy.

The paper has no bank: "the financial market appears as a constraint". To
close the model in a stock-flow consistent way, the deposits (the liquid
assets NW of the firms and the money of the households), the loans (Deb of
the firms) and the account of the government are held in a passive
financial system ("fin", kept by the Credit_Market space). It charges the
interest rate r on loans, pays no interest on deposits, writes off the
loans of the firms that exit and transfers its profits to the government,
so its net worth is always zero.

Sectors: households (hh), consumption-good firms (cg), capital-good firms
(kg), government (gov) and financial system (fin).

The observed variables of the National_Accounts space are

    bs__<row>__<sector>      balance sheet at the end of the period
    tfm__<row>__<column>     transaction flows of the period

Sign conventions (Godley and Lavoie, 2007): in the balance sheet assets are
positive and liabilities negative; in the transaction flow matrix sources of
funds are positive and uses negative. The rows and the columns of the
transaction flow matrix sum to zero, and so do the rows of financial assets
of the balance sheet; the real assets (machines and inventories) are the
net worth of the economy.
"""

SECTORS = [
    ("hh", "Households"),
    ("cg", "Cons. firms"),
    ("kg", "Cap. firms"),
    ("gov", "Govt."),
    ("fin", "Fin. system"),
]

# balance sheet rows and the sectors that hold the stock
BS_ROWS = [
    ("deposits", "Deposits (liquid assets)", ["hh", "cg", "kg", "fin"]),
    ("loans", "Loans (Deb)", ["cg", "kg", "fin"]),
    ("gov_account", "Gov. account", ["gov", "fin"]),
    ("inventories", "Inventories", ["cg"]),
    ("capital", "Machines", ["cg"]),
    ("net_worth", "Net worth", ["hh", "cg", "kg", "gov", "fin"]),
]

FINANCIAL_ROWS = ["deposits", "loans", "gov_account"]
REAL_ROWS = ["inventories", "capital"]

# columns of the transaction flow matrix: current (CA) and capital (KA) accounts
TFM_COLUMNS = [
    ("hh", "Households", ""),
    ("cg_ca", "Cons. firms", "CA"),
    ("cg_ka", "Cons. firms", "KA"),
    ("kg_ca", "Cap. firms", "CA"),
    ("kg_ka", "Cap. firms", "KA"),
    ("gov", "Govt.", ""),
    ("fin_ca", "Fin. system", "CA"),
    ("fin_ka", "Fin. system", "KA"),
]

TFM_ROWS = [
    ("consumption", "Consumption", ["hh", "cg_ca"]),
    ("gov_spending", "Government spending", ["gov", "cg_ca"]),
    ("investment", "Investment (machines)", ["cg_ka", "kg_ca"]),
    ("inventories", "Change in inventories", ["cg_ca", "cg_ka"]),
    ("wages", "Wages", ["hh", "cg_ca", "kg_ca"]),
    ("dole", "Unemployment benefits", ["hh", "gov"]),
    ("taxes", "Taxes", ["hh", "cg_ca", "kg_ca", "gov"]),
    ("loan_interest", "Loans interest", ["cg_ca", "kg_ca", "fin_ca"]),
    ("fin_profits", "Fin. system profits", ["gov", "fin_ca"]),
    ("profits", "Profits", ["cg_ca", "cg_ka", "kg_ca", "kg_ka"]),
    ("entry", "Entrants' liquid assets", ["cg_ka", "kg_ka", "gov"]),
    ("liquidation", "Liquidation of exiting firms", ["cg_ka", "kg_ka", "gov"]),
    ("writeoff", "Loans written off", ["cg_ka", "kg_ka", "fin_ca"]),
    ("d_deposits", "Δ Deposits", ["hh", "cg_ka", "kg_ka", "fin_ka"]),
    ("d_loans", "Δ Loans", ["cg_ka", "kg_ka", "fin_ka"]),
    ("d_gov_account", "Δ Gov. account", ["gov", "fin_ka"]),
]

# sector of each agent type, and the columns of its accounts
AGENT_SECTOR = {
    "Household": "hh",
    "CGFirm": "cg",
    "KGFirm": "kg",
    "Government": "gov",
}
CURRENT_ACCOUNT = {"hh": "hh", "cg": "cg_ca", "kg": "kg_ca", "gov": "gov", "fin": "fin_ca"}
CAPITAL_ACCOUNT = {"hh": "hh", "cg": "cg_ka", "kg": "kg_ka", "gov": "gov", "fin": "fin_ka"}

# checks of the stock-flow consistency (observed variables of the space)
CHECKS = ["tfm_row_gap", "tfm_column_gap", "bs_gap"]


def bs_var(row, sector):
    return f"bs__{row}__{sector}"


def tfm_var(row, column):
    return f"tfm__{row}__{column}"


def observed_variables():
    """Names of the observed variables of the National_Accounts space"""
    names = [bs_var(row, sector) for row, _, sectors in BS_ROWS for sector in sectors]
    names += [tfm_var(row, column) for row, _, columns in TFM_ROWS for column in columns]
    return names + CHECKS
