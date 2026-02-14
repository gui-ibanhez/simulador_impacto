"""
Erlang C Math Engine
====================
Pure math module for Erlang C workforce calculations.
No Streamlit dependency — can be used standalone.

Key formulas:
    P_w  = (A^c / c!) * (c / (c - A))  /  [sum_{k=0}^{c-1} (A^k / k!) + (A^c / c!) * (c / (c - A))]
    ASA  = P_w * AHT / (c - A)
    SL   = 1 - P_w * exp(-(c - A) * T / AHT)
    rho  = A / c

Where:
    A = traffic intensity in Erlangs = lambda * AHT / 3600
    c = number of concurrent agents (servers)
    AHT = average handling time in seconds
    T = target answer time in seconds
"""

import math
import numpy as np


def _erlang_c_iterative(A: float, c: int) -> float:
    """
    Compute Erlang C probability of waiting using iterative approach.
    Avoids factorial overflow by building terms incrementally.

    Parameters
    ----------
    A : float
        Traffic intensity in Erlangs (= lambda * AHT / 3600).
    c : int
        Number of concurrent agents.

    Returns
    -------
    float
        Probability that an arriving customer must wait (0 to 1).
    """
    if c <= 0:
        return 1.0
    if A <= 0:
        return 0.0
    if A >= c:
        # System is unstable — queue grows infinitely
        return 1.0

    # Build the sum of A^k / k! for k = 0..c-1 iteratively
    # term_k = A^k / k!
    # We compute each term from the previous: term_{k+1} = term_k * A / (k+1)
    sum_terms = 0.0
    term = 1.0  # A^0 / 0! = 1
    for k in range(c):
        sum_terms += term
        term *= A / (k + 1)

    # At this point, term = A^c / c!
    ac_over_cfact = term

    # The "tail" part: A^c / c! * c / (c - A)
    tail = ac_over_cfact * c / (c - A)

    # Erlang C formula
    pw = tail / (sum_terms + tail)

    return pw


def erlang_c_probability(A: float, c: int) -> float:
    """
    Probability of waiting (Erlang C).

    Parameters
    ----------
    A : float
        Traffic intensity in Erlangs.
    c : int
        Number of concurrent agents.

    Returns
    -------
    float
        P(wait) — probability that an arriving contact must wait in queue.
        Returns 1.0 if system is unstable (c <= A).
        Returns 0.0 if there is no traffic (A <= 0).
    """
    return _erlang_c_iterative(A, c)


def average_speed_of_answer(A: float, c: int, AHT: float) -> float:
    """
    Average Speed of Answer (ASA) in seconds.

    Parameters
    ----------
    A : float
        Traffic intensity in Erlangs.
    c : int
        Number of concurrent agents.
    AHT : float
        Average handling time in seconds.

    Returns
    -------
    float
        ASA in seconds. Returns float('inf') if system is unstable.
    """
    if c <= A:
        return float("inf")
    if A <= 0:
        return 0.0

    pw = erlang_c_probability(A, c)
    return pw * AHT / (c - A)


def service_level(A: float, c: int, AHT: float, target_time: float) -> float:
    """
    Service Level — probability of answering within target_time seconds.

    Parameters
    ----------
    A : float
        Traffic intensity in Erlangs.
    c : int
        Number of concurrent agents.
    AHT : float
        Average handling time in seconds.
    target_time : float
        Target answer time in seconds (e.g., 20).

    Returns
    -------
    float
        Fraction of calls answered within target_time (0 to 1).
        Returns 0.0 if system is unstable.
    """
    if c <= A:
        return 0.0
    if A <= 0:
        return 1.0

    pw = erlang_c_probability(A, c)
    sl = 1.0 - pw * math.exp(-(c - A) * target_time / AHT)
    return max(0.0, min(1.0, sl))


def occupancy(A: float, c: int) -> float:
    """
    Agent occupancy / utilization.

    Parameters
    ----------
    A : float
        Traffic intensity in Erlangs.
    c : int
        Number of concurrent agents.

    Returns
    -------
    float
        rho = A / c (0 to 1 for stable systems, > 1 for unstable).
    """
    if c <= 0:
        return float("inf")
    return A / c


def average_queue_length(A: float, c: int) -> float:
    """
    Average number of customers waiting in queue.

    Parameters
    ----------
    A : float
        Traffic intensity in Erlangs.
    c : int
        Number of concurrent agents.

    Returns
    -------
    float
        Average queue length. Returns float('inf') if unstable.
    """
    if c <= A:
        return float("inf")
    if A <= 0:
        return 0.0

    pw = erlang_c_probability(A, c)
    rho = A / c
    return pw * rho / (1.0 - rho)


def traffic_intensity(arrival_rate: float, AHT: float) -> float:
    """
    Compute traffic intensity in Erlangs.

    Parameters
    ----------
    arrival_rate : float
        Arrival rate lambda (contacts per hour).
    AHT : float
        Average handling time in seconds.

    Returns
    -------
    float
        Traffic intensity A in Erlangs.
    """
    return arrival_rate * AHT / 3600.0


def agents_needed(
    A: float,
    AHT: float,
    target_sl: float,
    target_time: float,
    max_agents: int = 1000,
) -> int:
    """
    Minimum number of agents needed to meet a service level target.

    Iterates c from ceil(A)+1 upward until service_level >= target_sl.

    Parameters
    ----------
    A : float
        Traffic intensity in Erlangs.
    AHT : float
        Average handling time in seconds.
    target_sl : float
        Target service level as a fraction (e.g., 0.80 for 80%).
    target_time : float
        Target answer time in seconds.
    max_agents : int
        Safety cap to prevent infinite loops.

    Returns
    -------
    int
        Minimum c that achieves the target SL.
        Returns max_agents if no solution found (demand too high).
    """
    if A <= 0:
        return 1

    c = max(1, math.ceil(A) + 1)
    while c <= max_agents:
        sl = service_level(A, c, AHT, target_time)
        if sl >= target_sl:
            return c
        c += 1

    return max_agents


def compute_metrics(
    A: float, c: int, AHT: float, target_time: float
) -> dict:
    """
    Compute all Erlang C metrics at once.

    Parameters
    ----------
    A : float
        Traffic intensity in Erlangs.
    c : int
        Number of concurrent agents.
    AHT : float
        Average handling time in seconds.
    target_time : float
        Target answer time in seconds.

    Returns
    -------
    dict
        Keys: A, c, P_w, ASA, SL, occupancy, queue_length, stable
    """
    stable = c > A and c > 0

    pw = erlang_c_probability(A, c)
    asa = average_speed_of_answer(A, c, AHT)
    sl = service_level(A, c, AHT, target_time)
    occ = occupancy(A, c)
    ql = average_queue_length(A, c)

    return {
        "A": round(A, 4),
        "c": c,
        "P_w": round(pw, 4),
        "ASA": round(asa, 2) if asa != float("inf") else float("inf"),
        "SL": round(sl, 4),
        "occupancy": round(occ, 4),
        "queue_length": round(ql, 2) if ql != float("inf") else float("inf"),
        "stable": stable,
    }
