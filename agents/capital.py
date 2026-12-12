# -*- coding: utf-8 -*-
"""Machines, brochures and the capital stock of the consumption-good firms

The capital stock of a CG firm is a set of vintages Xi_j(t) (paper,
section 2.3): each vintage has a number of machines (units of productive
capacity: one machine produces one unit of the consumption good per
period), the labor productivity A of the machine, the period it was
delivered, the supplier and the price paid (historical cost, used to value
the stock in the balance sheet).
"""

from dataclasses import dataclass, field


@dataclass
class Brochure:
    """Description of a machine sent by a KG firm (section 2.2)"""
    supplier: object
    A: float
    price: float


@dataclass
class Order:
    """Order of machines of a CG firm to a KG firm. replace is the list of
    (vintage, units) to scrap when the machines are delivered"""
    buyer: object
    supplier: object
    units: float
    A: float
    price: float
    expansion: float = 0.0
    replace: list = field(default_factory=list)


@dataclass(eq=False)
class Vintage:
    units: float
    A: float
    birth: int
    price: float
    supplier: str = ""


class CapitalStock:
    """The vintages of machines of a firm"""

    def __init__(self):
        self.vintages = []

    def add(self, units, A, birth, price, supplier=""):
        if units > 0:
            self.vintages.append(Vintage(units, A, birth, price, supplier))

    def capacity(self):
        """K_j(t): number of machines (maximum output per period)"""
        return sum(v.units for v in self.vintages)

    def average_productivity(self):
        """pi_j(t): average labor productivity of the machines"""
        K = self.capacity()
        if K <= 0:
            return 0.0
        return sum(v.units * v.A for v in self.vintages) / K

    def book_value(self):
        """Value of the machines at historical cost"""
        return sum(v.units * v.price for v in self.vintages)

    def aging_out(self, period, max_age):
        """Machines that reach the scrapping age eta at the end of the period
        (a machine delivered in t is used from t + 1 to t + eta)"""
        return sum(v.units for v in self.vintages if period - v.birth >= max_age)

    def scrap_old(self, period, max_age):
        """Scraps the machines older than eta (footnote 14). Returns
        (units, value) scrapped"""
        old = [v for v in self.vintages if period - v.birth >= max_age]
        self.vintages = [v for v in self.vintages if period - v.birth < max_age]
        return sum(v.units for v in old), sum(v.units * v.price for v in old)

    def scrap(self, vintage, units):
        """Scraps units of a vintage (replacement investment, eq. 10).
        Returns (units, value) scrapped"""
        if not any(v is vintage for v in self.vintages):
            return 0.0, 0.0
        units = min(units, vintage.units)
        vintage.units -= units
        if vintage.units <= 1e-12:
            self.vintages = [v for v in self.vintages if v is not vintage]
        return units, units * vintage.price

    def clear(self):
        self.vintages = []
