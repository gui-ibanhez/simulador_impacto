"""
Motor de Análise de Impacto
============================
Conecta Erlang C + Motor de Escalas para produzir comparações de cenários.

Responde a pergunta central: redistribuir as horas do domingo durante
a semana compensa a degradação no nível de serviço do domingo?
"""

from __future__ import annotations

import math
import numpy as np
import pandas as pd
from io import StringIO

from core.erlang_c import (
    compute_metrics,
    agents_needed,
    traffic_intensity,
    service_level,
)
from core.schedule import DAY_NAMES, DAY_NAMES_EN, EN_TO_IDX, SUNDAY


# ──────────────────────────────────────────────────────────────
# Tabela de demanda exemplo (dados reais fornecidos)
# ──────────────────────────────────────────────────────────────
DEFAULT_DEMAND_CSV = """time,monday,tuesday,wednesday,thursday,friday,saturday,sunday
09:00,0,0,0,0,0,0,0
10:00,6,6,6,5,6,7,0
11:00,7,7,7,8,6,7,0
12:00,8,7,7,6,7,9,0
13:00,9,9,9,7,8,7,0
14:00,10,9,9,7,9,11,10
15:00,9,8,8,7,8,11,14
16:00,8,8,8,6,7,10,13
17:00,7,7,7,6,7,11,11
18:00,9,8,9,7,8,11,7
19:00,8,7,7,6,7,8,4
20:00,7,6,6,5,6,6,0
21:00,3,3,3,3,3,3,0"""


def load_default_demand() -> pd.DataFrame:
    """Carrega a tabela de demanda padrão embutida."""
    return parse_demand_csv(DEFAULT_DEMAND_CSV)


def parse_demand_csv(csv_text: str) -> pd.DataFrame:
    """
    Converte CSV no formato (time, monday, tuesday, ..., sunday)
    em DataFrame tidy com colunas: day, day_name, hour, arrival_rate.

    Valores zero indicam que a loja está fechada naquele horário.

    Parameters
    ----------
    csv_text : str
        Conteúdo CSV com colunas time + dias da semana em inglês.

    Returns
    -------
    pd.DataFrame
        Colunas: day, day_name, hour, arrival_rate
    """
    df_raw = pd.read_csv(StringIO(csv_text.strip()))

    # Extrair hora do campo time (ex: "09:00" -> 9)
    df_raw["hour"] = df_raw["time"].apply(lambda t: int(t.split(":")[0]))

    rows = []
    for _, row in df_raw.iterrows():
        hour = row["hour"]
        for en_name in DAY_NAMES_EN:
            if en_name in row.index:
                rate = float(row[en_name])
                day_idx = EN_TO_IDX[en_name]
                rows.append(
                    {
                        "day": day_idx,
                        "day_name": DAY_NAMES[day_idx],
                        "hour": hour,
                        "arrival_rate": rate,
                    }
                )

    return pd.DataFrame(rows)


def build_demand_profile(
    daily_rates: dict[str, list[float]],
    operating_start: int = 10,
    operating_end: int = 22,
) -> pd.DataFrame:
    """
    Constrói perfil de demanda a partir de taxas por dia/hora.

    Parameters
    ----------
    daily_rates : dict
        Chaves são nomes dos dias (PT-BR), valores são listas de taxas
        de chegada (contatos/hora) para cada hora de operação.
    operating_start : int
        Primeira hora de operação.
    operating_end : int
        Última hora de operação (exclusivo).

    Returns
    -------
    pd.DataFrame
        Colunas: day, day_name, hour, arrival_rate
    """
    num_hours = operating_end - operating_start
    rows = []

    for day_idx, day_name in enumerate(DAY_NAMES):
        rates = daily_rates.get(day_name, [0.0] * num_hours)
        rates = list(rates) + [0.0] * max(0, num_hours - len(rates))
        rates = rates[:num_hours]

        for h_offset, rate in enumerate(rates):
            rows.append(
                {
                    "day": day_idx,
                    "day_name": day_name,
                    "hour": operating_start + h_offset,
                    "arrival_rate": rate,
                }
            )

    return pd.DataFrame(rows)


