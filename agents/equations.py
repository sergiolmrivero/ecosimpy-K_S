# -*- coding: utf-8 -*-
"""Behavioral equations of the "Schumpeter meeting Keynes" (K+S) model

Dosi, G., Fagiolo, G. and Roventini, A. (2010). Schumpeter meeting Keynes:
A policy-friendly model of endogenous growth and business cycles. Journal of
Economic Dynamics and Control, 34, 1748-1767.

The functions are pure (no state): the agents and markets call them with
their variables. The numbers in brackets are the equation numbers of the
paper (and of papers/Dosi_Fagiolo_Roventini_model.tex).

Interpretations of the paper (documented in README.md, "Implementation
choices"):
    - R&D (3) is in money; the search effort in (4)-(5) is measured in
      researchers (RD / w), since "R&D expenditures are employed to hire
      researchers paying the market wage w(t)";
    - the competitiveness (12) uses the price relative to the average price
      and the unfilled demand as a share of the demand, and the replicator
      (13) divides by |E|, so that more competitive firms gain share (E < 0);
    - the wage equation (14) is multiplicative: w(t) = w(t-1)(1 + ...)
      (the "+" in the printed paper is a typo).
"""

import math

import numpy as np


#################################
### Capital-good industry (2.2)
#################################

def kg_unit_cost(w, B):
    """(1) c_i(t) = w(t) / B_i: unit cost of a machine"""
    return w / B


def kg_price(c, m1):
    """(2) p_i(t) = (1 + mu_1) c_i(t): fixed mark-up price of a machine"""
    return (1.0 + m1) * c


def machine_unit_cost(w, A):
    """c(A_i, t) = w(t) / A_i: unit labor cost of production of the
    consumption good with a machine of productivity A_i"""
    return w / A


def rd_expenditure(nu, sales_prev):
    """(3) RD_i(t) = nu S_i(t-1)"""
    return nu * max(sales_prev, 0.0)


def rd_split(rd, xi):
    """IN_i(t) = xi RD_i(t), IM_i(t) = (1 - xi) RD_i(t)"""
    return xi * rd, (1.0 - xi) * rd


def access_probability(zeta, effort):
    """(4)-(5) theta(t) = 1 - exp(-zeta IN(t)) (or IM(t)), effort in
    researchers"""
    return 1.0 - math.exp(-zeta * max(effort, 0.0))


def beta_shock(rng, alpha, beta, low, high):
    """A draw x from Beta(alpha, beta) rescaled to the support [low, high]"""
    return low + (high - low) * rng.beta(alpha, beta)


def innovation(rng, A, B, alpha, beta, low, high):
    """A^in = A (1 + x^A), B^in = B (1 + x^B): x^A, x^B independent draws
    of Beta(alpha_1, beta_1) on [x_low, x_high]"""
    return (A * (1.0 + beta_shock(rng, alpha, beta, low, high)),
            B * (1.0 + beta_shock(rng, alpha, beta, low, high)))


def imitation_weights(A, B, others):
    """Imitation: the probability of imitating each competitor is
    proportional to the inverse of the Euclidean technological distance
    between (A, B) and the competitor's (A_k, B_k)"""
    weights = []
    for A_k, B_k in others:
        distance = math.hypot(A - A_k, B - B_k)
        weights.append(1.0 / max(distance, 1e-9))
    total = sum(weights)
    return [weight / total for weight in weights] if total > 0 else []


def technology_cost(w, A, B, m1, b):
    """(6) p^h(t) + b c(A^h, t): price of the machine plus b periods of
    unit cost of production with it"""
    return kg_price(kg_unit_cost(w, B), m1) + b * machine_unit_cost(w, A)


def best_technology(w, candidates, m1, b):
    """(6) min_h [p^h(t) + b c(A^h, t)], h = tau, in, im: the candidate
    (A, B) with the best tradeoff between price and efficiency"""
    return min(candidates, key=lambda tech: technology_cost(w, tech[0], tech[1], m1, b))


def new_customers(gamma, historical_clients):
    """NC_i(t) = gamma HC_i(t) (at least one new potential customer)"""
    return max(1, int(round(gamma * historical_clients)))


#################################
### Consumption-good industry (2.3)
#################################

def expected_demand(demand_history):
    """(7) D^e_j(t) = f(D_j(t-1), ..., D_j(t-h)); footnote 11: D^e = D(t-1)"""
    return demand_history[-1] if demand_history else 0.0


def desired_inventories(iota, expected):
    """N^d_j(t) = iota D^e_j(t)"""
    return iota * expected


def desired_production(expected, inventories_desired, inventories_prev):
    """(8) Q^d_j(t) = D^e_j(t) + N^d_j(t) - N_j(t-1)"""
    return max(0.0, expected + inventories_desired - inventories_prev)


