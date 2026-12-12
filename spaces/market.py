# -*- coding: utf-8 -*-
"""Markets of the K+S model (Dosi, Fagiolo and Roventini, 2010)

    Labor_Market        LaborMarket        wage (14), employment
                                           L = min(L^D, L^S), wages and
                                           unemployment benefits
    Capital_Market      CapitalMarket      brochures, orders and delivery of
                                           machines; entry of KG firms
    Consumption_Market  ConsumptionMarket  competitiveness (12), market
                                           shares (13), demand and sales;
                                           entry of CG firms
    Credit_Market       CreditMarket       loans, interest, write-offs (the
                                           passive financial system)

The markets are spaces of EcoSimpy that act in the phases of the period
(spaces/phases.py). Their observed variables (spaces_init in
scenarios.json, observed true) are written by the observers at the end of
each period.
"""

import numpy as np
from EcoSimpy import Space

from agents import equations as eq
from . import phases
from .phases import Periodic


class Market(Periodic, Space):
    """Market (abstract): a space that acts in the phases of the period"""

    def __init__(self, model, name):
        super().__init__(model, name)
        self.period = 0

    def start_run(self, now):
        """Start of a run (called by the first agent): the state of the
        market is reset and its phases are scheduled"""
        self.period = int(now)
        self.new_run()
        self.schedule_phases(now)

    def new_run(self):
        """Implemented by subclass"""

    def parameter(self, name, default=None):
        scenario = getattr(self.simulation, "active_scenario", None)
        return getattr(scenario, name, default)

    @property
    def accounts(self):
        return self.simulation.spaces.get("National_Accounts")

    def agents_of(self, agent_type):
        return [agent for agent in self.agents.values() if agent.type == agent_type]

    def government(self):
        governments = self.simulation.agents_by_type.get("Government", {})
        return next(iter(governments.values()), None)

    @property
    def random(self):
        return self.simulation.random


#################################
### Labor market (2.5)
#################################

class LaborMarket(Market):
    """Labor market: not Walrasian. The aggregate labor demand L^D is the
    sum of the demands of the two industries, the supply L^S is exogenous;
    employment is L = min(L^D, L^S) and the firms are rationed in
    proportion to their demand. The wage follows (14)."""

    PHASES = [
        (phases.OPEN, "set_wage"),
        (phases.LABOR_MARKET, "clear"),
        (phases.STATISTICS, "statistics"),
    ]

    def new_run(self):
        self.demand = {}
        self.w = float(self.parameter("w0", 1.0))
        self.w_u = eq.unemployment_benefit(self.parameter("phi", 0.4), self.w)
        self.LS = float(self.parameter("LS"))
        self.AB_history = []
        self.cpi_history = []
        self.U_history = []
        self.LD = self.L = 0.0
        self.LD_cg = self.LD_kg = 0.0
        self.U = 0.0
        self.rationing = 1.0
        self.wage_bill = 0.0
        self.dole_bill = 0.0
        self.AB = 0.0

    def set_wage(self):
        """(14) w(t) = w(t-1)(1 + psi1 dAB/AB + psi2 dcpi/cpi + psi3 dU/U),
        with the variations of the last period; w^u = phi w"""
        self.demand = {}
        if len(self.AB_history) >= 2:
            d_ab = eq.growth_rate(self.AB_history[-1], self.AB_history[-2])
            d_cpi = (eq.growth_rate(self.cpi_history[-1], self.cpi_history[-2])
                     if len(self.cpi_history) >= 2 else 0.0)
            d_u = (eq.growth_rate(self.U_history[-1], self.U_history[-2])
                   if len(self.U_history) >= 2 and self.U_history[-2] > 0 else 0.0)
            self.w = eq.wage(self.w, d_ab, d_cpi, d_u, self.parameter("psi1"),
                             self.parameter("psi2"), self.parameter("psi3"))
        self.w_u = eq.unemployment_benefit(self.parameter("phi"), self.w)

    def set_demand(self, firm, labor_demand):
        self.demand[firm.name] = (firm, max(labor_demand, 0.0))

    def clear(self):
        """Employment, wages and unemployment benefits"""
        accounts = self.accounts
        self.LD_cg = sum(ld for firm, ld in self.demand.values() if firm.type == "CGFirm")
        self.LD_kg = sum(ld for firm, ld in self.demand.values() if firm.type == "KGFirm")
        self.LD = self.LD_cg + self.LD_kg
        self.L = eq.employment(self.LD, self.LS)
        self.rationing = self.L / self.LD if self.LD > 0 else 1.0

        # firms: proportional rationing; they pay the wages
        self.wage_bill = 0.0
        for firm, labor_demand in self.demand.values():
            wages = firm.hire(labor_demand * self.rationing, self.w)
            if wages > 0:
                firm.withdraw(wages)
                if accounts is not None:
                    accounts.transfer("wages", firm, "hh", wages)
            self.wage_bill += wages

        # households: groups of workers hired in random order
        households = self.agents_of("Household")
        self.random.shuffle(households)
        remaining = self.L
        for household in households:
            employed = min(household.labor_capacity, max(remaining, 0.0))
            remaining -= employed
            household.work(employed, self.w, self.w_u)
        self.dole_bill = self.w_u * (self.LS - self.L)
        government = self.government()
        if government is not None and self.dole_bill > 0:
            government.withdraw(self.dole_bill)
            if accounts is not None:
                accounts.transfer("dole", government, "hh", self.dole_bill)
        self.U = 1.0 - self.L / self.LS if self.LS > 0 else 0.0

    def statistics(self):
        """Average labor productivity AB (consumption-good industry: output
        per worker) and the histories used by the wage equation"""
        cg_firms = [firm for firm, _ in self.demand.values() if firm.type == "CGFirm"]
        output = sum(firm.Q for firm in cg_firms)
        labor = sum(firm.labor for firm in cg_firms)
        if labor > 0 and output > 0:
            self.AB = output / labor
        elif self.AB_history:
            self.AB = self.AB_history[-1]
        self.AB_history = (self.AB_history + [self.AB])[-3:]
        cpi = getattr(self.simulation.spaces.get("Consumption_Market"), "cpi", None)
        if cpi:
            self.cpi_history = (self.cpi_history + [cpi])[-3:]
        self.U_history = (self.U_history + [self.U])[-3:]
        self.employment_rate = 1.0 - self.U


