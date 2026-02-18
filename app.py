"""
Simulador de Impacto — Erlang C
================================
Ferramenta interativa para analisar o impacto de turnos reduzidos
no domingo e redistribuição de horas no nível de serviço.
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import math

from core.erlang_c import (
    compute_metrics,
    agents_needed,
    traffic_intensity,
)
from core.schedule import (
    build_weekly_schedule,
    apply_sunday_redistribution,
    optimize_start_distribution,
    scale_distribution,
    schedule_to_dataframe,
    rotation_to_dataframe,
    DAY_NAMES,
    SUNDAY,
    count_agents_per_day,
    get_operating_hours_for_day,
)
from core.impact import (
    load_default_demand,
    parse_demand_csv,
    build_demand_profile,
    build_uniform_demand,
    run_scenario,
    compute_ideal_staffing,
    compute_avg_ideal_per_hour,
    compute_flat_staffing,
    compare_scenarios,
    sunday_impact_report,
    weekday_impact_report,
    weekly_net_verdict,
    DEFAULT_DEMAND_CSV,
)

# ──────────────────────────────────────────────────────────────
# Configuração da página
# ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Simulador de Impacto — Erlang C",
    page_icon="📊",
    layout="wide",
)

st.title("Simulador de Impacto — Erlang C")
st.caption(
    "Analise o impacto de turnos reduzidos no domingo e redistribuição de horas "
    "sobre o nível de serviço usando o modelo Erlang C."
)

# ──────────────────────────────────────────────────────────────
# Barra lateral — Parâmetros
# ──────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Parâmetros")

    st.subheader("Quadro de Funcionários")
    headcount = st.number_input(
        "Total de funcionários (escala)", min_value=1, max_value=100, value=12
    )
    shift_hours = st.number_input(
        "Turno normal (horas)", min_value=1.0, max_value=16.0, value=8.0, step=0.5
    )
    sunday_hours = st.number_input(
        "Turno domingo (horas = funcionamento da loja)",
        min_value=1.0, max_value=16.0, value=6.0, step=0.5,
    )

    st.subheader("Horário de Funcionamento")
    operating_start = st.number_input(
        "Abertura Seg-Sáb (hora)", min_value=0, max_value=23, value=10
    )
    operating_end = st.number_input(
        "Fechamento Seg-Sáb (hora)", min_value=1, max_value=24, value=22
    )
    sunday_operating_start = st.number_input(
        "Abertura Domingo (hora)", min_value=0, max_value=23, value=14
    )
    sunday_operating_end = st.number_input(
        "Fechamento Domingo (hora)", min_value=1, max_value=24, value=20
    )

    st.subheader("Parâmetros Erlang C")
    AHT = st.number_input(
        "TMA — Tempo Médio de Atendimento (segundos)",
        min_value=1, max_value=7200, value=300,
    )
    target_sl_pct = st.slider(
        "Nível de Serviço alvo (%)", min_value=50, max_value=99, value=80
    )
    target_time = st.number_input(
        "Tempo alvo de resposta (segundos)", min_value=1, max_value=600, value=20
    )
    target_sl = target_sl_pct / 100.0

    st.subheader("Perfil de Demanda")
    demand_mode = st.radio(
        "Como definir a demanda?",
        ["Tabela padrão (exemplo real)", "Taxa uniforme", "Upload CSV"],
    )

    if demand_mode == "Taxa uniforme":
        base_rate = st.number_input(
            "Taxa base de chegada (contatos/hora)",
            min_value=1.0, max_value=10000.0, value=80.0, step=5.0,
        )
        saturday_factor = st.slider("Fator sábado", 0.1, 2.0, 0.8, 0.05)
        sunday_factor = st.slider("Fator domingo", 0.1, 2.0, 0.7, 0.05)

    st.subheader("Redistribuição")
    redistribute = st.checkbox(
        "Redistribuir horas do domingo nos dias úteis", value=True
    )
    spread_days = st.number_input(
        "Distribuir em N dias úteis", min_value=1, max_value=6, value=5
    )

# ──────────────────────────────────────────────────────────────
# Carregar demanda (necessário antes da distribuição de turnos)
# ──────────────────────────────────────────────────────────────
if demand_mode == "Tabela padrão (exemplo real)":
    demand = load_default_demand()
elif demand_mode == "Taxa uniforme":
    demand = build_uniform_demand(
        base_rate, operating_start, operating_end, sunday_factor, saturday_factor
    )
else:
    uploaded_file = st.sidebar.file_uploader(
        "Upload CSV (colunas: time, monday, tuesday, ..., sunday)", type=["csv"]
    )
    if uploaded_file is not None:
        csv_text = uploaded_file.read().decode("utf-8")
        demand = parse_demand_csv(csv_text)
    else:
        st.warning("Envie um arquivo CSV ou selecione outro modo de demanda.")
        st.stop()

# ──────────────────────────────────────────────────────────────
# Calcular dimensionamento ideal (necessário para o otimizador)
# ──────────────────────────────────────────────────────────────
ideal_staffing = compute_ideal_staffing(demand, AHT, target_sl, target_time)
avg_ideal = compute_avg_ideal_per_hour(ideal_staffing, operating_start, operating_end)

# ──────────────────────────────────────────────────────────────
# Barra lateral — Distribuição de Turnos Escalonados
# ──────────────────────────────────────────────────────────────
with st.sidebar:
    st.subheader("Distribuição de Turnos")
    use_staggered = st.checkbox("Usar turnos escalonados", value=True)

    start_distribution = None

    if use_staggered:
        # Calcular a média de funcionários por dia (Seg-Sáb) da rotação
        temp_rotation = build_weekly_schedule(
            headcount, shift_hours, sunday_hours,
            operating_start, operating_end,
            sunday_operating_start, sunday_operating_end,
        )
        agents_per_day = count_agents_per_day(temp_rotation["rotation"])
        # Média Seg-Sáb
        avg_agents_per_day = int(round(agents_per_day[:6].mean()))

        # Otimizar distribuição
        optimized = optimize_start_distribution(
            avg_ideal, avg_agents_per_day,
            int(shift_hours), operating_start, operating_end,
        )

        # Montar DataFrame para edição
        # Incluir todas as horas possíveis de início
        possible_starts = list(range(operating_start, operating_end - int(shift_hours) + 1))
        dist_rows = []
        for h in possible_starts:
            dist_rows.append({
                "Hora Início": h,
                "Horário": f"{h:02d}:00",
                "Qtd Funcionários": optimized.get(h, 0),
            })

        dist_df = pd.DataFrame(dist_rows)

        st.caption(
            f"Referência: ~{avg_agents_per_day} funcionários/dia (Seg-Sáb). "
            f"Ajuste a quantidade por horário de início."
        )

        edited_dist = st.data_editor(
            dist_df[["Horário", "Qtd Funcionários"]],
            use_container_width=True,
            hide_index=True,
            disabled=["Horário"],
            column_config={
                "Qtd Funcionários": st.column_config.NumberColumn(
                    min_value=0, max_value=headcount, step=1,
                ),
            },
        )

        # Reconstruir dicionário de distribuição a partir da edição
        start_distribution = {}
        for idx, row in edited_dist.iterrows():
            count = int(row["Qtd Funcionários"])
            if count > 0:
                start_distribution[possible_starts[idx]] = count

        dist_total = sum(start_distribution.values())
        st.caption(f"Total na distribuição: **{dist_total}** funcionários")

        if dist_total != avg_agents_per_day:
            st.info(
                f"A distribuição será escalada proporcionalmente para cada dia "
                f"conforme a rotação 5x2 (que varia de {int(agents_per_day[:6].min())} "
                f"a {int(agents_per_day[:6].max())} funcionários/dia)."
            )

# ──────────────────────────────────────────────────────────────
# Construir escalas
# ──────────────────────────────────────────────────────────────

# Escala referência: turno cheio todos os dias (sem redução de domingo)
baseline_schedule = build_weekly_schedule(
    headcount, shift_hours, shift_hours,
    operating_start, operating_end,
    sunday_operating_start, sunday_operating_end,
    start_distribution=start_distribution,
)

# Escala real: turno reduzido no domingo
actual_schedule = build_weekly_schedule(
    headcount, shift_hours, sunday_hours,
    operating_start, operating_end,
    sunday_operating_start, sunday_operating_end,
    start_distribution=start_distribution,
)

if redistribute:
    actual_schedule = apply_sunday_redistribution(actual_schedule, spread_days)

# ──────────────────────────────────────────────────────────────
# Executar cenários
# ──────────────────────────────────────────────────────────────
baseline_result = run_scenario(demand, baseline_schedule, AHT, target_sl, target_time)
actual_result = run_scenario(demand, actual_schedule, AHT, target_sl, target_time)

# Dimensionamento plano (modelo 96/8)
num_operating_hours = operating_end - operating_start
total_weekly_hours = headcount * shift_hours * 5
flat_c = compute_flat_staffing(total_weekly_hours, shift_hours, num_operating_hours)

# ──────────────────────────────────────────────────────────────
# ABAS
# ──────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "Visão da Escala",
    "Comparação de Modelos",
    "Impacto do Domingo",
    "Cenários de Sub-dimensionamento",
])


# ══════════════════════════════════════════════════════════════
# ABA 1: Visão da Escala
# ══════════════════════════════════════════════════════════════
with tab1:
    st.header("Visão da Escala")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Quadro total", headcount)
    col2.metric("Trabalham no domingo", actual_schedule["sunday_workers"])
    col3.metric("Dívida por funcionário", f"{actual_schedule['debt_hours_per_employee']}h")
    col4.metric("Total de horas devidas", f"{actual_schedule['total_debt_hours']}h")

    if redistribute and actual_schedule.get("redistributed"):
        st.info(
            f"Cada funcionário que trabalha no domingo adiciona "
            f"**{actual_schedule['extra_minutes_per_day']:.0f} minutos** "
            f"aos seus turnos durante a semana "
            f"({actual_schedule['debt_hours_per_employee']}h ÷ {spread_days} dias = "
            f"{actual_schedule['extra_minutes_per_day']:.0f} min/dia).  \n"
            f"**Regra:** preferência por estender no final do turno; "
            f"se ultrapassar o fechamento da loja, chega mais cedo."
        )

    # Mostrar distribuição de turnos se escalonada
    if use_staggered and start_distribution:
        st.subheader("Distribuição de Turnos (Referência)")
        dist_display = pd.DataFrame([
            {"Hora Início": f"{h:02d}:00", "Funcionários": c}
            for h, c in sorted(start_distribution.items())
            if c > 0
        ])
        st.dataframe(dist_display, use_container_width=True, hide_index=True)

    st.subheader("Matriz de Rotação (Escala Real)")
    rot_df = rotation_to_dataframe(actual_schedule)
    st.dataframe(rot_df, use_container_width=True)

    # Heatmap: atendentes simultâneos por (dia, hora)
    st.subheader("Atendentes Simultâneos por Faixa Horária")

    sched_df = schedule_to_dataframe(actual_schedule)
    if len(sched_df) > 0:
        pivot = sched_df.pivot(index="day_name", columns="hour", values="agents")
        ordered_days = [d for d in DAY_NAMES if d in pivot.index]
        pivot = pivot.reindex(ordered_days)

        fig_agents = px.imshow(
            pivot,
            labels=dict(x="Hora", y="Dia", color="Atendentes"),
            color_continuous_scale="YlOrRd",
            aspect="auto",
            title="Atendentes Simultâneos (Escala Real)",
        )
        fig_agents.update_layout(height=350)
        st.plotly_chart(fig_agents, use_container_width=True)

    # Comparação atendentes por dia
    st.subheader("Atendentes por Dia — Referência vs Real")
    base_agents_day = count_agents_per_day(baseline_schedule["rotation"])
    actual_agents_day = count_agents_per_day(actual_schedule["rotation"])

    compare_df = pd.DataFrame({
        "Dia": DAY_NAMES,
        "Referência (turno cheio)": base_agents_day,
        "Real (domingo reduzido)": actual_agents_day,
    })
    st.dataframe(compare_df, use_container_width=True, hide_index=True)

    # Mostrar tabela de demanda usada
    st.subheader("Tabela de Demanda Utilizada")
    demand_display = demand.pivot(index="hour", columns="day_name", values="arrival_rate")
    demand_display = demand_display[[d for d in DAY_NAMES if d in demand_display.columns]]
    st.dataframe(demand_display, use_container_width=True)


# ══════════════════════════════════════════════════════════════
# ABA 2: Comparação de Modelos (Curva de Demanda vs Plano)
# ══════════════════════════════════════════════════════════════
with tab2:
    st.header("Comparação de Modelos: Curva de Demanda vs Alocação Plana")

    st.markdown(
        f"**Modelo 1 (Curva de Demanda):** Dimensionar cada faixa horária para atingir "
        f"{target_sl_pct}% NS em {target_time}s.  \n"
        f"**Modelo 2 (Plano — {int(total_weekly_hours)}/{int(shift_hours)}):** "
        f"Distribuir {int(total_weekly_hours)} horas semanais igualmente = "
        f"**{flat_c} atendentes/faixa**."
    )

    # Montar dados de comparação
    comparison_data = ideal_staffing.copy()
    comparison_data = comparison_data.rename(columns={"ideal_c": "Ideal (Modelo 1)"})
    comparison_data["Escala Real"] = actual_result["c"].values
    comparison_data[f"Plano (Modelo 2): {flat_c}"] = flat_c

    # Gráfico por dia
    for day_idx in range(7):
        day_name = DAY_NAMES[day_idx]
        day_data = comparison_data[comparison_data["day"] == day_idx]

        if len(day_data) == 0:
            continue

        # Pular dias sem demanda
        if day_data["arrival_rate"].sum() == 0:
            continue

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=day_data["hour"], y=day_data["Ideal (Modelo 1)"],
            mode="lines+markers", name="Ideal (curva de demanda)",
            line=dict(color="#2ecc71", width=2),
        ))
        fig.add_trace(go.Scatter(
            x=day_data["hour"], y=day_data["Escala Real"],
            mode="lines+markers", name="Escala real",
            line=dict(color="#e74c3c", width=2),
        ))
        fig.add_hline(
            y=flat_c, line_dash="dash", line_color="#3498db",
            annotation_text=f"Plano: {flat_c}",
        )
        fig.update_layout(
            title=f"{day_name} — Dimensionamento: Ideal vs Real vs Plano",
            xaxis_title="Hora", yaxis_title="Atendentes (c)",
            height=300, margin=dict(t=40, b=30),
        )
        st.plotly_chart(fig, use_container_width=True)

    # Tabela completa de métricas
    with st.expander("Métricas completas por faixa (Escala Real)"):
        display_df = actual_result.copy()
        display_df["NS%"] = (display_df["SL"] * 100).round(1)
        st.dataframe(display_df, use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════════
# ABA 3: Impacto do Domingo
# ══════════════════════════════════════════════════════════════
with tab3:
    st.header("Análise de Impacto do Domingo")

    sun_report = sunday_impact_report(baseline_result, actual_result)
    wk_report = weekday_impact_report(baseline_result, actual_result)
    verdict = weekly_net_verdict(baseline_result, actual_result, target_sl)

    # Cartões KPI — Domingo
    st.subheader("Degradação no Domingo")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        "NS Médio Dom (Referência)",
        f"{sun_report['baseline_avg_sl']:.1%}",
    )
    c2.metric(
        "NS Médio Dom (Real)",
        f"{sun_report['actual_avg_sl']:.1%}",
        delta=f"{sun_report['sl_degradation']:+.1%}",
        delta_color="inverse",
    )
    c3.metric(
        "Cobertura Perdida",
        f"{sun_report['coverage_lost_hours']}h",
        delta=f"-{sun_report['coverage_lost_hours']}h"
        if sun_report["coverage_lost_hours"] > 0 else "0",
        delta_color="inverse",
    )
    c4.metric(
        "Horas Instáveis (Dom)",
        f"{sun_report['unstable_hours_actual']}",
        delta=f"+{sun_report['unstable_hours_actual'] - sun_report['unstable_hours_baseline']}"
        if sun_report["unstable_hours_actual"] > sun_report["unstable_hours_baseline"]
        else "0",
        delta_color="inverse",
    )

    # Gráfico domingo — NS por hora
    sun_base_df = sun_report["sunday_baseline"]
    sun_actual_df = sun_report["sunday_actual"]

    if len(sun_base_df) > 0 and len(sun_actual_df) > 0:
        sun_base_active = sun_base_df[sun_base_df["arrival_rate"] > 0]
        sun_actual_active = sun_actual_df[sun_actual_df["arrival_rate"] > 0]

        if len(sun_base_active) > 0 or len(sun_actual_active) > 0:
            fig_sun = go.Figure()
            if len(sun_base_active) > 0:
                fig_sun.add_trace(go.Bar(
                    x=sun_base_active["hour"], y=sun_base_active["SL"] * 100,
                    name="Referência (turno cheio)", marker_color="#2ecc71",
                ))
            if len(sun_actual_active) > 0:
                fig_sun.add_trace(go.Bar(
                    x=sun_actual_active["hour"], y=sun_actual_active["SL"] * 100,
                    name="Real (dom. 6h)", marker_color="#e74c3c",
                ))
            fig_sun.add_hline(
                y=target_sl_pct, line_dash="dash", line_color="#f39c12",
                annotation_text=f"Meta: {target_sl_pct}%",
            )
            fig_sun.update_layout(
                title="Domingo — Nível de Serviço por Hora",
                xaxis_title="Hora", yaxis_title="Nível de Serviço (%)",
                barmode="group", height=400,
            )
            st.plotly_chart(fig_sun, use_container_width=True)

    # TME (ASA) no domingo
    if len(sun_base_df) > 0 and len(sun_actual_df) > 0:
        sun_base_active = sun_base_df[sun_base_df["arrival_rate"] > 0]
        sun_actual_active = sun_actual_df[sun_actual_df["arrival_rate"] > 0]

        if len(sun_base_active) > 0 or len(sun_actual_active) > 0:
            fig_asa = go.Figure()
            if len(sun_base_active) > 0:
                base_asa = sun_base_active["ASA"].replace(float("inf"), np.nan)
                fig_asa.add_trace(go.Scatter(
                    x=sun_base_active["hour"], y=base_asa,
                    mode="lines+markers", name="TME Referência",
                    line=dict(color="#2ecc71"),
                ))
            if len(sun_actual_active) > 0:
                actual_asa = sun_actual_active["ASA"].replace(float("inf"), np.nan)
                fig_asa.add_trace(go.Scatter(
                    x=sun_actual_active["hour"], y=actual_asa,
                    mode="lines+markers", name="TME Real",
                    line=dict(color="#e74c3c"),
                ))
            fig_asa.update_layout(
                title="Domingo — Tempo Médio de Espera (segundos)",
                xaxis_title="Hora", yaxis_title="TME (segundos)",
                height=350,
            )
            st.plotly_chart(fig_asa, use_container_width=True)

    # Impacto nos dias úteis
    st.subheader("Impacto nos Dias Úteis (redistribuição)")
    w1, w2, w3 = st.columns(3)
    w1.metric("NS Médio Dias Úteis (Ref.)", f"{wk_report['baseline_avg_sl']:.1%}")
    w2.metric(
        "NS Médio Dias Úteis (Real)",
        f"{wk_report['actual_avg_sl']:.1%}",
        delta=f"{wk_report['sl_improvement']:+.2%}",
    )
    w3.metric("TME Médio Dias Úteis", f"{wk_report['actual_avg_asa']:.1f}s")

    # Veredito semanal
    st.subheader("Veredito Semanal")
    v1, v2, v3 = st.columns(3)
    v1.metric("NS Semanal (Referência)", f"{verdict['baseline_weekly_avg_sl']:.1%}")
    v2.metric(
        "NS Semanal (Real)",
        f"{verdict['actual_weekly_avg_sl']:.1%}",
        delta=f"{verdict['net_sl_change']:+.2%}",
        delta_color="normal" if verdict["net_sl_change"] >= 0 else "inverse",
    )
    v3.metric(
        "Horas Abaixo do NS",
        f"{verdict['actual_hours_missing_sl']}",
        delta=f"{verdict['actual_hours_missing_sl'] - verdict['baseline_hours_missing_sl']:+d}",
        delta_color="inverse",
    )

    if verdict["net_sl_change"] < 0:
        st.error(verdict["verdict"])
    else:
        st.success(verdict["verdict"])

    # Heatmap semanal de NS
    st.subheader("Mapa de Calor — NS Semanal (Escala Real)")

    active_result = actual_result[actual_result["arrival_rate"] > 0]
    if len(active_result) > 0:
        sl_pivot = active_result.pivot(index="day_name", columns="hour", values="SL")
        ordered = [d for d in DAY_NAMES if d in sl_pivot.index]
        sl_pivot = sl_pivot.reindex(ordered) * 100

        fig_heatmap = px.imshow(
            sl_pivot,
            labels=dict(x="Hora", y="Dia", color="NS %"),
            color_continuous_scale=[
                [0, "#e74c3c"],
                [target_sl_pct / 100, "#f39c12"],
                [1, "#2ecc71"],
            ],
            zmin=0, zmax=100,
            aspect="auto",
            title="Nível de Serviço % (Escala Real)",
        )
        fig_heatmap.update_layout(height=350)
        st.plotly_chart(fig_heatmap, use_container_width=True)


# ══════════════════════════════════════════════════════════════
# ABA 4: Cenários de Sub-dimensionamento
# ══════════════════════════════════════════════════════════════
with tab4:
    st.header("Cenários de Sub-dimensionamento")
    st.markdown(
        "Explore o impacto de alterar o **quadro total de funcionários**. "
        "A escala 5x2 é recalculada com o novo quadro, e a distribuição de turnos "
        "é re-otimizada automaticamente (editável abaixo)."
    )

    # Slider para alterar o quadro total
    scenario_headcount = st.slider(
        "Quadro total de funcionários",
        min_value=1,
        max_value=headcount + 10,
        value=headcount,
    )

    # Distribuição de turnos para o cenário
    scenario_start_distribution = start_distribution  # fallback

    if use_staggered:
        # Rotação temporária para obter média de agentes/dia do cenário
        temp_scenario_rot = build_weekly_schedule(
            scenario_headcount, shift_hours, sunday_hours,
            operating_start, operating_end,
            sunday_operating_start, sunday_operating_end,
        )
        scen_agents_per_day = count_agents_per_day(temp_scenario_rot["rotation"])
        scen_avg_agents = int(round(scen_agents_per_day[:6].mean()))

        # Re-otimizar distribuição para o quadro do cenário
        scen_optimized = optimize_start_distribution(
            avg_ideal, scen_avg_agents,
            int(shift_hours), operating_start, operating_end,
        )

        # Montar DataFrame para edição
        scen_possible_starts = list(range(operating_start, operating_end - int(shift_hours) + 1))
        scen_dist_rows = []
        for h in scen_possible_starts:
            scen_dist_rows.append({
                "Hora Início": h,
                "Horário": f"{h:02d}:00",
                "Qtd Funcionários": scen_optimized.get(h, 0),
            })

        scen_dist_df = pd.DataFrame(scen_dist_rows)

        st.subheader("Distribuição de Turnos do Cenário")
        st.caption(
            f"Referência: ~{scen_avg_agents} funcionários/dia (Seg-Sáb) "
            f"para o cenário com {scenario_headcount} funcionários. "
            f"Ajuste a quantidade por horário de início."
        )

        scen_edited_dist = st.data_editor(
            scen_dist_df[["Horário", "Qtd Funcionários"]],
            use_container_width=True,
            hide_index=True,
            disabled=["Horário"],
            key="scen_dist_editor",
            column_config={
                "Qtd Funcionários": st.column_config.NumberColumn(
                    min_value=0, max_value=scenario_headcount, step=1,
                ),
            },
        )

        # Reconstruir dicionário de distribuição a partir da edição
        scenario_start_distribution = {}
        for idx, row in scen_edited_dist.iterrows():
            count = int(row["Qtd Funcionários"])
            if count > 0:
                scenario_start_distribution[scen_possible_starts[idx]] = count

        scen_dist_total = sum(scenario_start_distribution.values())
        st.caption(f"Total na distribuição: **{scen_dist_total}** funcionários")

        if scen_dist_total != scen_avg_agents:
            st.info(
                f"A distribuição será escalada proporcionalmente para cada dia "
                f"conforme a rotação 5x2 (que varia de {int(scen_agents_per_day[:6].min())} "
                f"a {int(scen_agents_per_day[:6].max())} funcionários/dia)."
            )

    # Construir escala real com o quadro do cenário
    scenario_schedule = build_weekly_schedule(
        headcount=scenario_headcount,
        shift_hours=shift_hours,
        sunday_hours=sunday_hours,
        operating_start=operating_start,
        operating_end=operating_end,
        sunday_operating_start=sunday_operating_start,
        sunday_operating_end=sunday_operating_end,
        start_distribution=scenario_start_distribution,
    )

    if redistribute:
        scenario_schedule = apply_sunday_redistribution(scenario_schedule, spread_days)

    scenario_result = run_scenario(demand, scenario_schedule, AHT, target_sl, target_time)

    # KPIs resumo
    active_slots = scenario_result[scenario_result["arrival_rate"] > 0]
    covered_slots = active_slots[active_slots["c"] > 0]
    avg_sl = active_slots["SL"].mean() if len(active_slots) > 0 else 0
    finite_asa = active_slots[active_slots["ASA"] != float("inf")]["ASA"]
    avg_asa = finite_asa.mean() if len(finite_asa) > 0 else float("inf")
    avg_occ = covered_slots["occupancy"].mean() if len(covered_slots) > 0 else 0
    unstable_count = int((~active_slots["stable"]).sum()) if len(active_slots) > 0 else 0
    uncovered_count = int((active_slots["c"] == 0).sum())

    scenario_agents_day = count_agents_per_day(scenario_schedule["rotation"])

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("NS Médio", f"{avg_sl:.1%}")
    k2.metric("TME Médio", f"{avg_asa:.1f}s" if avg_asa != float("inf") else "Instável")
    k3.metric("Ocupação Média", f"{avg_occ:.1%}")
    k4.metric("Horas Instáveis", unstable_count)
    k5.metric("Horas Sem Cobertura", uncovered_count)

    if uncovered_count > 0:
        st.warning(
            f"Existem **{uncovered_count} faixas horárias** com demanda mas sem "
            f"nenhum atendente. Isso ocorre quando o turno ({shift_hours:.0f}h) "
            f"não cobre todo o horário de funcionamento da loja."
        )

    # Atendentes simultâneos: referência vs cenário
    st.subheader("Atendentes por Dia — Referência vs Cenário")
    agents_compare = pd.DataFrame({
        "Dia": DAY_NAMES,
        f"Referência ({headcount} func.)": count_agents_per_day(actual_schedule["rotation"]),
        f"Cenário ({scenario_headcount} func.)": scenario_agents_day,
    })
    st.dataframe(agents_compare, use_container_width=True, hide_index=True)

    # Resumo por dia
    st.subheader("Nível de Serviço por Dia")
    day_summary = []
    for day_idx in range(7):
        day_data = active_slots[active_slots["day"] == day_idx]
        if len(day_data) == 0:
            continue
        day_sl = day_data["SL"].mean()
        worst_sl = day_data["SL"].min()
        agents_on_day = int(scenario_agents_day[day_idx])
        day_summary.append({
            "Dia": DAY_NAMES[day_idx],
            "Atendentes": agents_on_day,
            "NS Médio": f"{day_sl:.1%}",
            "Pior Hora NS": f"{worst_sl:.1%}",
            "Atinge Meta": "Sim" if day_sl >= target_sl else "Não",
            "Horas Instáveis": int((~day_data["stable"]).sum()),
        })

    if day_summary:
        summary_df = pd.DataFrame(day_summary)
        st.dataframe(summary_df, use_container_width=True, hide_index=True)

    # Heatmap
    if len(active_slots) > 0:
        sl_over = active_slots.pivot(index="day_name", columns="hour", values="SL")
        ordered_over = [d for d in DAY_NAMES if d in sl_over.index]
        sl_over = sl_over.reindex(ordered_over) * 100

        fig_over = px.imshow(
            sl_over,
            labels=dict(x="Hora", y="Dia", color="NS %"),
            color_continuous_scale=[
                [0, "#e74c3c"],
                [target_sl_pct / 100, "#f39c12"],
                [1, "#2ecc71"],
            ],
            zmin=0, zmax=100,
            aspect="auto",
            title=f"Nível de Serviço com {scenario_headcount} funcionários",
        )
        fig_over.update_layout(height=350)
        st.plotly_chart(fig_over, use_container_width=True)

    # Comparação: referência vs cenário
    st.subheader(f"Impacto: {headcount} funcionários (referência) vs {scenario_headcount} funcionários")

    ref_active = actual_result[actual_result["arrival_rate"] > 0]
    ref_avg_sl = ref_active["SL"].mean() if len(ref_active) > 0 else 0

    delta_sl = avg_sl - ref_avg_sl
    delta_headcount = scenario_headcount - headcount

    e1, e2, e3 = st.columns(3)
    e1.metric(f"NS com {headcount} func.", f"{ref_avg_sl:.1%}")
    e2.metric(
        f"NS com {scenario_headcount} func.",
        f"{avg_sl:.1%}",
        delta=f"{delta_sl:+.1%}",
        delta_color="normal" if delta_sl >= 0 else "inverse",
    )
    e3.metric(
        "Diferença no quadro",
        f"{delta_headcount:+d} funcionários",
    )

    # Matriz de rotação do cenário
    with st.expander("Matriz de Rotação do Cenário"):
        st.dataframe(rotation_to_dataframe(scenario_schedule), use_container_width=True)

    # Detalhamento por faixa
    with st.expander("Métricas completas por faixa"):
        display_over = scenario_result.copy()
        display_over["NS%"] = (display_over["SL"] * 100).round(1)
        st.dataframe(display_over, use_container_width=True, hide_index=True)