def desired_capital(desired_output, u_desired):
    """K^d_j(t): the capital stock needed to produce Q^d at the desired
    capacity utilization (implementation choice, see README)"""
    return desired_output / u_desired


def expansion_investment(K_desired, K, growth_cap):
    """(9) EI^d_j(t) = K^d_j(t) - K_j(t), not above growth_cap K_j(t)
    (footnote 12: maximum growth rate of the capital stock)"""
    return max(0.0, min(K_desired - K, growth_cap * K))


def is_replaced(price_new, cost_old, cost_new, b):
    """(10) A_i in RS_j(t) if p*(t) / (c(A_i, t) - c*(t)) <= b"""
    saving = cost_old - cost_new
    return saving > 0 and price_new / saving <= b


def supplier_choice_cost(price, w, A, b):
    """Section 2.3: CG firms choose the machine with the lowest
    p_i(t) + b c(A_i, t)"""
    return price + b * machine_unit_cost(w, A)


def markup(mu_prev, share_prev, share_prev2, upsilon):
    """(11') mu_j(t) = mu_j(t-1) (1 + upsilon (f_j(t-1) - f_j(t-2)) / f_j(t-2))"""
    if share_prev2 <= 0:
        return mu_prev
    return max(0.0, mu_prev * (1.0 + upsilon * (share_prev - share_prev2) / share_prev2))


def cg_price(mu, unit_cost):
    """(11) p_j(t) = (1 + mu_j(t)) c_j(t)"""
    return (1.0 + mu) * unit_cost


def competitiveness(price, avg_price, unfilled, omega1, omega2):
    """(12) E_j(t) = -omega_1 p_j(t) - omega_2 l_j(t), with the price
    relative to the average price and the unfilled demand l_j as a share of
    the demand of the last period"""
    relative_price = price / avg_price if avg_price > 0 else 1.0
    return -omega1 * relative_price - omega2 * unfilled


def average_competitiveness(E, shares_prev):
    """E(t) = sum_j E_j(t) f_j(t-1)"""
    return float(np.dot(E, shares_prev))


def replicator(shares_prev, E, E_avg, chi):
    """(13) f_j(t) = f_j(t-1) (1 + chi (E_j(t) - E(t)) / |E(t)|).
    Negative shares are set to zero (the firm exits) and the shares are
    normalized to sum one (footnote 19, "quasi-replicator")"""
    shares_prev = np.asarray(shares_prev, dtype=float)
    E = np.asarray(E, dtype=float)
    if E_avg == 0:
        shares = shares_prev.copy()
    else:
        shares = shares_prev * (1.0 + chi * (E - E_avg) / abs(E_avg))
    shares = np.clip(shares, 0.0, None)
    total = shares.sum()
    return shares / total if total > 0 else np.full(len(shares), 1.0 / max(len(shares), 1))


def cg_profits(sales_value, wage_bill, interest_rate, debt):
    """Pi_j(t) = S_j(t) - c_j(t) Q_j(t) - r Deb_j(t), S_j = p_j D_j
    (c_j Q_j is the wage bill of production)"""
    return sales_value - wage_bill - interest_rate * debt


def liquid_assets(nw_prev, profits, internal_investment):
    """NW_j(t) = NW_j(t-1) + Pi_j(t) - cI_j(t)"""
    return nw_prev + profits - internal_investment


#################################
### Labor market, consumption and public sector (2.5-2.6)
#################################

def employment(labor_demand, labor_supply):
    """L(t) = min(L^D(t), L^S)"""
    return min(labor_demand, labor_supply)


def growth_rate(current, previous):
    return (current - previous) / previous if previous else 0.0


def wage(w_prev, d_productivity, d_cpi, d_unemployment, psi1, psi2, psi3):
    """(14) w(t) = w(t-1) (1 + psi_1 dAB/AB + psi_2 dcpi/cpi + psi_3 dU/U)"""
    return w_prev * (1.0 + psi1 * d_productivity + psi2 * d_cpi + psi3 * d_unemployment)


def unemployment_benefit(phi, w):
    """w^u(t) = phi w(t)"""
    return phi * w


def consumption(w, labor_demand, w_u, labor_supply):
    """(15) C(t) = w(t) L^D(t) + w^u(t) (L^S - L^D(t)) (with employment
    L = min(L^D, L^S) in place of L^D)"""
    employed = min(labor_demand, labor_supply)
    return w * employed + w_u * (labor_supply - employed)


def profit_tax(tax_rate, profits):
    """Taxes on profits: tr Pi (positive profits only)"""
    return tax_rate * max(profits, 0.0)