#################################
### Capital-good market (2.2-2.3)
#################################

class CapitalMarket(Market):
    """Market for machines. The KG firms send brochures (machine
    productivity A_i and price p_i) to their historical clients and to a
    random sample of new potential clients (imperfect information); the CG
    firms order from the supplier with the lowest p_i + b c(A_i); the
    machines are produced in the period and delivered (and paid) at its
    end. Also the entry of new KG firms (section 2.4)."""

    PHASES = [
        (phases.OPEN, "open"),
        (phases.ORDERS, "dispatch_orders"),
        (phases.DELIVERY, "deliver"),
        (phases.ENTRY, "entry"),
        (phases.STATISTICS, "statistics"),
    ]

    def new_run(self):
        self.brochures = {}
        self.current_brochure = {}
        self.orders = []
        self.initial_clients_done = False
        self.n_exits = 0
        self.reset_statistics()

    def reset_statistics(self):
        self.orders_units = 0.0
        self.delivered_units = 0.0
        self.investment_value = 0.0
        self.avg_price = 0.0

    def kg_firms(self):
        return self.agents_of("KGFirm")

    def cg_firms(self):
        return self.agents_of("CGFirm")

    def open(self):
        """New period. In the first period each CG firm is the client of a
        KG firm chosen at random"""
        self.brochures = {}
        self.current_brochure = {}
        self.orders = []
        self.reset_statistics()
        if not self.initial_clients_done:
            self.initial_clients_done = True
            suppliers = self.kg_firms()
            for cg in self.cg_firms():
                self.set_supplier(cg, self.random.choice(suppliers))

    #################################
    ### Brochures and clients
    #################################

    def advertise(self, kg, brochure):
        """Brochures to the historical clients HC_i and to NC_i = gamma HC_i
        new potential clients, chosen at random"""
        self.current_brochure[kg.name] = brochure
        cg_firms = {cg.name: cg for cg in self.cg_firms()}
        clients = [name for name in kg.clients if name in cg_firms]
        others = [name for name in cg_firms if name not in kg.clients]
        n_new = min(len(others), eq.new_customers(self.parameter("gamma"), len(clients)))
        new = self.random.sample(others, n_new) if n_new > 0 else []
        for name in clients + new:
            self.brochures.setdefault(name, []).append(brochure)

    def brochures_for(self, cg):
        return self.brochures.get(cg.name, [])

    def brochure_of(self, kg):
        return self.current_brochure.get(kg.name)

    def set_supplier(self, cg, kg):
        """cg becomes a client of kg (and stops being a client of its
        former supplier)"""
        if cg.supplier is not None and cg.supplier is not kg:
            cg.supplier.clients.discard(cg.name)
        kg.clients.add(cg.name)
        cg.supplier = kg
        brochure = self.current_brochure.get(kg.name)
        if brochure is not None:
            cg.supplier_A, cg.supplier_p = brochure.A, brochure.price
        else:
            cg.supplier_A, cg.supplier_p = kg.A, kg.p

    def technologies(self, exclude=None):
        """Technologies (A, B) of the KG firms (imitation)"""
        return [(kg.A, kg.B) for kg in self.kg_firms() if kg is not exclude]

    def frontier(self):
        """A^max(t), B^max(t): the best technologies available"""
        firms = self.kg_firms()
        return max(kg.A for kg in firms), max(kg.B for kg in firms)

    #################################
    ### Orders and delivery
    #################################

    def place_order(self, order):
        self.orders.append(order)

    def dispatch_orders(self):
        for order in self.orders:
            if order.units > 0:
                order.supplier.receive_order(order)
        self.orders_units = sum(order.units for order in self.orders)

    def deliver(self):
        """The machines produced are delivered and paid (used from t + 1)"""
        for order in self.orders:
            units = order.units * order.supplier.delivery_ratio if order.units > 0 else 0.0
            order.buyer.receive_machines(order, units)
            self.delivered_units += units
            self.investment_value += units * order.price
        if self.delivered_units > 0:
            self.avg_price = self.investment_value / self.delivered_units
        total_sales = sum(kg.S for kg in self.kg_firms())
        for kg in self.kg_firms():
            kg.market_share = kg.S / total_sales if total_sales > 0 else 0.0

    #################################
    ### Entry of KG firms (2.4)
    #################################

    def entry(self):
        """KG firms that exit are replaced: technology A^max(1 + x),
        B^max(1 + x), x from Beta(alpha_2, beta_2) on [x_low, x_high];
        liquid assets: average of the incumbents times U(phi_3, phi_4)"""
        firms = self.kg_firms()
        exiting = [kg for kg in firms if kg.exiting]
        self.n_exits = len(exiting)
        if not exiting:
            return
        incumbents = [kg for kg in firms if not kg.exiting] or firms
        A_max, B_max = self.frontier()
        avg_nw = float(np.mean([max(kg.deposits, 0.0) for kg in incumbents]))
        cg_names = [cg.name for cg in self.cg_firms()]
        n_clients = max(1, int(round(len(cg_names) / max(1, len(firms)))))
        rng = self.simulation.random
        np_rng = np.random.default_rng(rng.getrandbits(64))
        a2, b2 = self.parameter("alpha2"), self.parameter("beta2")
        low, high = self.parameter("x_low"), self.parameter("x_high")
        for kg in exiting:
            # the former clients look for another supplier
            for cg in self.cg_firms():
                if cg.supplier is kg:
                    cg.supplier = None
            A = A_max * (1.0 + eq.beta_shock(np_rng, a2, b2, low, high))
            B = B_max * (1.0 + eq.beta_shock(np_rng, a2, b2, low, high))
            nw = avg_nw * rng.uniform(self.parameter("phi3"), self.parameter("phi4"))
            clients = rng.sample(cg_names, min(n_clients, len(cg_names)))
            kg.enter(A, B, nw, clients)

    def statistics(self):
        firms = self.kg_firms()
        self.A_max, self.B_max = self.frontier()
        sales = np.array([kg.S for kg in firms])
        total = sales.sum()
        if total > 0:
            self.A_avg = float(np.dot(sales, [kg.A for kg in firms]) / total)
            self.B_avg = float(np.dot(sales, [kg.B for kg in firms]) / total)
            self.hhi = float(((sales / total) ** 2).sum())
        else:
            self.A_avg = float(np.mean([kg.A for kg in firms]))
            self.B_avg = float(np.mean([kg.B for kg in firms]))
            self.hhi = 0.0
        self.innovators = sum(kg.innovated for kg in firms)
        self.imitators = sum(kg.imitated for kg in firms)
        self.rd_total = sum(kg.RD for kg in firms)