def build_uniform_demand(
    rate: float,
    operating_start: int = 10,
    operating_end: int = 22,
    sunday_factor: float = 0.7,
    saturday_factor: float = 0.8,
) -> pd.DataFrame:
    """
    Constrói perfil de demanda uniforme com escala para fins de semana.
    """
    num_hours = operating_end - operating_start
    daily_rates = {}

    for day_name in DAY_NAMES:
        if day_name == "Dom":
            daily_rates[day_name] = [rate * sunday_factor] * num_hours
        elif day_name == "Sáb":
            daily_rates[day_name] = [rate * saturday_factor] * num_hours
        else:
            daily_rates[day_name] = [rate] * num_hours

    return build_demand_profile(daily_rates, operating_start, operating_end)


def run_scenario(
    demand_profile: pd.DataFrame,
    schedule: dict,
    AHT: float,
    target_sl: float,
    target_time: float,
) -> pd.DataFrame:
    """
    Executa Erlang C para cada faixa (dia, hora) e retorna métricas completas.

    Parameters
    ----------
    demand_profile : pd.DataFrame
        Deve ter colunas: day, day_name, hour, arrival_rate.
    schedule : dict
        Saída de build_weekly_schedule() ou apply_sunday_redistribution().
    AHT : float
        Tempo médio de atendimento em segundos.
    target_sl : float
        Nível de serviço alvo (fração, ex: 0.80).
    target_time : float
        Tempo alvo de resposta em segundos.

    Returns
    -------
    pd.DataFrame
        Uma linha por (dia, hora) com todas as métricas Erlang C.
    """
    results = []

    for _, row in demand_profile.iterrows():
        day = int(row["day"])
        hour = int(row["hour"])
        arrival_rate = row["arrival_rate"]

        A = traffic_intensity(arrival_rate, AHT)
        c_raw = schedule["agents_per_slot"][day, hour]
        c = max(0, int(math.floor(c_raw)))

        metrics = compute_metrics(A, c, AHT, target_time)
        metrics["day"] = day
        metrics["day_name"] = row["day_name"]
        metrics["hour"] = hour
        metrics["arrival_rate"] = round(arrival_rate, 2)
        metrics["c_raw"] = round(c_raw, 2)
        metrics["meets_sl"] = metrics["SL"] >= target_sl

        results.append(metrics)

    df = pd.DataFrame(results)

    col_order = [
        "day", "day_name", "hour", "arrival_rate", "A", "c", "c_raw",
        "P_w", "ASA", "SL", "occupancy", "queue_length", "stable", "meets_sl",
    ]
    existing_cols = [c for c in col_order if c in df.columns]
    df = df[existing_cols]

    return df


def compute_ideal_staffing(
    demand_profile: pd.DataFrame,
    AHT: float,
    target_sl: float,
    target_time: float,
) -> pd.DataFrame:
    """
    Para cada (dia, hora): encontra mínimo de atendentes para atingir o NS alvo.
    Este é o Modelo 1 (curva de demanda).
    """
    rows = []
    for _, row in demand_profile.iterrows():
        arrival_rate = row["arrival_rate"]
        A = traffic_intensity(arrival_rate, AHT)

        if arrival_rate > 0:
            ideal_c = agents_needed(A, AHT, target_sl, target_time)
        else:
            ideal_c = 0

        rows.append(
            {
                "day": int(row["day"]),
                "day_name": row["day_name"],
                "hour": int(row["hour"]),
                "arrival_rate": round(arrival_rate, 2),
                "A": round(A, 4),
                "ideal_c": ideal_c,
            }
        )

    return pd.DataFrame(rows)


