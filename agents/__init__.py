# -*- coding: utf-8 -*-
"""Agents of the K+S model (Dosi, Fagiolo and Roventini, 2010)"""

import datetime

from .agents import EconomicAgent
from .firm import Firm
from .kgfirm import KGFirm
from .cgfirm import CGFirm
from .household import Household
from .government import Government

__title__ = 'ks_model'
__version__ = '0.1.0'
__license__ = 'GPL-3.0'
__copyright__ = 'Copyright %s Ecos_p Team' % datetime.date.today().year

__all__ = ["EconomicAgent", "Firm", "KGFirm", "CGFirm", "Household", "Government"]
