"""
Motor de Escalas — Escala 5x2 com Turnos Escalonados
=====================================================
Modela a escala 5 dias trabalhados / 2 dias de folga e produz
a contagem de atendentes simultâneos por faixa horária (dia, hora).

Funcionalidades:
    - Matriz de rotação 5x2
    - Turnos escalonados com distribuição otimizada por demanda
    - Turno reduzido no domingo (loja funciona menos horas)
    - Redistribuição inteligente das horas "devidas":
      preferência por estender no final, senão chegar mais cedo
    - Cálculo de janela de cobertura por dia

Dias indexados: 0=Seg .. 6=Dom.
Horas são floats representando o início (ex: 10.0 = 10:00, 13.6 = 13:36).
"""

from __future__ import annotations

import math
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


# ──────────────────────────────────────────────────────────────
# Funções auxiliares de formatação
# ──────────────────────────────────────────────────────────────

def _format_time(hours_float: float) -> str:
    """Converte float de horas para string HH:MM. Ex: 13.6 -> '13:36'."""
    h = int(hours_float)
    m = int(round((hours_float - h) * 60))
    return f"{h:02d}:{m:02d}"


# ──────────────────────────────────────────────────────────────
# Otimização de distribuição de turnos
# ──────────────────────────────────────────────────────────────

def optimize_start_distribution(
    ideal_staffing_per_hour: dict[int, float],
    num_employees: int,
    shift_hours: int,
    operating_start: int,
    operating_end: int,
) -> dict[int, int]:
    """
    Calcula a distribuição ótima de horários de início dos turnos
    usando um algoritmo guloso (greedy).

    Para cada funcionário a alocar, escolhe o horário de início que
    cobre a maior quantidade de demanda ainda não atendida.

    Parameters
    ----------
    ideal_staffing_per_hour : dict[int, float]
        Número ideal de atendentes por hora (saída do Erlang C).
    num_employees : int
        Total de funcionários a distribuir.
    shift_hours : int
        Duração do turno em horas.
    operating_start : int
        Hora de abertura da loja.
    operating_end : int
        Hora de fechamento da loja.

    Returns
    -------
    dict[int, int]
        Mapeamento hora_inicio -> quantidade de funcionários.
        Apenas horas com contagem > 0 são incluídas.
    """
    if num_employees <= 0:
        return {}

    # Horários de início possíveis
    possible_starts = list(range(operating_start, operating_end - shift_hours + 1))
    if not possible_starts:
        return {operating_start: num_employees}

    # Todas as horas de operação
    all_hours = list(range(operating_start, operating_end))

    # Supply atual por hora
    supply = {h: 0.0 for h in all_hours}

    # Contadores de início
    start_counts: dict[int, int] = {}

    for _ in range(num_employees):
        best_start = possible_starts[0]
        best_value = -1.0

        for s in possible_starts:
            # Valor = quanto de demanda não atendida este turno cobriria
            value = 0.0
            for h in range(s, min(s + shift_hours, operating_end)):
                ideal = ideal_staffing_per_hour.get(h, 0.0)
                unmet = max(0.0, ideal - supply[h])
                value += unmet

            if value > best_value:
                best_value = value
                best_start = s

        # Alocar este funcionário
        start_counts[best_start] = start_counts.get(best_start, 0) + 1
        for h in range(best_start, min(best_start + shift_hours, operating_end)):
            supply[h] += 1.0

    return start_counts


def scale_distribution(
    reference_distribution: dict[int, int],
    target_total: int,
) -> dict[int, int]:
    """
    Escala uma distribuição de referência para um total diferente,
    usando arredondamento por maior resto (largest remainder).

    Parameters
    ----------
    reference_distribution : dict[int, int]
        Distribuição de referência (hora -> quantidade).
    target_total : int
        Novo total desejado.

    Returns
    -------
    dict[int, int]
        Distribuição escalada com soma exata = target_total.
    """
    if not reference_distribution or target_total <= 0:
        return {}

    ref_total = sum(reference_distribution.values())
    if ref_total == 0:
        # Distribuir uniformemente
        starts = list(reference_distribution.keys())
        if not starts:
            return {}
        base = target_total // len(starts)
        remainder = target_total % len(starts)
        result = {}
        for i, s in enumerate(sorted(starts)):
            result[s] = base + (1 if i < remainder else 0)
        return result

    if ref_total == target_total:
        return dict(reference_distribution)

    # Escalar proporcionalmente
    factor = target_total / ref_total
    scaled_float = {s: count * factor for s, count in reference_distribution.items()}

    # Arredondamento por maior resto
    floored = {s: int(math.floor(v)) for s, v in scaled_float.items()}
    remainders = {s: scaled_float[s] - floored[s] for s in scaled_float}

    current_total = sum(floored.values())
    deficit = target_total - current_total

    # Distribuir o déficit nas maiores frações
    sorted_by_remainder = sorted(remainders.keys(), key=lambda s: -remainders[s])
    for i in range(min(deficit, len(sorted_by_remainder))):
        floored[sorted_by_remainder[i]] += 1

    # Remover zeros
    return {s: c for s, c in floored.items() if c > 0}


