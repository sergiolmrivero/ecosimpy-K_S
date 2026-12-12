# -*- coding: utf-8 -*-
"""Consumption-good firm (paper, section 2.3)

The firm produces a homogeneous good with machines (one unit of output per
machine and period) and labor (1 / A workers per unit with a machine of
productivity A). In each period it

    PLAN        forms its expected demand (7), its desired production and
                inventories (8), its desired capital stock and expansion
                investment (9), the machines to replace (10, and the machines
                older than eta); it chooses the supplier with the lowest
                p_i + b c(A_i) among the brochures received, finances
                production first, then expansion, then replacement
                (footnote 16) with its liquid assets and loans (Deb <=
                Lambda S(t-1)); it sets its mark-up (11') and price (11) and
                sends its order to the KG market;
    LABOR_DEMAND  labor demand Q^d / pi (pi: average productivity);
    PRODUCTION  produces with the labor hired and offers its output and
                inventories in the CG market;
    CONSUMPTION sells (CG market: market shares (12)-(13) and demand);
    DELIVERY    receives and pays the machines ordered (they are used from
                the next period) and scraps the machines replaced;
    ACCOUNTING  profits Pi = S - c Q - r Deb, taxes, debt and liquid assets;
    EXIT        exits if insolvent or with near zero market share (2.4).

The initial values come from scenarios.json (agents_init: CGFirm).
"""

from . import equations as eq
from .capital import CapitalStock, Order
from .firm import Firm
from spaces import phases