#################################
### Consumption-good market (2.3)
#################################

class ConsumptionMarket(Market):
    """Imperfectly competitive market for the consumption good.

    The competitiveness of each firm (12) depends on its price and on its
    unfilled demand of the last period; the market shares follow the
    quasi-replicator dynamics (13). The consumption budget C of the
    households (15) is split among the firms according to their market
    shares: the demand of firm j is D_j = C f_j / p_j, its sales are
    min(D_j, output + inventories). The money not spent (unfilled demand)
    stays with the households. The government may also buy consumption
    goods (autonomous public spending G, g_gov > 0): its budget is added to
    the households' and rationed in the same proportion. Also the entry of
    new CG firms (2.4)."""

    PHASES = [
        (phases.OPEN, "open"),
        (phases.CONSUMPTION, "match"),
        (phases.ENTRY, "entry"),
        (phases.STATISTICS, "statistics"),
    ]

    def new_run(self):
        self.offers = {}
        self.budgets = {}
        self.cpi = None
        self.cpi_prev = None
        self.n_exits = 0
        self.reset_statistics()

    def reset_statistics(self):
        self.C_budget = 0.0
        self.C_value = 0.0
        self.C_real = 0.0
        self.G_value = 0.0
        self.G_real = 0.0
        self.sales_value = 0.0
        self.sales_real = 0.0
        self.D_total = 0.0
        self.unfilled_demand = 0.0
        self.E_avg = 0.0

    def cg_firms(self):
        return self.agents_of("CGFirm")

    def open(self):
        self.offers = {}
        self.budgets = {}
        self.reset_statistics()

    def set_offer(self, firm):
        self.offers[firm.name] = firm

    def set_budget(self, household, budget):
        self.budgets[household.name] = (household, budget)

    def match(self):
        """Competitiveness (12), market shares (13), demand and sales"""
        firms = sorted(self.offers.values(), key=lambda firm: firm.name)
        if not firms:
            return
        shares_prev = np.array([firm.f for firm in firms])
        shares_prev = shares_prev / shares_prev.sum()
        prices = np.array([firm.p for firm in firms])
        avg_price = float(np.dot(shares_prev, prices))
        E = np.array([eq.competitiveness(firm.p, avg_price, firm.l,
                                         self.parameter("omega1"), self.parameter("omega2"))
                      for firm in firms])
        self.E_avg = eq.average_competitiveness(E, shares_prev)
        shares = eq.replicator(shares_prev, E, self.E_avg, self.parameter("chi"))

        self.C_budget = sum(budget for _, budget in self.budgets.values())
        demand = self.C_budget * shares / prices
        available = np.array([firm.available for firm in firms])
        sales = np.minimum(demand, available)
        revenue = prices * sales
        self.sales_value = float(revenue.sum())
        self.sales_real = float(sales.sum())
        self.D_total = float(demand.sum())
        self.unfilled_demand = float((demand - sales).sum())

        # payments: each buyer (households, government) pays the same share
        # of its budget; the real purchases are split in the same proportion
        spent_ratio = self.sales_value / self.C_budget if self.C_budget > 0 else 0.0
        G_budget = 0.0
        for buyer, budget in self.budgets.values():
            buyer.spent(budget * spent_ratio)
            if buyer.type == "Government":
                G_budget += budget
        gov_share = G_budget / self.C_budget if self.C_budget > 0 else 0.0
        self.G_value = self.sales_value * gov_share
        self.G_real = self.sales_real * gov_share
        self.C_value = self.sales_value - self.G_value
        self.C_real = self.sales_real - self.G_real
        for firm, d, s, value, share in zip(firms, demand, sales, revenue, shares):
            firm.receive(float(value))
            firm.sell(float(d), float(s), float(share))
        if self.accounts is not None:
            if self.C_value > 0:
                self.accounts.transfer("consumption", "hh", "cg", self.C_value)
            if self.G_value > 0:
                self.accounts.transfer("gov_spending", "gov", "cg", self.G_value)

        # consumer price index: prices weighted by the market shares
        self.cpi_prev = self.cpi
        self.cpi = float(np.dot(shares, prices))

    #################################
    ### Entry of CG firms (2.4)
    #################################

    def entry(self):
        """CG firms that exit are replaced. Capital: average of the
        incumbents times U(phi_1, phi_2), machines of the newest vintage
        (best brochure of a sample of KG firms); liquid assets: average of
        the incumbents times U(phi_3, phi_4); mark-up: average of the
        incumbents; market share: 1 / F_2 (the shares are normalized)"""
        firms = self.cg_firms()
        exiting = [cg for cg in firms if cg.exiting]
        self.n_exits = len(exiting)
        if exiting:
            incumbents = [cg for cg in firms if not cg.exiting] or firms
            avg_K = float(np.mean([cg.capital.capacity() for cg in incumbents]))
            avg_nw = float(np.mean([max(cg.deposits, 0.0) for cg in incumbents]))
            avg_mu = float(np.mean([cg.mu for cg in incumbents]))
            avg_S = float(np.mean([cg.S_prev for cg in incumbents]))
            avg_D = float(np.mean([cg.D for cg in incumbents]))
            capital_market = self.simulation.spaces["Capital_Market"]
            labor_market = self.simulation.spaces["Labor_Market"]
            w, b = labor_market.w, self.parameter("b")
            suppliers = capital_market.kg_firms()
            rng = self.random
            n_sample = max(1, int(round(self.parameter("gamma") * len(suppliers) / 2)))
            for cg in exiting:
                sample = rng.sample(suppliers, min(n_sample, len(suppliers)))
                best = min(sample, key=lambda kg: eq.supplier_choice_cost(kg.p, w, kg.A, b))
                size = rng.uniform(self.parameter("phi1"), self.parameter("phi2"))
                K = avg_K * size
                nw = avg_nw * rng.uniform(self.parameter("phi3"), self.parameter("phi4"))
                if cg.supplier is not None:
                    cg.supplier.clients.discard(cg.name)
                    cg.supplier = None
                cg.enter(K, best.A, best.p, None, nw, avg_mu, 1.0 / len(firms),
                         avg_D * size, avg_S * size)
                capital_market.set_supplier(cg, best)
        total = sum(cg.f for cg in firms)
        if total > 0:
            for cg in firms:
                cg.f /= total

    def statistics(self):
        firms = self.cg_firms()
        shares = np.array([cg.f for cg in firms])
        self.hhi = float((shares ** 2).sum())
        self.avg_markup = float(np.dot(shares, [cg.mu for cg in firms]))
        self.avg_price = self.cpi or 0.0
        self.inflation = (self.cpi / self.cpi_prev - 1.0) if self.cpi and self.cpi_prev else 0.0


