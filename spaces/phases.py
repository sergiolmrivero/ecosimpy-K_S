# -*- coding: utf-8 -*-
"""Timeline of events of each period (Dosi, Fagiolo and Roventini, 2010,
section 2.1) and the periodic scheduling of agents and spaces.

The model runs on an EventSchedule without ticks. Each agent and each
space schedules, at the start of a run, one event for each of its phases
(PHASES of its class). At time t the events are executed in the order of
their priorities below; the events with the same priority (e.g. the 200
consumption-good firms planning their production) are executed in random
order (tie_break "random"). Each event schedules itself again at t + 1.

    priority  event                                                (paper)
    0   OPEN       wage (14) and unemployment benefit; period opens
    10  RESEARCH   KG firms: R&D, innovation, imitation, machine (3-6)  1
    20  ADVERTISE  KG firms send brochures to CG firms                 2
    30  PLAN       CG firms: expected demand, production, investment,
                   supplier choice, financing, price (7-11) and orders 3
    35  ORDERS     KG market: orders go to the KG firms                3
    40  LABOR_DEMAND  firms post their labor demand                    4
    45  LABOR_MARKET  employment L = min(LD, LS), wages and benefits   4
    50  PRODUCTION    firms produce                                    4
    55  SPENDING      households decide consumption (15)               5
    60  CONSUMPTION   CG market: competitiveness, market shares,
                      demand and sales (12-13)                         5
    65  DELIVERY      KG market: machines delivered and paid           7
    70  ACCOUNTING    profits, interest, taxes, debt, NW               -
    80  EXIT          firms with near zero share or insolvent exit     6
    85  ENTRY         exiting firms are replaced by entrants           6
    90  STATISTICS    statistics of the markets, financial profits
    92  MACRO         aggregate variables (sum of micro variables)
    95  CLOSE         balance sheet and transaction flow matrix

Machines delivered in DELIVERY are used from t + 1 (paper, event 7).
After the events of time t, the schedule samples (observes) every agent and
space.
"""

OPEN = 0
RESEARCH = 10
ADVERTISE = 20
PLAN = 30
ORDERS = 35
LABOR_DEMAND = 40
LABOR_MARKET = 45
PRODUCTION = 50
SPENDING = 55
CONSUMPTION = 60
DELIVERY = 65
ACCOUNTING = 70
EXIT = 80
ENTRY = 85
STATISTICS = 90
MACRO = 92
CLOSE = 95


def run_key(simulation):
    """Identifies the current run (scenario, run number)"""
    schedule = getattr(simulation, "schedule", None)
    return (getattr(schedule, "scenario_name", None), getattr(schedule, "run_nr", None))


class Periodic:
    """Mixin of the agents and spaces that act in the phases of the period.

    PHASES is a list of (priority, method name). schedule_phases(now)
    schedules each method at time now; when it is executed, it is scheduled
    again for the next period (until the horizon of the run).
    """

    PHASES = []

    def schedule_phases(self, now):
        schedule = self.simulation.schedule
        for priority, name in self.PHASES:
            self._schedule_phase(schedule, now, priority, name)

    def _event_agent(self):
        """The agent of the events (None for spaces): the events of an agent
        that leaves the simulation are not executed"""
        return None

    def _schedule_phase(self, schedule, time, priority, name):
        horizon = getattr(schedule, "horizon", None)
        if horizon is not None and time >= horizon:
            return
        schedule.schedule_at(time, self._phase_event, schedule, priority, name,
                             priority=priority, agent=self._event_agent(), tag=name)

    def _phase_event(self, schedule, priority, name):
        self.period = int(round(schedule.now))
        getattr(self, name)()
        self._schedule_phase(schedule, schedule.now + 1, priority, name)
