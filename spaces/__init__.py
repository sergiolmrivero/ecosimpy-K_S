# -*- coding: utf-8 -*-
"""Spaces (markets and accounts) of the K+S model"""

from .market import Market, LaborMarket, CapitalMarket, ConsumptionMarket, CreditMarket
from .accounts import NationalAccounts, MacroEconomy

__all__ = ["Market", "LaborMarket", "CapitalMarket", "ConsumptionMarket", "CreditMarket",
           "NationalAccounts", "MacroEconomy"]
