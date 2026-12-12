# -*- coding: utf-8 -*-
"""National accounts and macroeconomic aggregates of the K+S model

NationalAccounts: the agents and markets record in this space every
payment between sectors (a ledger of the transaction flows of the period)
and the change in the inventories of the CG firms (a non-monetary flow).
At the end of each period (CLOSE) the space computes

    - the aggregate balance sheet at the end of the period (bs__*);
    - the transaction flow matrix of the period (tfm__*): the flows of the
      ledger, the profits of the firms (balance of their current accounts,
      fully retained: there are no dividends in the model) and the changes
      in the financial stocks (differences between the balance sheets);
    - the consistency checks (should be zero up to rounding errors):
        tfm_row_gap     largest absolute sum of a row of the matrix
        tfm_column_gap  largest absolute sum of a column (every flow of a
                        sector is matched by a change in its stocks)
        bs_gap          net worth of the financial system (loans -
                        deposits - government account: money is created
                        only by loans and public deficits)

MacroEconomy: aggregate variables of the period, computed by summing the
micro variables (paper, section 2.1), and the national account identity
(paper, after eq. 15): sum_i Q_i + sum_j Q_j = Y = C + G + I + dN, plus the
autonomous public spending G when g_gov > 0: Y = C + G + I + dN.
"""

import math
from collections import defaultdict

from EcoSimpy import Space

from . import phases
from .phases import Periodic
from .accounting_scheme import (BS_ROWS, TFM_ROWS, TFM_COLUMNS, AGENT_SECTOR,
                                CURRENT_ACCOUNT, CAPITAL_ACCOUNT, FINANCIAL_ROWS,
                                bs_var, tfm_var)