def compute_avg_ideal_per_hour(
    ideal_staffing: pd.DataFrame,
    operating_start: int = 10,
    operating_end: int = 22,
) -> dict[int, float]:
    """
    Calcula a média de atendentes ideais por hora, agregando Seg-Sáb.

    Usado como entrada para o otimizador de distribuição de turnos.
    Domingo é excluído porque tem horário próprio sem escalonamento.

    Parameters
    ----------
    ideal_staffing : pd.DataFrame
        Saída de compute_ideal_staffing(), com colunas: day, hour, ideal_c.
    operating_start, operating_end : int
        Janela de operação Seg-Sáb.

    Returns
    -------
    dict[int, float]
        Mapeamento hora -> média de ideal_c (Seg-Sáb).
    """
    from core.schedule import SUNDAY

    # Filtrar apenas Seg-Sáb e horas com demanda
    weekday_data = ideal_staffing[
        (ideal_staffing["day"] != SUNDAY) & (ideal_staffing["arrival_rate"] > 0)
    ]

    if len(weekday_data) == 0:
        return {h: 0.0 for h in range(operating_start, operating_end)}

    avg_per_hour = weekday_data.groupby("hour")["ideal_c"].mean()

    return {
        h: avg_per_hour.get(h, 0.0)
        for h in range(operating_start, operating_end)
    }


def compute_flat_staffing(
    total_weekly_hours: float,
    shift_hours: float,
    operating_hours_per_day: int,
    days_per_week: int = 7,
) -> int:
    """
    Computa número fixo de atendentes por faixa no modelo de alocação plana
    (Modelo 2 — estilo 96/8).
    """
    if days_per_week * shift_hours == 0:
        return 0

    flat_c = total_weekly_hours / (days_per_week * shift_hours)
    return max(1, int(math.floor(flat_c)))


def compare_scenarios(
    baseline: pd.DataFrame,
    actual: pd.DataFrame,
    label_baseline: str = "Referência",
    label_actual: str = "Real",
) -> pd.DataFrame:
    """Compara dois cenários lado a lado com deltas."""
    merged = baseline[["day", "day_name", "hour", "arrival_rate", "A"]].copy()

    merged[f"c_{label_baseline}"] = baseline["c"].values
    merged[f"c_{label_actual}"] = actual["c"].values

    merged[f"NS_{label_baseline}"] = baseline["SL"].values
    merged[f"NS_{label_actual}"] = actual["SL"].values
    merged["NS_delta"] = actual["SL"].values - baseline["SL"].values

    merged[f"TME_{label_baseline}"] = baseline["ASA"].values
    merged[f"TME_{label_actual}"] = actual["ASA"].values

    def safe_asa_delta(base_val, actual_val):
        if base_val == float("inf") or actual_val == float("inf"):
            return float("inf")
        return actual_val - base_val

    merged["TME_delta"] = [
        safe_asa_delta(b, a)
        for b, a in zip(baseline["ASA"].values, actual["ASA"].values)
    ]

    merged[f"estável_{label_baseline}"] = baseline["stable"].values
    merged[f"estável_{label_actual}"] = actual["stable"].values

    return merged


def sunday_impact_report(
    baseline: pd.DataFrame,
    actual: pd.DataFrame,
) -> dict:
    """
    Análise focada no impacto do domingo.
    """
    sun_base = baseline[baseline["day"] == SUNDAY].copy()
    sun_actual = actual[actual["day"] == SUNDAY].copy()

    if len(sun_base) == 0 or len(sun_actual) == 0:
        return {
            "sunday_baseline": sun_base,
            "sunday_actual": sun_actual,
            "baseline_avg_sl": 0.0,
            "actual_avg_sl": 0.0,
            "sl_degradation": 0.0,
            "baseline_avg_asa": 0.0,
            "actual_avg_asa": 0.0,
            "unstable_hours_baseline": 0,
            "unstable_hours_actual": 0,
            "coverage_lost_hours": 0.0,
        }

    sun_base_active = sun_base[sun_base["arrival_rate"] > 0]
    sun_actual_active = sun_actual[sun_actual["arrival_rate"] > 0]

    def safe_mean_asa(df):
        finite = df[df["ASA"] != float("inf")]["ASA"]
        return finite.mean() if len(finite) > 0 else float("inf")

    base_avg_sl = sun_base_active["SL"].mean() if len(sun_base_active) > 0 else 0.0
    actual_avg_sl = sun_actual_active["SL"].mean() if len(sun_actual_active) > 0 else 0.0

    base_covered = set(sun_base[sun_base["c"] > 0]["hour"].values)
    actual_covered = set(sun_actual[sun_actual["c"] > 0]["hour"].values)
    coverage_lost = base_covered - actual_covered

    return {
        "sunday_baseline": sun_base,
        "sunday_actual": sun_actual,
        "baseline_avg_sl": round(base_avg_sl, 4),
        "actual_avg_sl": round(actual_avg_sl, 4),
        "sl_degradation": round(actual_avg_sl - base_avg_sl, 4),
        "baseline_avg_asa": round(safe_mean_asa(sun_base_active), 2),
        "actual_avg_asa": round(safe_mean_asa(sun_actual_active), 2),
        "unstable_hours_baseline": int((~sun_base_active["stable"]).sum())
        if len(sun_base_active) > 0 else 0,
        "unstable_hours_actual": int((~sun_actual_active["stable"]).sum())
        if len(sun_actual_active) > 0 else 0,
        "coverage_lost_hours": len(coverage_lost),
    }