#################################
### Credit market: the passive financial system
#################################

class CreditMarket(Market):
    """Financial system (not an agent in the paper: the financial market
    "appears as a constraint"). It keeps the loans of the firms (Deb), lends
    when their liquid assets are not enough, charges the interest rate r,
    writes off the loans of the firms that exit and transfers its profits to
    the government, so that its net worth is zero: loans = deposits of
    households and firms + account of the government."""

    PHASES = [
        (phases.OPEN - 1, "setup"),
        (phases.STATISTICS, "transfer_profits"),
        (phases.MACRO, "statistics"),
    ]

    def new_run(self):
        self.income = 0.0
        self.new_loans = 0.0
        self.repayments = 0.0
        self.interest = 0.0
        self.writeoffs = 0.0
        self.started = False

    def firms(self):
        return [agent for agent in self.agents.values()
                if agent.type in ("CGFirm", "KGFirm")]

    def setup(self):
        """First period: the government account is set so that the
        financial system starts with zero net worth (the initial deposits
        are the counterpart of initial public debt and loans)"""
        self.new_loans = self.repayments = self.interest = self.writeoffs = 0.0
        if self.started:
            return
        self.started = True
        government = self.government()
        if government is not None:
            government.deposits = self.loans() - self.private_deposits()

    def loans(self):
        return sum(firm.Deb for firm in self.firms())

    def private_deposits(self):
        return sum(agent.deposits for agent in self.agents.values()
                   if agent.type in ("CGFirm", "KGFirm", "Household"))

    def lend(self, firm, amount):
        firm.Deb += amount
        firm.deposits += amount
        self.new_loans += amount

    def repay(self, firm, amount):
        firm.Deb -= amount
        firm.deposits -= amount
        self.repayments += amount

    def collect_interest(self, firm, amount):
        firm.withdraw(amount)
        self.income += amount
        self.interest += amount
        if self.accounts is not None:
            self.accounts.transfer("loan_interest", firm, "fin", amount)

    def write_off(self, firm):
        """The loans of a firm that exits are written off (a loss of the
        financial system, a capital transfer to the firm)"""
        amount = firm.Deb
        firm.Deb = 0.0
        self.income -= amount
        self.writeoffs += amount
        if self.accounts is not None:
            self.accounts.transfer("writeoff", "fin", firm, amount, receiver_account="KA")

    def transfer_profits(self):
        """Profits (interest - loans written off) go to the government"""
        government = self.government()
        if government is not None and self.income != 0:
            government.deposits += self.income
            if self.accounts is not None:
                self.accounts.transfer("fin_profits", "fin", government, self.income)
        self.income = 0.0

    def statistics(self):
        government = self.government()
        self.total_loans = self.loans()
        self.total_deposits = self.private_deposits()
        self.gov_account = government.deposits if government is not None else 0.0
        # net worth of the financial system: must be zero
        self.fin_net_worth = (self.total_loans - self.total_deposits - self.gov_account
                              - self.income)