class NationalAccounts(Periodic, Space):
    """Aggregate balance sheet and transaction flow matrix"""

    PHASES = [
        (phases.OPEN, "open_period"),
        (phases.CLOSE, "close_period"),
    ]

    def __init__(self, model, name):
        super().__init__(model, name)
        self.period = 0
        self.new_run()

    def start_run(self, now):
        self.period = int(now)
        self.new_run()
        self.schedule_phases(now)

    def new_run(self):
        self.balance_sheet = None
        self.flows = defaultdict(float)
        self.tfm = {}
        self.tfm_row_gap = self.tfm_column_gap = self.bs_gap = 0.0
        self.set_values({}, {})

    #################################
    ### Recording the flows
    #################################

    @staticmethod
    def sector(entity):
        """Sector of an agent, or the sector given by name ("hh", "fin"...)"""
        if isinstance(entity, str):
            return entity
        return AGENT_SECTOR.get(type(entity).__name__)

    def transfer(self, row, payer, receiver, amount, payer_account="CA",
                 receiver_account="CA"):
        """A payment of amount from payer to receiver in a row of the
        transaction flow matrix: a use (-) of the payer and a source (+) of
        the receiver"""
        if amount == 0:
            return
        for entity, sign, account in ((payer, -1, payer_account),
                                      (receiver, 1, receiver_account)):
            sector = self.sector(entity)
            if sector is None:
                continue
            columns = CURRENT_ACCOUNT if account == "CA" else CAPITAL_ACCOUNT
            self.flows[(row, columns[sector])] += sign * amount

    def internal_flow(self, row, agent, amount):
        """A non-monetary flow of a firm (change in inventories): + amount in
        its current account, - in its capital account"""
        sector = self.sector(agent)
        if sector is None or amount == 0:
            return
        self.flows[(row, CURRENT_ACCOUNT[sector])] += amount
        self.flows[(row, CAPITAL_ACCOUNT[sector])] -= amount

    def flow(self, row, column):
        """A flow of the period recorded so far"""
        return self.flows.get((row, column), 0.0)

    #################################
    ### Periods
    #################################

    def open_period(self):
        """The initial balance sheet is computed in the first period, after
        every agent has its initial state"""
        if self.balance_sheet is None:
            self.balance_sheet = self.compute_balance_sheet()
        self.flows = defaultdict(float)

    def close_period(self):
        end = self.compute_balance_sheet()
        tfm = self.transaction_flow_matrix(self.balance_sheet, end)
        self.check(end, tfm)
        self.balance_sheet = end
        self.tfm = tfm
        self.set_values(end, tfm)

    def transaction_flow_matrix(self, start, end):
        tfm = defaultdict(float, self.flows)
        # profits: balance of the current account, retained (capital account)
        for sector in ("cg", "kg"):
            ca = CURRENT_ACCOUNT[sector]
            profits = sum(value for (row, column), value in self.flows.items()
                          if column == ca and row != "profits")
            tfm[("profits", ca)] = -profits
            tfm[("profits", CAPITAL_ACCOUNT[sector])] = profits

        def change(row, sector):
            return end.get((row, sector), 0.0) - start.get((row, sector), 0.0)

        # changes in stocks: an increase of an asset is a use (-), of a
        # liability (negative stock) a source (+): - change of the stock
        stocks = {
            "d_deposits": ("deposits", ["hh", "cg", "kg", "fin"]),
            "d_loans": ("loans", ["cg", "kg", "fin"]),
            "d_gov_account": ("gov_account", ["gov", "fin"]),
        }
        for tfm_row, (bs_row, sectors) in stocks.items():
            for sector in sectors:
                tfm[(tfm_row, CAPITAL_ACCOUNT[sector])] = -change(bs_row, sector)
        return dict(tfm)

    def check(self, bs, tfm):
        rows = [sum(tfm.get((row, column), 0.0) for column, _, _ in TFM_COLUMNS)
                for row, _, _ in TFM_ROWS]
        columns = [sum(tfm.get((row, column), 0.0) for row, _, _ in TFM_ROWS)
                   for column, _, _ in TFM_COLUMNS]
        self.tfm_row_gap = max(abs(value) for value in rows)
        self.tfm_column_gap = max(abs(value) for value in columns)
        self.bs_gap = abs(sum(bs.get((row, "fin"), 0.0) for row in FINANCIAL_ROWS))

    def set_values(self, balance_sheet, tfm):
        """Observed variables of the space"""
        for row, _, sectors in BS_ROWS:
            for sector in sectors:
                setattr(self, bs_var(row, sector), balance_sheet.get((row, sector), 0.0))
        for row, _, columns in TFM_ROWS:
            for column in columns:
                setattr(self, tfm_var(row, column), tfm.get((row, column), 0.0))

    #################################
    ### Balance sheet
    #################################

    def compute_balance_sheet(self):
        """Aggregate balance sheet at the end of the period: assets (+) and
        liabilities (-) of each sector; machines at historical cost and
        inventories at unit cost"""
        bs = defaultdict(float)
        for agent in self.agents.values():
            sector = self.sector(agent)
            if sector in ("hh", "cg", "kg"):
                bs[("deposits", sector)] += agent.deposits
                bs[("deposits", "fin")] -= agent.deposits
            if sector in ("cg", "kg"):
                bs[("loans", sector)] -= agent.Deb
                bs[("loans", "fin")] += agent.Deb
            if sector == "cg":
                bs[("inventories", "cg")] += agent.N * agent.c
                bs[("capital", "cg")] += agent.capital.book_value()
            elif sector == "gov":
                bs[("gov_account", "gov")] += agent.deposits
                bs[("gov_account", "fin")] -= agent.deposits
        for sector in ("hh", "cg", "kg", "gov", "fin"):
            bs[("net_worth", sector)] = sum(value for (row, s), value in bs.items()
                                            if s == sector and row != "net_worth")
        return dict(bs)