class CGFirm(Firm):
    """Consumption-good firm"""

    PHASES = [
        (phases.PLAN, "plan"),
        (phases.LABOR_DEMAND, "demand_labor"),
        (phases.PRODUCTION, "produce"),
        (phases.ACCOUNTING, "accounting"),
        (phases.EXIT, "check_exit"),
        (phases.MACRO, "update_observed_vars"),
    ]

    def __init__(self, simulation, scenario, agent_number, agent_def):
        super().__init__(simulation, scenario, agent_number, agent_def)
        self.capital = CapitalStock()
        self.supplier = None

    @property
    def capital_market(self):
        return self.spaces.get("Capital_Market")

    @property
    def consumption_market(self):
        return self.spaces.get("Consumption_Market")

    @property
    def labor_market(self):
        return self.spaces.get("Labor_Market")

    #################################
    ### Initial state
    #################################

    def initialize(self):
        """Initial values from scenarios.json: capital K0 (machines of
        productivity A0, of ages 1 ... eta), demand D0, inventories
        iota D0, liquid assets NW0, mark-up mu0 and market share f0"""
        self.reset_finance()
        self.profits = self.taxes = self.interest = 0.0
        self.reset_period()
        eta = int(self.parameter("eta", 20))
        self.capital = CapitalStock()
        for age in range(1, eta + 1):
            self.capital.add(float(self.K0) / eta, float(self.A0), -age,
                             float(self.machine_price0))
        self.supplier = None
        self.deposits = float(self.NW0)
        self.demand_history = [float(self.D0)]
        self.N = self.parameter("iota", 0.1) * float(self.D0)
        self.mu = float(self.mu0)
        self.f = float(self.f0)
        self.f_prev = float(self.f0)
        self.l = 0.0
        self.pi = self.capital.average_productivity()
        w = float(self.parameter("w0", 1.0))
        self.c = eq.machine_unit_cost(w, self.pi)
        self.p = eq.cg_price(self.mu, self.c)
        self.S_prev = self.p * float(self.D0)
        self.update_observed_vars()

    def reset_period(self):
        self.De = 0.0
        self.Qd = 0.0
        self.Q = 0.0
        self.LD = 0.0
        self.labor = 0.0
        self.wage_bill = 0.0
        self.Kd = 0.0
        self.EI = 0.0
        self.RI = 0.0
        self.I_units = 0.0
        self.I_delivered = 0.0
        self.I_value = 0.0
        self.scrapped = 0.0
        self.D = 0.0
        self.sales = 0.0
        self.S = 0.0
        self.N_start = getattr(self, "N", 0.0)
        self.available = 0.0
        self.production_rationed = 0

    #################################
    ### Plan: production, investment, price (7)-(11)
    #################################

    def plan(self):
        self.reset_period()
        self.debt_start = self.Deb
        w = self.labor_market.w
        t = self.period
        iota = self.parameter("iota")
        b = self.parameter("b")
        eta = int(self.parameter("eta"))

        # expectations and desired production (7)-(8)
        self.De = eq.expected_demand(self.demand_history)
        Nd = eq.desired_inventories(iota, self.De)
        Qd = eq.desired_production(self.De, Nd, self.N)
        K = self.capital.capacity()
        self.K = K
        self.pi = self.capital.average_productivity()
        self.c = eq.machine_unit_cost(w, self.pi) if self.pi > 0 else 0.0

        # mark-up (11') and price (11)
        self.mu = eq.markup(self.mu, self.f, self.f_prev, self.parameter("upsilon"))
        if self.c > 0:
            self.p = eq.cg_price(self.mu, self.c)

        # supplier: lowest p_i + b c(A_i) among the brochures received
        self.choose_supplier(w, b)

        # desired capital and expansion investment (9)
        self.Kd = eq.desired_capital(Qd, self.parameter("u_desired", 1.0))
        EI = eq.expansion_investment(self.Kd, K, self.parameter("growth_cap", 0.5))

        # replacement (10) and machines older than eta
        RI_age, RI_tech, replace = 0.0, 0.0, []
        if self.supplier is not None:
            A_new, p_new = self.supplier_A, self.supplier_p
            aging = self.capital.aging_out(t, eta)
            K_left = K - aging
            RI_age = aging if self.Kd >= K else min(aging, max(0.0, self.Kd - K_left))
            c_new = eq.machine_unit_cost(w, A_new)
            candidates = sorted((v for v in self.capital.vintages if t - v.birth < eta),
                                key=lambda v: v.A)
            for vintage in candidates:
                if eq.is_replaced(p_new, eq.machine_unit_cost(w, vintage.A), c_new, b):
                    replace.append([vintage, vintage.units])
                    RI_tech += vintage.units
        else:
            EI = 0.0

        # financing: production first, then expansion, then replacement
        Qd = min(Qd, K)
        funds = self.available_funds()
        production_cost = self.c * Qd
        if production_cost > funds:
            Qd = funds / self.c if self.c > 0 else 0.0
            EI = RI_age = RI_tech = 0.0
            replace = []
            self.production_rationed = 1
        else:
            remaining = funds - production_cost
            price = self.supplier_p if self.supplier is not None else 0.0
            if price > 0:
                EI = min(EI, remaining / price)
                remaining -= EI * price
                RI_age = min(RI_age, remaining / price)
                remaining -= RI_age * price
                budget_tech = min(RI_tech, remaining / price)
                RI_tech = 0.0
                kept = []
                for item in replace:
                    units = min(item[1], budget_tech - RI_tech)
                    if units <= 1e-12:
                        break
                    kept.append([item[0], units])
                    RI_tech += units
                replace = kept

        self.Qd = Qd
        self.EI = EI
        self.RI = RI_age + RI_tech
        self.I_units = self.EI + self.RI
        self.LD = Qd / self.pi if self.pi > 0 else 0.0
        if self.supplier is not None:
            self.capital_market.place_order(Order(
                buyer=self, supplier=self.supplier, units=self.I_units,
                A=self.supplier_A, price=self.supplier_p, expansion=self.EI,
                replace=replace))

    def choose_supplier(self, w, b):
        """The machine with the lowest p_i + b c(A_i) among the brochures
        received (and the current supplier's)"""
        brochures = list(self.capital_market.brochures_for(self))
        if self.supplier is not None:
            brochures.append(self.capital_market.brochure_of(self.supplier))
        brochures = [br for br in brochures if br is not None]
        if not brochures:
            return
        best = min(brochures, key=lambda br: eq.supplier_choice_cost(br.price, w, br.A, b))
        self.capital_market.set_supplier(self, best.supplier)
        self.supplier = best.supplier
        self.supplier_A = best.A
        self.supplier_p = best.price

    #################################
    ### Labor, production and sales
    #################################

    def demand_labor(self):
        self.labor_market.set_demand(self, self.LD)

    def hire(self, labor, w):
        """Labor market: the firm hires labor and pays the wages"""
        self.labor = labor
        self.wage_bill = w * labor
        return self.wage_bill

    def produce(self):
        """Q = labor x average productivity; output and inventories are
        offered in the CG market"""
        self.Q = min(self.Qd, self.labor * self.pi) if self.pi > 0 else 0.0
        self.available = self.N + self.Q
        self.consumption_market.set_offer(self)

    def sell(self, demand, sales, share):
        """CG market: demand D_j, sales and the new market share f_j(t)"""
        self.D = demand
        self.sales = sales
        self.S = self.p * sales
        self.l = (demand - sales) / demand if demand > 0 else 0.0
        self.N = self.available - sales
        self.f_prev = self.f
        self.f = share

    #################################
    ### Machines (KG market, DELIVERY)
    #################################

    def receive_machines(self, order, units):
        """Pays and installs the machines delivered (used from t + 1); scraps
        the machines replaced and the machines older than eta"""
        value = units * order.price
        if value > 0:
            self.pay_to(order.supplier, value, "investment", payer_account="KA")
            order.supplier.sold(value)
        self.capital.add(units, order.A, self.period, order.price, order.supplier.name)
        self.I_delivered = units
        self.I_value = value
        ratio = units / order.units if order.units > 0 else 0.0
        for vintage, replace_units in order.replace:
            scrapped, _ = self.capital.scrap(vintage, replace_units * ratio)
            self.scrapped += scrapped

    def scrap_old_machines(self):
        scrapped, _ = self.capital.scrap_old(self.period, int(self.parameter("eta")))
        self.scrapped += scrapped

    #################################
    ### Accounting, exit and entry
    #################################

    def accounting(self):
        """Profits Pi = S - c Q - r Deb, change in inventories (valued at
        unit cost), taxes, debt repayment; liquid assets NW (deposits)"""
        self.scrap_old_machines()
        self.pay_interest()
        self.profits = eq.cg_profits(self.S, self.wage_bill, self.parameter("r"), self.debt_start)
        if self.accounts is not None:
            self.accounts.internal_flow("inventories", self,
                                        self.c * (self.N - self.N_start))
        self.pay_taxes(self.profits)
        self.repay_debt(self.liquidity_buffer())
        self.demand_history = (self.demand_history + [self.D])[-4:]
        self.S_prev = self.S
        self.age += 1

    def check_exit(self):
        """Exit if insolvent or with near zero market share (section 2.4)"""
        grace = self.parameter("entry_grace", 4)
        no_share = self.f < self.parameter("f_min", 1e-4) and self.age >= grace
        self.exiting = bool(self.insolvent or no_share or self.capital.capacity() <= 0)

    def enter(self, K, A, machine_price, supplier, liquid_assets, mu, share, demand, sales_prev):
        """Starts again as an entrant (CG market, ENTRY): capital K of the
        newest vintage A, liquid assets paid by the government"""
        self.liquidate()
        self.start_as_entrant(liquid_assets)
        self.capital = CapitalStock()
        self.capital.add(K, A, self.period, machine_price, supplier.name if supplier else "")
        self.supplier = supplier
        self.demand_history = [demand]
        self.N = 0.0
        self.mu = mu
        self.f = share
        self.f_prev = share
        self.l = 0.0
        self.pi = A
        self.c = eq.machine_unit_cost(self.labor_market.w, A)
        self.p = eq.cg_price(self.mu, self.c)
        self.S_prev = sales_prev

    def update_observed_vars(self):
        self.NW = self.deposits
        self.K = self.capital.capacity()
        self.capital_value = self.capital.book_value()
        self.inventories = self.N
        self.net_liquid_assets = self.deposits - self.Deb
