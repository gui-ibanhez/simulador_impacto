"""
Motor de Escalas — Escala 5x2 com Redução de Domingo
=====================================================
Modela a escala 5 dias trabalhados / 2 dias de folga e produz
a contagem de atendentes simultâneos por faixa horária (dia, hora).

Funcionalidades:
    - Matriz de rotação 5x2
    - Turno reduzido no domingo (loja funciona menos horas)
    - Redistribuição das horas "devidas" nos dias úteis seguintes
    - Cálculo de janela de cobertura por dia

Dias indexados: 0=Seg .. 6=Dom.
Horas são inteiros representando o início de cada faixa de 1h (ex: 10 = 10:00-11:00).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Optional


# Nomes dos dias em PT-BR
DAY_NAMES = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

# Mapeamento inglês -> índice (para leitura de CSV)
DAY_NAMES_EN = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
EN_TO_IDX = {name: i for i, name in enumerate(DAY_NAMES_EN)}

SUNDAY = 6
SATURDAY = 5


def build_rotation_matrix(headcount: int) -> np.ndarray:
    """
    Constrói matriz de rotação 5x2 para o quadro de funcionários.

    Cada funcionário trabalha 5 dias consecutivos e folga 2 consecutivos.
    As folgas são escalonadas para garantir cobertura todos os dias.

    Parameters
    ----------
    headcount : int
        Total de funcionários na escala.

    Returns
    -------
    np.ndarray
        Shape (headcount, 7). Valor 1 = trabalhando, 0 = folga.
        Colunas: Seg(0), Ter(1), ... Dom(6).
    """
    matrix = np.zeros((headcount, 7), dtype=int)

    for i in range(headcount):
        # Escalonar folgas: funcionário i tem folga iniciando no dia (i*2) % 7
        off_start = (i * 2) % 7
        off_days = {off_start, (off_start + 1) % 7}

        for day in range(7):
            if day not in off_days:
                matrix[i, day] = 1

    return matrix


def count_agents_per_day(rotation: np.ndarray) -> np.ndarray:
    """
    Conta quantos atendentes estão escalados por dia.

    Returns
    -------
    np.ndarray
        Shape (7,) — número de atendentes por dia.
    """
    return rotation.sum(axis=0)


def build_weekly_schedule(
    headcount: int,
    shift_hours: float = 8.0,
    sunday_hours: float = 6.0,
    operating_start: int = 10,
    operating_end: int = 22,
    sunday_operating_start: int = 14,
    sunday_operating_end: int = 20,
) -> dict:
    """
    Constrói escala semanal completa com horários de turno por funcionário/dia.

    No domingo a loja funciona em horário reduzido (ex: 14:00-20:00),
    então o turno é igual ao horário de funcionamento da loja.

    Parameters
    ----------
    headcount : int
        Total de funcionários.
    shift_hours : float
        Duração do turno normal (horas).
    sunday_hours : float
        Duração do turno no domingo (= horas que a loja funciona no domingo).
    operating_start : int
        Hora de abertura da loja (Seg-Sáb).
    operating_end : int
        Hora de fechamento da loja (Seg-Sáb).
    sunday_operating_start : int
        Hora de abertura no domingo.
    sunday_operating_end : int
        Hora de fechamento no domingo.

    Returns
    -------
    dict
    """
    rotation = build_rotation_matrix(headcount)

    # Matriz de horas por turno
    shift_hours_matrix = np.zeros((headcount, 7), dtype=float)
    for i in range(headcount):
        for day in range(7):
            if rotation[i, day] == 1:
                if day == SUNDAY:
                    shift_hours_matrix[i, day] = sunday_hours
                else:
                    shift_hours_matrix[i, day] = shift_hours

    # Funcionários que trabalham no domingo
    sunday_workers = int(rotation[:, SUNDAY].sum())
    debt_per_employee = shift_hours - sunday_hours
    total_debt = sunday_workers * debt_per_employee

    # Computar atendentes simultâneos por (dia, hora)
    agents_per_slot = _compute_agents_per_slot(
        rotation,
        shift_hours_matrix,
        operating_start,
        operating_end,
        sunday_operating_start,
        sunday_operating_end,
    )

    return {
        "rotation": rotation,
        "shift_hours_matrix": shift_hours_matrix,
        "agents_per_slot": agents_per_slot,
        "operating_start": operating_start,
        "operating_end": operating_end,
        "sunday_operating_start": sunday_operating_start,
        "sunday_operating_end": sunday_operating_end,
        "headcount": headcount,
        "sunday_workers": sunday_workers,
        "debt_hours_per_employee": debt_per_employee,
        "total_debt_hours": total_debt,
    }


def _compute_agents_per_slot(
    rotation: np.ndarray,
    shift_hours_matrix: np.ndarray,
    operating_start: int,
    operating_end: int,
    sunday_operating_start: int,
    sunday_operating_end: int,
) -> np.ndarray:
    """
    Computa atendentes simultâneos por faixa (dia, hora).

    Turnos começam no horário de abertura da loja.
    No domingo, o turno começa no horário de abertura do domingo.
    """
    headcount = rotation.shape[0]
    agents = np.zeros((7, 24), dtype=float)

    for i in range(headcount):
        for day in range(7):
            if rotation[i, day] == 0:
                continue

            hours = shift_hours_matrix[i, day]

            # Domingo tem horário diferente
            if day == SUNDAY:
                start = sunday_operating_start
            else:
                start = operating_start

            end_float = start + hours

            # Preencher cada faixa horária com a fração coberta
            for h in range(24):
                h_start = float(h)
                h_end = float(h + 1)

                overlap_start = max(start, h_start)
                overlap_end = min(end_float, h_end)
                overlap = max(0.0, overlap_end - overlap_start)

                if overlap > 0:
                    agents[day, h] += overlap

    return agents


def apply_sunday_redistribution(
    schedule: dict,
    spread_across_days: int = 5,
) -> dict:
    """
    Redistribui as horas devidas do domingo nos dias úteis da semana seguinte.

    Cada funcionário dominical tem sua dívida (turno_normal - turno_domingo)
    dividida igualmente nos próximos `spread_across_days` dias de trabalho,
    estendendo esses turnos.

    Parameters
    ----------
    schedule : dict
        Saída de build_weekly_schedule().
    spread_across_days : int
        Número de dias úteis para distribuir (padrão 5 = semana inteira).

    Returns
    -------
    dict
        Escala atualizada com shift_hours_matrix e agents_per_slot modificados.
    """
    rotation = schedule["rotation"].copy()
    shift_hours_matrix = schedule["shift_hours_matrix"].copy()
    debt_per_employee = schedule["debt_hours_per_employee"]
    headcount = schedule["headcount"]
    operating_start = schedule["operating_start"]
    operating_end = schedule["operating_end"]
    sunday_op_start = schedule["sunday_operating_start"]
    sunday_op_end = schedule["sunday_operating_end"]

    if debt_per_employee <= 0:
        schedule_copy = schedule.copy()
        schedule_copy["extra_minutes_per_day"] = 0.0
        schedule_copy["redistributed"] = False
        return schedule_copy

    extra_per_day = debt_per_employee / spread_across_days
    extra_minutes_per_day = extra_per_day * 60

    for i in range(headcount):
        if rotation[i, SUNDAY] == 0:
            continue

        # Dias de trabalho excluindo domingo
        working_days_non_sunday = [
            d for d in range(7) if d != SUNDAY and rotation[i, d] == 1
        ]

        days_to_extend = working_days_non_sunday[:spread_across_days]
        for day in days_to_extend:
            shift_hours_matrix[i, day] += extra_per_day

    # Recomputar atendentes por faixa
    agents_per_slot = _compute_agents_per_slot(
        rotation,
        shift_hours_matrix,
        operating_start,
        operating_end,
        sunday_op_start,
        sunday_op_end,
    )

    return {
        "rotation": rotation,
        "shift_hours_matrix": shift_hours_matrix,
        "agents_per_slot": agents_per_slot,
        "operating_start": operating_start,
        "operating_end": operating_end,
        "sunday_operating_start": sunday_op_start,
        "sunday_operating_end": sunday_op_end,
        "headcount": headcount,
        "sunday_workers": schedule["sunday_workers"],
        "debt_hours_per_employee": debt_per_employee,
        "total_debt_hours": schedule["total_debt_hours"],
        "extra_minutes_per_day": extra_minutes_per_day,
        "redistributed": True,
    }


def get_concurrent_agents(schedule: dict, day: int, hour: int) -> float:
    """Retorna atendentes simultâneos para um (dia, hora) específico."""
    return schedule["agents_per_slot"][day, hour]


def get_coverage_window(schedule: dict, day: int) -> tuple[int, int]:
    """
    Retorna primeira e última hora com cobertura para o dia.

    Returns
    -------
    tuple (primeira_hora, ultima_hora)
        Retorna (-1, -1) se não há cobertura.
    """
    agents = schedule["agents_per_slot"][day]
    hours_with_coverage = np.where(agents > 0)[0]

    if len(hours_with_coverage) == 0:
        return (-1, -1)

    return (int(hours_with_coverage[0]), int(hours_with_coverage[-1]))


def get_operating_hours_for_day(schedule: dict, day: int) -> tuple[int, int]:
    """Retorna (inicio, fim) do horário de operação para o dia."""
    if day == SUNDAY:
        return (schedule["sunday_operating_start"], schedule["sunday_operating_end"])
    return (schedule["operating_start"], schedule["operating_end"])


def schedule_to_dataframe(schedule: dict) -> pd.DataFrame:
    """
    Converte agents_per_slot em DataFrame tidy.

    Returns
    -------
    pd.DataFrame
        Colunas: day, day_name, hour, agents
    """
    rows = []

    for day in range(7):
        op_start, op_end = get_operating_hours_for_day(schedule, day)
        for hour in range(op_start, op_end):
            agents = schedule["agents_per_slot"][day, hour]
            rows.append(
                {
                    "day": day,
                    "day_name": DAY_NAMES[day],
                    "hour": hour,
                    "agents": round(agents, 2),
                }
            )

    return pd.DataFrame(rows)


def rotation_to_dataframe(schedule: dict) -> pd.DataFrame:
    """
    Converte matriz de rotação em DataFrame legível.

    Returns
    -------
    pd.DataFrame
        Índice = Func 1..N, Colunas = Seg..Dom.
        Valores mostram horas do turno ou 'FOLGA'.
    """
    rotation = schedule["rotation"]
    shift_hours = schedule["shift_hours_matrix"]
    headcount = rotation.shape[0]

    data = {}
    for day in range(7):
        col = []
        for i in range(headcount):
            if rotation[i, day] == 0:
                col.append("FOLGA")
            else:
                hours = shift_hours[i, day]
                col.append(f"{hours:.1f}h")
        data[DAY_NAMES[day]] = col

    df = pd.DataFrame(data, index=[f"Func {i+1}" for i in range(headcount)])
    return df
