# -*- coding: utf-8 -*-
"""Households: workers and consumers (paper, sections 2.5-2.6)

The labor supply L^S is exogenous and inelastic. Each Household agent is a
group of labor_capacity = L^S / (number of households) workers: in the
labor market (LABOR_MARKET) the groups are hired in random order until the
employment L = min(L^D, L^S) is reached, so some groups are employed, one
may be partly employed and the others are unemployed. Employed workers
receive the wage w, unemployed workers the benefit w^u = phi w paid by the
government.

Consumers "fully consume the income they receive" (15): in SPENDING the
budget of the household is the income of the period. What is not spent
because of rationing in the CG market (unfilled demand) stays in its
deposits (involuntary saving); a fraction c_wealth of these savings is
spent in each period (c_wealth = 0, the default, is eq. 15).
"""

from .agents import EconomicAgent
from spaces import phases


class Household(EconomicAgent):
    """Group of workers/consumers"""

    PHASES = [
        (phases.SPENDING, "spend"),
    ]

    @property
    def consumption_market(self):
        return self.spaces.get("Consumption_Market")

    def initialize(self):
        """Initial values from scenarios.json (labor_capacity, deposits0)"""
        self.deposits = float(getattr(self, "deposits0", 0.0))
        self.employed = 0.0
        self.unemployed = 0.0
        self.wage_income = 0.0
        self.dole_income = 0.0
        self.budget = 0.0
        self.consumption = 0.0

    def work(self, employed, w, w_u):
        """Labor market: employed workers of the group, wages and benefits
        (paid by the market, that records them)"""
        self.employed = employed
        self.unemployed = self.labor_capacity - employed
        self.wage_income = w * employed
        self.dole_income = w_u * self.unemployed
        self.deposits += self.wage_income + self.dole_income

    def spend(self):
        """(15) consumption budget: income of the period, plus a fraction
        c_wealth of the savings"""
        income = self.wage_income + self.dole_income
        savings = max(self.deposits - income, 0.0)
        self.budget = min(income + self.parameter("c_wealth", 0.0) * savings,
                          max(self.deposits, 0.0))
        self.consumption = 0.0
        self.consumption_market.set_budget(self, self.budget)

    def spent(self, amount):
        """CG market: the household paid amount for consumption goods"""
        self.consumption = amount
        self.deposits -= amount
