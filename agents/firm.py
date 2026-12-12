# -*- coding: utf-8 -*-
"""Firm: what the capital-good and consumption-good firms have in common

Finance (paper, section 2.3): the firms finance production and investment
with their liquid assets NW (deposits); when they are not enough, they
borrow the rest at the interest rate r, up to a maximum debt/sales ratio
Lambda: Deb <= Lambda S(t-1). A payment that the firm cannot make within
this limit is still financed (the firm cannot default inside the period),
but the firm becomes insolvent (negative net liquid assets) and exits at
the end of the period (section 2.4). The firms use their own funds first:
at the end of the period the deposits repay the debt.

Exit and entry (section 2.4): the number of firms is fixed; a firm that
exits is liquidated (its deposits repay its loans, the loans left are
written off and the deposits left go to the government) and the same agent
starts again as an entrant (new generation), with liquid assets paid by
the government.
"""

from .agents import EconomicAgent


class Firm(EconomicAgent):
    """Firm (abstract)"""

    def __init__(self, simulation, scenario, agent_number, agent_def):
        super().__init__(simulation, scenario, agent_number, agent_def)
        self.reset_finance()

    def reset_finance(self):
        """Stocks and status of a new firm (the flows of the period, e.g.
        profits, are kept until the next period)"""
        self.deposits = 0.0
        self.Deb = 0.0
        self.debt_start = 0.0
        self.S_prev = 0.0
        self.insolvent = False
        self.exiting = False
        self.age = 0
        self.generation = 0
        for flow in ("interest", "taxes", "profits"):
            if not hasattr(self, flow):
                setattr(self, flow, 0.0)

    #################################
    ### Credit
    #################################

    def credit_limit(self):
        """Lambda S(t-1): maximum stock of debt"""
        return self.parameter("Lambda", 2.0) * max(self.S_prev, 0.0)

    def credit_room(self):
        return max(0.0, self.credit_limit() - self.Deb)

    def available_funds(self):
        """Liquid assets plus the residual borrowing capacity"""
        return max(self.deposits, 0.0) + self.credit_room()

    def withdraw(self, amount):
        """Pays from the deposits; the firm borrows what is missing. Above
        the credit limit the firm becomes insolvent (it exits at the end of
        the period)"""
        missing = amount - self.deposits
        if missing > 1e-12:
            if missing > self.credit_room() + 1e-9:
                self.insolvent = True
            self.credit_market.lend(self, missing)
        self.deposits -= amount

    def pay_interest(self):
        """Interest r Deb on the debt at the start of the period"""
        self.interest = self.parameter("r", 0.01) * self.debt_start
        if self.interest > 0:
            self.credit_market.collect_interest(self, self.interest)
        return self.interest

    def repay_debt(self, buffer=0.0):
        """The deposits above a liquidity buffer repay the debt (own funds
        are used first)"""
        amount = min(max(self.deposits - buffer, 0.0), self.Deb)
        if amount > 0:
            self.credit_market.repay(self, amount)

    def liquidity_buffer(self):
        """Liquid assets kept to pay the wages of the next period (the firms
        finance production with their liquid assets): cash_buffer times the
        wage bill of the period"""
        return self.parameter("cash_buffer", 1.0) * getattr(self, "wage_bill", 0.0)

    def pay_taxes(self, profits):
        """Taxes on profits (tr) paid to the government"""
        tax_rate = self.parameter("tr", 0.1)
        self.taxes = tax_rate * max(profits, 0.0)
        if self.taxes > 0:
            self.pay_to(self.government(), self.taxes, "taxes")

    #################################
    ### Exit and entry
    #################################

    def liquidate(self):
        """Exit (section 2.4): the deposits repay the loans, the loans left
        are written off and the deposits left go to the government"""
        self.repay_debt(0.0)
        if self.Deb > 1e-12:
            self.credit_market.write_off(self)
        if self.deposits > 1e-12:
            self.pay_to(self.government(), self.deposits, "liquidation",
                        payer_account="KA")
        self.deposits = 0.0

    def start_as_entrant(self, liquid_assets):
        """The firm starts again as an entrant: the government pays its
        initial liquid assets"""
        generation = self.generation + 1
        self.reset_finance()
        self.generation = generation
        if liquid_assets > 0:
            self.government().pay_to(self, liquid_assets, "entry", receiver_account="KA")