def weekday_impact_report(
    baseline: pd.DataFrame,
    actual: pd.DataFrame,
) -> dict:
    """Análise focada no impacto dos dias úteis (redistribuição)."""
    wk_base = baseline[baseline["day"] < 5].copy()
    wk_actual = actual[actual["day"] < 5].copy()

    wk_base_active = wk_base[wk_base["arrival_rate"] > 0]
    wk_actual_active = wk_actual[wk_actual["arrival_rate"] > 0]

    def safe_mean_asa(df):
        finite = df[df["ASA"] != float("inf")]["ASA"]
        return finite.mean() if len(finite) > 0 else float("inf")

    base_avg_sl = wk_base_active["SL"].mean() if len(wk_base_active) > 0 else 0.0
    actual_avg_sl = wk_actual_active["SL"].mean() if len(wk_actual_active) > 0 else 0.0

    return {
        "baseline_avg_sl": round(base_avg_sl, 4),
        "actual_avg_sl": round(actual_avg_sl, 4),
        "sl_improvement": round(actual_avg_sl - base_avg_sl, 4),
        "baseline_avg_asa": round(safe_mean_asa(wk_base_active), 2),
        "actual_avg_asa": round(safe_mean_asa(wk_actual_active), 2),
    }


def weekly_net_verdict(
    baseline: pd.DataFrame,
    actual: pd.DataFrame,
    target_sl: float,
) -> dict:
    """
    Produz o veredito semanal: a redistribuição compensa?

    Returns
    -------
    dict com métricas e veredito em PT-BR.
    """
    base_active = baseline[baseline["arrival_rate"] > 0]
    actual_active = actual[actual["arrival_rate"] > 0]

    base_avg_sl = base_active["SL"].mean() if len(base_active) > 0 else 0.0
    actual_avg_sl = actual_active["SL"].mean() if len(actual_active) > 0 else 0.0

    base_missing = int((base_active["SL"] < target_sl).sum())
    actual_missing = int((actual_active["SL"] < target_sl).sum())

    net_change = actual_avg_sl - base_avg_sl

    if net_change >= 0:
        verdict = (
            f"A redistribuição tem IMPACTO POSITIVO líquido: "
            f"NS semanal melhorou em {net_change*100:+.2f}pp. "
            f"Horas abaixo do NS alvo: {base_missing} → {actual_missing}."
        )
    else:
        verdict = (
            f"A redistribuição NÃO compensa: "
            f"NS semanal caiu {net_change*100:+.2f}pp. "
            f"Horas abaixo do NS alvo: {base_missing} → {actual_missing}. "
            f"A degradação do domingo supera o ganho marginal nos dias úteis."
        )

    return {
        "baseline_weekly_avg_sl": round(base_avg_sl, 4),
        "actual_weekly_avg_sl": round(actual_avg_sl, 4),
        "net_sl_change": round(net_change, 4),
        "baseline_hours_missing_sl": base_missing,
        "actual_hours_missing_sl": actual_missing,
        "verdict": verdict,
    }