class MacroEconomy(Periodic, Space):
    """Aggregate variables of each period (sums of the micro variables)"""

    PHASES = [
        (phases.MACRO + 1, "statistics"),
    ]

    def __init__(self, model, name):
        super().__init__(model, name)
        self.period = 0

    def start_run(self, now):
        self.period = int(now)
        self.Y_prev = None
        self.C_prev = None
        self.I_prev = None
        self.schedule_phases(now)

    def statistics(self):
        spaces = self.simulation.spaces
        labor = spaces["Labor_Market"]
        consumption = spaces["Consumption_Market"]
        capital = spaces["Capital_Market"]
        credit = spaces["Credit_Market"]
        agents = self.simulation.agents_by_type
        cg_firms = list(agents.get("CGFirm", {}).values())
        kg_firms = list(agents.get("KGFirm", {}).values())
        government = next(iter(agents.get("Government", {}).values()), None)

        # real aggregates (paper's identity: sum Q_i + sum Q_j = C + G + I + dN)
        self.Q_cg = sum(cg.Q for cg in cg_firms)
        self.Q_kg = sum(kg.Q for kg in kg_firms)
        self.Y_real = self.Q_cg + self.Q_kg
        self.C_real = consumption.C_real
        self.G_real = consumption.G_real
        self.I_real = capital.delivered_units
        self.dN = sum(cg.Q - cg.sales for cg in cg_firms)
        self.identity_gap = self.Y_real - (self.C_real + self.G_real + self.I_real + self.dN)

        # nominal aggregates
        self.C = consumption.C_value
        self.G = consumption.G_value
        self.I = capital.investment_value
        self.dN_value = sum(cg.c * (cg.Q - cg.sales) for cg in cg_firms)
        self.GDP = self.C + self.G + self.I + self.dN_value
        self.K = sum(cg.capital.capacity() for cg in cg_firms)
        self.inventories = sum(cg.N for cg in cg_firms)

        # growth rates (log differences)
        self.g_Y = self._growth(self.Y_real, self.Y_prev)
        self.g_C = self._growth(self.C_real, self.C_prev)
        self.g_I = self._growth(self.I_real, self.I_prev)
        self.Y_prev, self.C_prev, self.I_prev = self.Y_real, self.C_real, self.I_real

        # labor market, prices and distribution
        self.w = labor.w
        self.L = labor.L
        self.LD = labor.LD
        self.U = labor.U
        self.AB = labor.AB
        self.cpi = consumption.cpi or 0.0
        self.inflation = consumption.inflation
        self.markup = consumption.avg_markup
        self.real_wage = self.w / self.cpi if self.cpi else 0.0
        self.wage_share = labor.wage_bill / self.GDP if self.GDP else 0.0

        # technology
        self.A_max = capital.A_max
        self.B_max = capital.B_max
        self.A_avg = (sum(v.units * v.A for cg in cg_firms for v in cg.capital.vintages)
                      / self.K if self.K > 0 else 0.0)

        # finance and public sector
        self.loans = credit.total_loans
        self.cg_liquid_assets = sum(cg.deposits for cg in cg_firms)
        self.kg_liquid_assets = sum(kg.deposits for kg in kg_firms)
        self.profits_cg = sum(cg.profits for cg in cg_firms)
        self.profits_kg = sum(kg.profits for kg in kg_firms)
        self.gov_deficit = government.deficit if government else 0.0
        self.gov_debt = government.debt if government else 0.0
        self.deficit_gdp = self.gov_deficit / self.GDP if self.GDP else 0.0
        self.G_gdp = self.G / self.GDP if self.GDP else 0.0
        self.debt_gdp = self.gov_debt / self.GDP if self.GDP else 0.0

        # industrial dynamics
        self.exits_cg = consumption.n_exits
        self.exits_kg = capital.n_exits
        self.hhi_cg = consumption.hhi
        self.hhi_kg = capital.hhi

    @staticmethod
    def _growth(current, previous):
        if not previous or previous <= 0 or current <= 0:
            return 0.0
        return math.log(current) - math.log(previous)