# ──────────────────────────────────────────────────────────────
# Rotação 5x2
# ──────────────────────────────────────────────────────────────

def build_rotation_matrix(headcount: int) -> np.ndarray:
    """
    Constrói matriz de rotação 5x2 para o quadro de funcionários.

    Cada funcionário trabalha 5 dias consecutivos e folga 2 consecutivos.
    As folgas são escalonadas para garantir cobertura todos os dias.
    """
    matrix = np.zeros((headcount, 7), dtype=int)

    for i in range(headcount):
        off_start = (i * 2) % 7
        off_days = {off_start, (off_start + 1) % 7}

        for day in range(7):
            if day not in off_days:
                matrix[i, day] = 1

    return matrix


def count_agents_per_day(rotation: np.ndarray) -> np.ndarray:
    """Conta quantos atendentes estão escalados por dia."""
    return rotation.sum(axis=0)


# ──────────────────────────────────────────────────────────────
# Construção de escala semanal
# ──────────────────────────────────────────────────────────────

def build_weekly_schedule(
    headcount: int,
    shift_hours: float = 8.0,
    sunday_hours: float = 6.0,
    operating_start: int = 10,
    operating_end: int = 22,
    sunday_operating_start: int = 14,
    sunday_operating_end: int = 20,
    start_distribution: dict[int, int] | None = None,
) -> dict:
    """
    Constrói escala semanal completa com horários de turno por funcionário/dia.

    Parameters
    ----------
    headcount : int
        Total de funcionários.
    shift_hours : float
        Duração do turno normal (horas).
    sunday_hours : float
        Duração do turno no domingo.
    operating_start : int
        Hora de abertura (Seg-Sáb).
    operating_end : int
        Hora de fechamento (Seg-Sáb).
    sunday_operating_start : int
        Hora de abertura no domingo.
    sunday_operating_end : int
        Hora de fechamento no domingo.
    start_distribution : dict[int, int] | None
        Distribuição de horários de início (hora -> qtd funcionários).
        Se None, todos iniciam em operating_start.
    """
    rotation = build_rotation_matrix(headcount)

    # Matrizes de horas e horários de início
    shift_hours_matrix = np.zeros((headcount, 7), dtype=float)
    start_times_matrix = np.full((headcount, 7), np.nan, dtype=float)

    for i in range(headcount):
        for day in range(7):
            if rotation[i, day] == 1:
                if day == SUNDAY:
                    shift_hours_matrix[i, day] = sunday_hours
                    start_times_matrix[i, day] = float(sunday_operating_start)
                else:
                    shift_hours_matrix[i, day] = shift_hours
                    start_times_matrix[i, day] = float(operating_start)

    # Aplicar distribuição escalonada (exceto domingo)
    if start_distribution is not None:
        for day in range(7):
            if day == SUNDAY:
                continue

            # Funcionários que trabalham neste dia
            working_indices = [i for i in range(headcount) if rotation[i, day] == 1]
            n_working = len(working_indices)

            if n_working == 0:
                continue

            # Escalar distribuição para o número real de funcionários neste dia
            scaled = scale_distribution(start_distribution, n_working)

            # Atribuir horários de início
            idx = 0
            for start_hour in sorted(scaled.keys()):
                count = scaled[start_hour]
                for _ in range(count):
                    if idx < n_working:
                        start_times_matrix[working_indices[idx], day] = float(start_hour)
                        idx += 1

            # Se sobraram funcionários (por arredondamento), alocar no último horário
            last_start = max(scaled.keys()) if scaled else operating_start
            while idx < n_working:
                start_times_matrix[working_indices[idx], day] = float(last_start)
                idx += 1

    # Funcionários que trabalham no domingo
    sunday_workers = int(rotation[:, SUNDAY].sum())
    debt_per_employee = shift_hours - sunday_hours
    total_debt = sunday_workers * debt_per_employee

    # Computar atendentes simultâneos por (dia, hora)
    agents_per_slot = _compute_agents_per_slot(
        rotation, shift_hours_matrix, start_times_matrix
    )

    return {
        "rotation": rotation,
        "shift_hours_matrix": shift_hours_matrix,
        "start_times_matrix": start_times_matrix,
        "start_distribution": start_distribution,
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
    start_times_matrix: np.ndarray,
) -> np.ndarray:
    """
    Computa atendentes simultâneos por faixa (dia, hora).

    Usa start_times_matrix para suportar turnos escalonados com
    horários de início diferentes por funcionário.
    """
    headcount = rotation.shape[0]
    agents = np.zeros((7, 24), dtype=float)

    for i in range(headcount):
        for day in range(7):
            if rotation[i, day] == 0:
                continue

            hours = shift_hours_matrix[i, day]
            start = start_times_matrix[i, day]

            if np.isnan(start):
                continue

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


