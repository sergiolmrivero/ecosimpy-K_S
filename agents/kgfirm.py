# -*- coding: utf-8 -*-
"""Capital-good firm (paper, section 2.2)

The technology of the firm is (A_i, B_i): A_i is the labor productivity of
the machine it manufactures for the consumption-good industry and B_i the
labor productivity of its own production technique. The firm

    RESEARCH   spends nu S(t-1) in R&D (3), split between innovation and
               imitation; searches with probabilities (4)-(5); innovations
               are draws of Beta(alpha_1, beta_1) on [x_low, x_high];
               imitation copies a competitor chosen by technological
               proximity; it chooses the machine to produce by (6) and sets
               its price (1)-(2);
    ADVERTISE  sends brochures to its historical clients HC and to
               NC = gamma HC new potential clients (KG market);
    ORDERS     receives the orders of the CG firms (KG market);
    LABOR_DEMAND  labor demand: machines ordered / B + researchers;
    PRODUCTION produces the machines ordered (scaled down if the labor
               market rations labor); they are delivered and paid at the
               end of the period (KG market, DELIVERY);
    ACCOUNTING profits, interest, taxes, debt;
    EXIT       exits if insolvent or without market share (section 2.4).

The initial values come from scenarios.json (agents_init: KGFirm).
"""

from . import equations as eq
from .capital import Brochure
from .firm import Firm
from spaces import phases


