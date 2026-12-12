# -*- coding: utf-8 -*-
"""Economic agent of the K+S model

The agents are EventAgents of EcoSimpy: at the start of each run
(on_start) they initialize their state from the variables of
scenarios.json (agents_init) and schedule the events of their phases (see
spaces/phases.py). All the money of the agent is a deposit in the
financial system (attribute ``deposits``); the payments between agents are
recorded in the National_Accounts space (transaction flow matrix).
"""

from EcoSimpy import EventAgent

from spaces.phases import Periodic, run_key


class EconomicAgent(Periodic, EventAgent):
    """Basic economic agent"""

    def __init__(self, simulation, scenario, agent_number, agent_def):
        super().__init__(simulation, scenario, agent_number, agent_def)
        self.deposits = 0.0
        self.period = 0

    def _event_agent(self):
        return self

    #################################
    ### Runs
    #################################

    def on_start(self, now):
        """Start of a run (called by the EventSchedule): the spaces are reset
        (once a run, by the first agent), the agent creates its initial state
        and schedules its phases"""
        key = run_key(self.simulation)
        for space in self.simulation.spaces.values():
            if getattr(space, "_run_key", None) != key and hasattr(space, "start_run"):
                space._run_key = key
                space.start_run(now)
        self.period = int(now)
        self.initialize()
        self.schedule_phases(now)

    def initialize(self):
        """Initial state of the agent (implemented by subclass)"""

    def parameter(self, name, default=None):
        """A scenario parameter (scenario_variables in scenarios.json)"""
        return getattr(self.active_scenario, name, default)

    #################################
    ### Spaces
    #################################

    def space(self, name):
        return self.spaces.get(name)

    @property
    def accounts(self):
        return self.spaces.get("National_Accounts")

    @property
    def credit_market(self):
        return self.spaces.get("Credit_Market")

    def government(self):
        governments = self.simulation.agents_by_type.get("Government", {})
        return next(iter(governments.values()), None)

    #################################
    ### Money
    #################################

    def receive(self, amount):
        self.deposits += amount

    def withdraw(self, amount):
        """Takes amount out of the deposits (implemented by the firms, that
        borrow when the deposits are not enough)"""
        self.deposits -= amount

    def pay_to(self, receiver, amount, row, payer_account="CA", receiver_account="CA"):
        """Pays amount to another agent and records the transaction in the
        row of the transaction flow matrix"""
        if amount == 0:
            return 0.0
        self.withdraw(amount)
        receiver.receive(amount)
        if self.accounts is not None:
            self.accounts.transfer(row, self, receiver, amount,
                                   payer_account=payer_account,
                                   receiver_account=receiver_account)
        return amount