# ──────────────────────────────────────────────────────────────
# Redistribuição de horas do domingo (com turnos escalonados)
# ──────────────────────────────────────────────────────────────

def apply_sunday_redistribution(
    schedule: dict,
    spread_across_days: int = 5,
) -> dict:
    """
    Redistribui as horas devidas do domingo nos dias úteis.

    Lógica inteligente para turnos escalonados:
    - Preferência: estender no FINAL do turno
    - Se ultrapassar o fechamento da loja: chegar MAIS CEDO

    Parameters
    ----------
    schedule : dict
        Saída de build_weekly_schedule().
    spread_across_days : int
        Número de dias úteis para distribuir.
    """
    rotation = schedule["rotation"].copy()
    shift_hours_matrix = schedule["shift_hours_matrix"].copy()
    start_times_matrix = schedule["start_times_matrix"].copy()
    debt_per_employee = schedule["debt_hours_per_employee"]
    headcount = schedule["headcount"]
    operating_end = schedule["operating_end"]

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
            start = start_times_matrix[i, day]
            hours = shift_hours_matrix[i, day]
            shift_end = start + hours + extra_per_day

            if shift_end <= operating_end:
                # Estender no final: apenas aumentar horas
                shift_hours_matrix[i, day] += extra_per_day
            else:
                # Chegar mais cedo: recuar o início
                start_times_matrix[i, day] -= extra_per_day
                shift_hours_matrix[i, day] += extra_per_day

    # Recomputar atendentes por faixa
    agents_per_slot = _compute_agents_per_slot(
        rotation, shift_hours_matrix, start_times_matrix
    )

    return {
        "rotation": rotation,
        "shift_hours_matrix": shift_hours_matrix,
        "start_times_matrix": start_times_matrix,
        "start_distribution": schedule.get("start_distribution"),
        "agents_per_slot": agents_per_slot,
        "operating_start": schedule["operating_start"],
        "operating_end": operating_end,
        "sunday_operating_start": schedule["sunday_operating_start"],
        "sunday_operating_end": schedule["sunday_operating_end"],
        "headcount": headcount,
        "sunday_workers": schedule["sunday_workers"],
        "debt_hours_per_employee": debt_per_employee,
        "total_debt_hours": schedule["total_debt_hours"],
        "extra_minutes_per_day": extra_minutes_per_day,
        "redistributed": True,
    }


# ──────────────────────────────────────────────────────────────
# Funções auxiliares
# ──────────────────────────────────────────────────────────────

def get_concurrent_agents(schedule: dict, day: int, hour: int) -> float:
    """Retorna atendentes simultâneos para um (dia, hora) específico."""
    return schedule["agents_per_slot"][day, hour]


def get_coverage_window(schedule: dict, day: int) -> tuple[int, int]:
    """Retorna primeira e última hora com cobertura para o dia."""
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
    """Converte agents_per_slot em DataFrame tidy."""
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

    Com turnos escalonados mostra horário de início + duração.
    Ex: '10:00 8.4h' ou '13:36 8.4h'.
    """
    rotation = schedule["rotation"]
    shift_hours_mat = schedule["shift_hours_matrix"]
    start_times_mat = schedule["start_times_matrix"]
    headcount = rotation.shape[0]

    data = {}
    for day in range(7):
        col = []
        for i in range(headcount):
            if rotation[i, day] == 0:
                col.append("FOLGA")
            else:
                hours = shift_hours_mat[i, day]
                start = start_times_mat[i, day]
                if np.isnan(start):
                    col.append(f"{hours:.1f}h")
                else:
                    col.append(f"{_format_time(start)} {hours:.1f}h")
        data[DAY_NAMES[day]] = col

    df = pd.DataFrame(data, index=[f"Func {i+1}" for i in range(headcount)])
    return df