class KGFirm(Firm):
    """Capital-good firm"""

    PHASES = [
        (phases.RESEARCH, "research"),
        (phases.ADVERTISE, "advertise"),
        (phases.LABOR_DEMAND, "demand_labor"),
        (phases.PRODUCTION, "produce"),
        (phases.ACCOUNTING, "accounting"),
        (phases.EXIT, "check_exit"),
        (phases.MACRO, "update_observed_vars"),
    ]

    def __init__(self, simulation, scenario, agent_number, agent_def):
        super().__init__(simulation, scenario, agent_number, agent_def)
        self.clients = set()

    @property
    def capital_market(self):
        return self.spaces.get("Capital_Market")

    @property
    def labor_market(self):
        return self.spaces.get("Labor_Market")

    #################################
    ### Initial state
    #################################

    def initialize(self):
        """Initial values from scenarios.json (A0, B0, NW0, S0)"""
        self.reset_finance()
        self.profits = self.taxes = self.interest = 0.0
        self.reset_period()
        self.A = float(self.A0)
        self.B = float(self.B0)
        self.deposits = float(self.NW0)
        self.S_prev = float(self.S0)
        self.clients = set()
        self.periods_without_share = 0
        w = float(self.parameter("w0", 1.0))
        self.c = eq.kg_unit_cost(w, self.B)
        self.p = eq.kg_price(self.c, self.parameter("m1", 0.04))
        self.market_share = 1.0 / max(1, len(self.simulation.agents_by_type.get("KGFirm", {})))
        self.update_observed_vars()

    def reset_period(self):
        self.orders = 0.0
        self.order_list = []
        self.S = 0.0
        self.Q = 0.0
        self.LD = 0.0
        self.labor = 0.0
        self.wage_bill = 0.0
        self.delivery_ratio = 1.0
        self.RD = 0.0
        self.RD_workers = 0.0
        self.IN = 0.0
        self.IM = 0.0
        self.innovated = 0
        self.imitated = 0

    #################################
    ### R&D and technology (1)-(6)
    #################################

    def research(self):
        """R&D (3), innovation (4), imitation (5) and choice of the
        machine to produce (6); price (1)-(2)"""
        self.reset_period()
        self.debt_start = self.Deb
        w = self.labor_market.w
        rng = self.rng
        self.RD = eq.rd_expenditure(self.parameter("nu"), self.S_prev)
        self.RD_workers = self.RD / w
        # search effort in researchers (README, "Implementation choices")
        self.IN, self.IM = eq.rd_split(self.RD_workers, self.parameter("xi"))
        self.theta_in = eq.access_probability(self.parameter("zeta1"), self.IN)
        self.theta_im = eq.access_probability(self.parameter("zeta2"), self.IM)

        current = (self.A, self.B)
        candidates = [current]
        innovation = imitation = None
        if rng.random() < self.theta_in:
            innovation = eq.innovation(rng, self.A, self.B,
                                       self.parameter("alpha1"), self.parameter("beta1"),
                                       self.parameter("x_low"), self.parameter("x_high"))
            candidates.append(innovation)
        if rng.random() < self.theta_im:
            imitation = self.imitate(rng)
            if imitation is not None:
                candidates.append(imitation)

        best = eq.best_technology(w, candidates, self.parameter("m1"), self.parameter("b"))
        self.innovated = int(innovation is not None and best is innovation)
        self.imitated = int(imitation is not None and best is imitation)
        self.A, self.B = best
        self.c = eq.kg_unit_cost(w, self.B)
        self.p = eq.kg_price(self.c, self.parameter("m1"))

    def imitate(self, rng):
        """Copies the technology of a competitor, chosen with probability
        proportional to the inverse of the technological distance"""
        others = self.capital_market.technologies(exclude=self)
        if not others:
            return None
        weights = eq.imitation_weights(self.A, self.B, others)
        index = rng.choice(len(others), p=weights)
        return others[index]

    def advertise(self):
        """Brochures to the historical clients and to new potential clients"""
        self.capital_market.advertise(self, Brochure(self, self.A, self.p))

    #################################
    ### Orders, labor and production
    #################################

    def receive_order(self, order):
        self.order_list.append(order)
        self.orders += order.units

    def credit_limit(self):
        """Lambda times the sales of the last period or the value of the
        orders in hand (trade credit of a producer to order)"""
        return self.parameter("Lambda", 2.0) * max(self.S_prev, self.orders * self.p)

    def demand_labor(self):
        """Machines ordered / B plus the researchers"""
        self.LD = self.orders / self.B + self.RD_workers
        self.labor_market.set_demand(self, self.LD)

    def hire(self, labor, w):
        """Labor market: the firm hires labor and pays the wages"""
        self.labor = labor
        self.wage_bill = w * labor
        return self.wage_bill

    def produce(self):
        """The machines ordered, scaled down if labor was rationed"""
        self.delivery_ratio = self.labor / self.LD if self.LD > 0 else 1.0
        self.Q = self.orders * self.delivery_ratio

    def sold(self, value):
        """A machine delivery was paid (KG market)"""
        self.S += value

    #################################
    ### Accounting, exit and entry
    #################################

    def accounting(self):
        """Profits S - wages (production and R&D) - r Deb, taxes and debt"""
        interest = self.pay_interest()
        self.profits = self.S - self.wage_bill - interest
        self.pay_taxes(self.profits)
        self.repay_debt(self.liquidity_buffer())
        self.S_prev = self.S
        self.age += 1

    def check_exit(self):
        """Exit if insolvent or with near zero market share (section 2.4)
        for kg_exit_periods consecutive periods"""
        if self.market_share < self.parameter("f_min_kg", 1e-4):
            self.periods_without_share += 1
        else:
            self.periods_without_share = 0
        no_share = self.periods_without_share >= self.parameter("kg_exit_periods", 20)
        self.exiting = bool(self.insolvent or no_share)

    def enter(self, A, B, liquid_assets, clients):
        """Starts again as an entrant (KG market, ENTRY)"""
        self.liquidate()
        self.start_as_entrant(liquid_assets)
        self.A, self.B = A, B
        w = self.labor_market.w
        self.c = eq.kg_unit_cost(w, self.B)
        self.p = eq.kg_price(self.c, self.parameter("m1"))
        self.clients = set(clients)
        self.market_share = 0.0
        self.periods_without_share = 0

    def update_observed_vars(self):
        self.NW = self.deposits
        self.n_clients = len(self.clients)
        self.net_liquid_assets = self.deposits - self.Deb
