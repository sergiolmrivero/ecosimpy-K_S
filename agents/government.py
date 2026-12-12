# -*- coding: utf-8 -*-
"""Public sector (paper, section 2.6)

The government levies taxes on the profits of the firms (tax rate tr) and
pays the unemployment benefit w^u = phi w to the unemployed workers. It
also pays the liquid assets of the entrant firms (section 2.4), receives
what is left of the deposits of the firms that exit and the profits of the
financial system (interest on loans minus loans written off).

Autonomous public spending (an extension, not in the paper): in each
period the government buys consumption goods for G = g_gov w(t) L^S, a
share g_gov of the potential wage bill. G is indexed to the wage, but does
not depend on employment or income: it is a component of aggregate demand
independent of the current activity. With g_gov = 0 (the benchmark) the
government does not buy goods, as in the paper.

Its account in the financial system (deposits) may be negative: the public
debt. The deficit is the change of the debt.
"""

from .agents import EconomicAgent
from spaces import phases


class Government(EconomicAgent):
    """Government"""

    PHASES = [
        (phases.SPENDING, "spend"),
        (phases.MACRO, "statistics"),
    ]

    def initialize(self):
        """The initial account is set by the Credit_Market at the start of
        the run (so that the financial system has zero net worth)"""
        self.deposits = 0.0
        self.taxes = 0.0
        self.dole = 0.0
        self.entry_transfers = 0.0
        self.liquidations = 0.0
        self.fin_profits = 0.0
        self.deficit = 0.0
        self.debt = 0.0
        self.G_budget = 0.0
        self.gov_spending = 0.0

    def spend(self):
        """Autonomous public spending: G = g_gov w L^S, demanded in the
        consumption-good market"""
        labor_market = self.simulation.spaces.get("Labor_Market")
        market = self.simulation.spaces.get("Consumption_Market")
        self.G_budget = self.parameter("g_gov", 0.0) * labor_market.w * labor_market.LS
        self.gov_spending = 0.0
        if self.G_budget > 0 and market is not None:
            market.set_budget(self, self.G_budget)

    def spent(self, amount):
        """CG market: the government paid amount for consumption goods"""
        self.gov_spending = amount
        self.withdraw(amount)

    def statistics(self):
        """Flows of the period (from the national accounts) and debt"""
        accounts = self.accounts
        if accounts is not None:
            self.taxes = accounts.flow("taxes", "gov")
            self.dole = -accounts.flow("dole", "gov")
            self.entry_transfers = -accounts.flow("entry", "gov")
            self.liquidations = accounts.flow("liquidation", "gov")
            self.fin_profits = accounts.flow("fin_profits", "gov")
            self.gov_spending = -accounts.flow("gov_spending", "gov")
        self.debt = -self.deposits
        self.deficit = (self.gov_spending + self.dole + self.entry_transfers - self.taxes
                        - self.liquidations - self.fin_profits)
