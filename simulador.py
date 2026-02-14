"""
Simulador de Impacto na Operação da Loja
==========================================
Compara três cenários de escala de funcionários e mostra o impacto operacional.

    ATUAL:  turnos de 6h, 6 dias/semana, 1 folga  — realidade atual
    NOVO:   turnos de 8h, 5 dias/semana, 2 folgas — nova escala correta
    INGÊNUO: argumento "96 ÷ 8 = 12 funcionários"  — o cálculo errado

Loja funciona 12 horas/dia, 7 dias/semana.
Curva de demanda: configurável (funcionários necessários por hora).
"""

import math
import matplotlib.pyplot as plt
import numpy as np

# ─── CONFIGURAÇÃO ────────────────────────────────────────────────────────────

HORAS_LOJA = 12               # horas que a loja fica aberta por dia
DIAS_POR_SEMANA = 7            # loja aberta todos os dias
DEMANDA_HORARIA = [8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8]  # funcionários necessários por hora

HORA_ABERTURA = 8              # horário de abertura (para rótulos)
HORA_FECHAMENTO = HORA_ABERTURA + HORAS_LOJA

# ─── PARÂMETROS ERLANG C ────────────────────────────────────────────────────
# Dois cenários de tráfego para mostrar o impacto do subdimensionamento na fila.

CENARIOS_ERLANG = [
    {
        "nome": "Tráfego moderado",
        "taxa_chegada": 20,        # λ: clientes por hora
        "tma_minutos": 12,         # tempo médio de atendimento (minutos)
        "meta_ns": 0.80,           # meta: 80% dos clientes atendidos em até…
        "meta_espera_seg": 60,     # …60 segundos
    },
    {
        "nome": "Tráfego alto (sua loja)",
        "taxa_chegada": 40,        # λ: clientes por hora
        "tma_minutos": 10,         # tempo médio de atendimento (minutos)
        "meta_ns": 0.80,
        "meta_espera_seg": 60,
    },
]

FAIXA_ATENDENTES_ERLANG = range(1, 21)  # varrer de 1 a 20 atendentes


# ─── DEFINIÇÃO DOS CENÁRIOS ─────────────────────────────────────────────────

class Cenario:
    """Representa um cenário de escala de trabalho."""

    def __init__(self, nome, horas_turno, dias_trabalho, dias_folga, turnos,
                 forcado_por_turno=None):
        self.nome = nome
        self.horas_turno = horas_turno
        self.dias_trabalho = dias_trabalho
        self.dias_folga = dias_folga
        self.turnos = turnos
        self.horas_por_semana = horas_turno * dias_trabalho
        self.forcado_por_turno = forcado_por_turno


ATUAL = Cenario(
    nome="Escala Atual\n(6h/dia × 6 dias, 1 folga)",
    horas_turno=6, dias_trabalho=6, dias_folga=1,
    turnos=[(0, 6), (6, 12)],
)

NOVO = Cenario(
    nome="Nova Escala (correta)\n(8h/dia × 5 dias, 2 folgas)",
    horas_turno=8, dias_trabalho=5, dias_folga=2,
    turnos=[(0, 8), (4, 12)],
)

INGENUO = Cenario(
    nome='Ingênuo: "96÷8 = 12 func."\n(8h/dia × 5 dias, 2 folgas)',
    horas_turno=8, dias_trabalho=5, dias_folga=2,
    turnos=[(0, 8), (4, 12)],
    forcado_por_turno=[6, 6],
)


# ─── MOTOR DE ANÁLISE ───────────────────────────────────────────────────────

def analisar(cenario, demanda):
    """Calcula todas as métricas de dimensionamento para um cenário."""

    horas = len(demanda)
    n_turnos = len(cenario.turnos)

    # Passo 1: Quais turnos cobrem cada hora
    cobertura = [[] for _ in range(horas)]
    for i, (inicio, fim) in enumerate(cenario.turnos):
        for h in range(inicio, fim):
            cobertura[h].append(i)

    # Passo 2: Funcionários por turno
    if cenario.forcado_por_turno:
        func_por_turno = list(cenario.forcado_por_turno)
    else:
        func_por_turno = [0] * n_turnos
        for h in range(horas):
            if len(cobertura[h]) == 1:
                i = cobertura[h][0]
                func_por_turno[i] = max(func_por_turno[i], demanda[h])
        for h in range(horas):
            if len(cobertura[h]) > 1:
                total = sum(func_por_turno[i] for i in cobertura[h])
                if total < demanda[h]:
                    deficit = demanda[h] - total
                    por_turno = math.ceil(deficit / len(cobertura[h]))
                    for i in cobertura[h]:
                        func_por_turno[i] += por_turno

    # Passo 3: Curva real de dimensionamento
    dimensionamento_real = [0] * horas
    for h in range(horas):
        dimensionamento_real[h] = sum(func_por_turno[i] for i in cobertura[h])

    # Passo 4: Métricas diárias
    vagas_turno_por_dia = sum(func_por_turno)
    horas_pagas_dia = sum(func_por_turno[i] * cenario.horas_turno
                          for i in range(n_turnos))
    horas_demanda_dia = sum(demanda)
    horas_excesso_dia = horas_pagas_dia - horas_demanda_dia
    eficiencia_dia = (horas_demanda_dia / horas_pagas_dia * 100
                      if horas_pagas_dia else 0)

    # Passo 5: Quadro semanal
    vagas_semana = vagas_turno_por_dia * DIAS_POR_SEMANA
    total_funcionarios = math.ceil(vagas_semana / cenario.dias_trabalho)

    horas_pagas_semana = total_funcionarios * cenario.horas_por_semana
    horas_demanda_semana = horas_demanda_dia * DIAS_POR_SEMANA
    horas_excesso_semana = horas_pagas_semana - horas_demanda_semana
    eficiencia_semana = (horas_demanda_semana / horas_pagas_semana * 100
                         if horas_pagas_semana else 0)

    # Passo 6: Análise de sub/superdimensionamento
    horas_subdimensionadas = []
    horas_superdimensionadas = []
    for h in range(horas):
        delta = dimensionamento_real[h] - demanda[h]
        if delta < 0:
            horas_subdimensionadas.append((h, delta))
        elif delta > 0:
            horas_superdimensionadas.append((h, delta))

    total_sub_func_horas = sum(abs(d) for _, d in horas_subdimensionadas)
    total_super_func_horas = sum(d for _, d in horas_superdimensionadas)

    return {
        "cenario": cenario,
        "func_por_turno": func_por_turno,
        "dimensionamento_real": dimensionamento_real,
        "vagas_turno_por_dia": vagas_turno_por_dia,
        "horas_pagas_dia": horas_pagas_dia,
        "horas_demanda_dia": horas_demanda_dia,
        "horas_excesso_dia": horas_excesso_dia,
        "eficiencia_dia": eficiencia_dia,
        "total_funcionarios": total_funcionarios,
        "horas_pagas_semana": horas_pagas_semana,
        "horas_demanda_semana": horas_demanda_semana,
        "horas_excesso_semana": horas_excesso_semana,
        "eficiencia_semana": eficiencia_semana,
        "horas_subdimensionadas": horas_subdimensionadas,
        "horas_superdimensionadas": horas_superdimensionadas,
        "total_sub_func_horas": total_sub_func_horas,
        "total_super_func_horas": total_super_func_horas,
    }


# ─── MOTOR ERLANG C ─────────────────────────────────────────────────────────

def erlang_c(c, A):
    """
    Fórmula Erlang C: probabilidade de um cliente ter que esperar na fila.

    Parâmetros
    ----------
    c : int   — número de atendentes
    A : float — intensidade de tráfego em Erlangs (λ × TMA)

    Retorna
    -------
    float — P(espera > 0), ou 1.0 se o sistema é instável (c <= A).
    """
    if c <= A:
        return 1.0

    log_Ac_sobre_cfat = c * math.log(A) - math.lgamma(c + 1)
    log_numerador = log_Ac_sobre_cfat + math.log(c / (c - A))
    numerador = math.exp(log_numerador)

    somatorio = 0.0
    for k in range(c):
        log_termo = k * math.log(A) - math.lgamma(k + 1) if A > 0 else (0.0 if k == 0 else float('-inf'))
        somatorio += math.exp(log_termo)

    return numerador / (somatorio + numerador)


def metricas_erlang_c(c, taxa_chegada, tma_minutos, meta_espera_seg):
    """Calcula métricas completas de fila para um dado dimensionamento."""
    tma_horas = tma_minutos / 60.0
    A = taxa_chegada * tma_horas
    mu = 1.0 / tma_horas

    resultado = {
        "atendentes": c,
        "trafego_erlangs": A,
        "ocupacao": A / c if c > 0 else float('inf'),
        "estavel": c > A,
    }

    if not resultado["estavel"]:
        resultado["p_espera"] = 1.0
        resultado["espera_media_seg"] = float('inf')
        resultado["nivel_servico"] = 0.0
        resultado["tamanho_medio_fila"] = float('inf')
        return resultado

    pw = erlang_c(c, A)
    tme = pw / (c * mu - taxa_chegada) * 3600
    ns = 1.0 - pw * math.exp(-(c * mu - taxa_chegada) * (meta_espera_seg / 3600.0))
    fila_media = taxa_chegada * (tme / 3600.0)

    resultado["p_espera"] = pw
    resultado["espera_media_seg"] = tme
    resultado["nivel_servico"] = ns
    resultado["tamanho_medio_fila"] = fila_media
    return resultado


def varrer_erlang(cfg_cenario, faixa_atendentes):
    """Calcula métricas Erlang C para uma faixa de quantidades de atendentes."""
    resultados = []
    for c in faixa_atendentes:
        m = metricas_erlang_c(
            c,
            cfg_cenario["taxa_chegada"],
            cfg_cenario["tma_minutos"],
            cfg_cenario["meta_espera_seg"],
        )
        resultados.append(m)
    return resultados


# ─── RELATÓRIO EM TEXTO ─────────────────────────────────────────────────────

def imprimir_relatorio(atual, novo, ingenuo):
    """Imprime o relatório comparativo formatado."""

    sep = "=" * 78
    traco = "-" * 78

    # ── EXPLICAÇÃO DIDÁTICA ──
    print(f"\n{sep}")
    print("  SIMULADOR DE IMPACTO — MUDANÇA DE ESCALA")
    print(f"{sep}\n")

    print("  ENTENDENDO O PROBLEMA")
    print("  ─────────────────────\n")
    print("  Hoje, a loja funciona 12 horas por dia, 7 dias por semana.")
    print("  Os funcionários trabalham turnos de 6 horas, 6 dias por semana,")
    print("  com 1 dia de folga. A nova legislação exige que passem a")
    print("  trabalhar 8 horas por dia, 5 dias por semana, com 2 folgas.\n")
    print("  A pergunta é: como isso afeta a operação?\n")
    print("  A resposta curta: afeta MUITO, e não é intuitivo o porquê.")
    print("  Este relatório mostra três cenários lado a lado para que")
    print("  você entenda exatamente o que muda e por quê.\n")

    print(f"{sep}")
    print("  ANÁLISE DE IMPACTO NO DIMENSIONAMENTO")
    print(f"{sep}\n")
    print(f"  Horário da loja: {HORA_ABERTURA}:00 – {HORA_FECHAMENTO}:00 ({HORAS_LOJA}h/dia, {DIAS_POR_SEMANA} dias/semana)")
    print(f"  Curva de demanda: {DEMANDA_HORARIA}")
    print(f"  Demanda diária:   {sum(DEMANDA_HORARIA)} funcionário-horas\n")

    # ── Estrutura de turnos ──
    print(f"{traco}")
    print("  ESTRUTURA DE TURNOS")
    print(f"{traco}\n")

    for resultado in [atual, novo, ingenuo]:
        sc = resultado["cenario"]
        rotulo = sc.nome.replace(chr(10), ' ')
        print(f"  {rotulo}")
        for i, (s, e) in enumerate(sc.turnos):
            print(f"    Turno {i+1}: {HORA_ABERTURA+s}:00 – {HORA_ABERTURA+e}:00  "
                  f"({sc.horas_turno}h, {resultado['func_por_turno'][i]} funcionários)")

        if len(sc.turnos) == 2:
            s1, e1 = sc.turnos[0]
            s2, e2 = sc.turnos[1]
            ov_s, ov_e = max(s1, s2), min(e1, e2)
            if ov_e > ov_s:
                print(f"    Sobreposição: {HORA_ABERTURA+ov_s}:00 – {HORA_ABERTURA+ov_e}:00 ({ov_e-ov_s}h)")
            else:
                print(f"    Sem sobreposição — turnos se encaixam perfeitamente")

        if resultado["horas_subdimensionadas"]:
            print(f"    ✗ SUBDIMENSIONADO em {resultado['total_sub_func_horas']} funcionário-horas/dia!")
        if resultado["horas_superdimensionadas"]:
            print(f"    ⚠ Superdimensionado em {resultado['total_super_func_horas']} funcionário-horas/dia")
        if not resultado["horas_subdimensionadas"] and not resultado["horas_superdimensionadas"]:
            print(f"    ✓ Cobertura perfeita")
        print()

    # ── Tabela hora a hora ──
    print(f"{traco}")
    print("  DIMENSIONAMENTO POR HORA vs. DEMANDA")
    print(f"{traco}\n")

    print(f"  {'Hora':>6}  {'Demanda':>7}  "
          f"{'Atual':>7}  {'Δ':>4}  "
          f"{'Novo':>7}  {'Δ':>4}  "
          f"{'Ingên.':>7}  {'Δ':>4}")
    print(f"  {'-'*66}")

    for h in range(HORAS_LOJA):
        d = DEMANDA_HORARIA[h]
        vals = []
        for r in [atual, novo, ingenuo]:
            s = r["dimensionamento_real"][h]
            delta = s - d
            marca = "✗" if delta < 0 else ("⚠" if delta > 0 else " ")
            vals.append(f"  {s:>7}  {delta:>+3d}{marca}")
        print(f"  {HORA_ABERTURA+h:>5}:00  {d:>7}{''.join(vals)}")
    print()

    # ── Comparação de métricas ──
    print(f"{traco}")
    print("  COMPARAÇÃO DE MÉTRICAS")
    print(f"{traco}\n")

    metricas = [
        ("Func./dia (no turno)",       atual["vagas_turno_por_dia"],
                                        novo["vagas_turno_por_dia"],
                                        ingenuo["vagas_turno_por_dia"],    ""),
        ("Total de funcionários",       atual["total_funcionarios"],
                                        novo["total_funcionarios"],
                                        ingenuo["total_funcionarios"],     ""),
        ("Horas/func./semana",          atual["cenario"].horas_por_semana,
                                        novo["cenario"].horas_por_semana,
                                        ingenuo["cenario"].horas_por_semana, "h"),
        ("Horas pagas/dia",             atual["horas_pagas_dia"],
                                        novo["horas_pagas_dia"],
                                        ingenuo["horas_pagas_dia"],        "h"),
        ("Horas demanda/dia",           atual["horas_demanda_dia"],
                                        novo["horas_demanda_dia"],
                                        ingenuo["horas_demanda_dia"],      "h"),
        ("Subdimensionado func-h/dia",  atual["total_sub_func_horas"],
                                        novo["total_sub_func_horas"],
                                        ingenuo["total_sub_func_horas"],   "h"),
        ("Superdimensionado func-h/dia",atual["total_super_func_horas"],
                                        novo["total_super_func_horas"],
                                        ingenuo["total_super_func_horas"], "h"),
        ("Horas pagas/semana",          atual["horas_pagas_semana"],
                                        novo["horas_pagas_semana"],
                                        ingenuo["horas_pagas_semana"],     "h"),
        ("Horas demanda/semana",        atual["horas_demanda_semana"],
                                        novo["horas_demanda_semana"],
                                        ingenuo["horas_demanda_semana"],   "h"),
    ]

    print(f"  {'Métrica':<30} {'Atual':>8} {'Novo':>8} {'Ingên.':>8}")
    print(f"  {'-'*58}")
    for rotulo, va, vn, vi, unid in metricas:
        if unid:
            print(f"  {rotulo:<30} {va:>7.0f}{unid} {vn:>7.0f}{unid} {vi:>7.0f}{unid}")
        else:
            print(f"  {rotulo:<30} {va:>8.0f} {vn:>8.0f} {vi:>8.0f}")
    print()

    # ── DESMONTANDO O ARGUMENTO INGÊNUO ──
    print(f"{sep}")
    print('  DESMONTANDO O ARGUMENTO "96 ÷ 8 = 12 FUNCIONÁRIOS"')
    print(f"{sep}\n")

    print('  O argumento: 8 funcionários × 12 horas = 96 funcionário-horas')
    print('               96 ÷ 8 horas/funcionário = 12 funcionários. Pronto!')
    print()
    print('  Por que está errado:')
    print()
    print('  ERRO #1 — GEOMETRIA DOS TURNOS')
    print('  ───────────────────────────────')
    print(f'  Turnos de 8 horas NÃO cabem em uma janela de 12 horas sem sobreposição.')
    print(f'  Dois turnos (ex: 8:00–16:00 e 12:00–20:00) criam 4 horas de sobreposição.')
    print(f'  Com 12 funcionários divididos em 6 + 6:')

    for h in range(HORAS_LOJA):
        d = DEMANDA_HORARIA[h]
        s = ingenuo["dimensionamento_real"][h]
        delta = s - d
        if delta < 0:
            print(f'    {HORA_ABERTURA+h:>2}:00 → {s} funcionários no piso, precisa de {d} → '
                  f'FALTAM {abs(delta)} PESSOAS')
        elif delta > 0:
            print(f'    {HORA_ABERTURA+h:>2}:00 → {s} funcionários no piso, precisa de {d} → '
                  f'{delta} pessoas ociosas')

    print(f'\n  Déficit diário total:     {ingenuo["total_sub_func_horas"]} funcionário-horas SEM COBERTURA')
    print(f'  Desperdício diário total: {ingenuo["total_super_func_horas"]} funcionário-horas de SUPERDIMENSIONAMENTO')
    print(f'  Resultado:                Clientes sem atendimento E dinheiro desperdiçado ao mesmo tempo!')

    print()
    print('  ERRO #2 — COBERTURA SEMANAL')
    print('  ────────────────────────────')
    print(f'  A loja abre 7 dias/semana, mas os funcionários só trabalham 5.')
    print(f'  Mesmo com 12/dia: 12 vagas/dia × 7 dias = 84 vagas semanais')
    print(f'  Cada funcionário preenche 5 vagas → precisa de ⌈84 ÷ 5⌉ = {math.ceil(84/5)} funcionários, não 12.')
    print(f'  (E na verdade precisa de 16/dia, não 12 — então são {novo["total_funcionarios"]}.)')

    print()
    print(f'  RESPOSTA CORRETA:')
    print(f'  ─────────────────')
    print(f'  São necessários {novo["total_funcionarios"]} funcionários (não 12, não 19)')
    print(f'  Custo semanal: {novo["horas_pagas_semana"]}h (contra {atual["horas_pagas_semana"]}h atualmente)')
    print(f'  Isso representa {novo["horas_pagas_semana"] - atual["horas_pagas_semana"]:+d} horas/semana '
          f'({(novo["horas_pagas_semana"] - atual["horas_pagas_semana"]) / atual["horas_pagas_semana"] * 100:+.1f}% a mais de mão de obra)\n')

    # ── ANÁLISE ERLANG C ──
    print(f"{sep}")
    print("  ERLANG C: O QUE O SUBDIMENSIONAMENTO FAZ COM SUA FILA")
    print(f"{sep}\n")

    print("  A equação de Erlang C é usada em teoria de filas para calcular")
    print("  a probabilidade de um cliente ter que esperar e por quanto tempo.")
    print("  Abaixo, mostramos o que acontece com a qualidade do atendimento")
    print("  conforme variamos o número de atendentes.\n")

    for cfg in CENARIOS_ERLANG:
        A = cfg["taxa_chegada"] * cfg["tma_minutos"] / 60.0
        min_estavel = math.ceil(A) + 1 if A == int(A) else math.ceil(A)
        meta_t = cfg["meta_espera_seg"]

        print(f'  Cenário: {cfg["nome"]}')
        print(f'    Taxa de chegada (λ):       {cfg["taxa_chegada"]} clientes/hora')
        print(f'    Tempo médio atendimento:   {cfg["tma_minutos"]} min')
        print(f'    Intensidade de tráfego:    {A:.2f} Erlangs')
        print(f'    Mín. atendentes estáveis:  {min_estavel} (menos que isso → fila explode)')
        print(f'    Meta de NS:                {cfg["meta_ns"]*100:.0f}% atendidos em até {meta_t}s\n')

        print(f'    {"Atend.":>6}  {"Ocup.":>6}  {"P(esp)":>8}  {"Esp.Média":>10}  {"NS":>8}  {"Fila Méd":>10}  Situação')
        print(f'    {"-"*70}')

        varredura = varrer_erlang(cfg, FAIXA_ATENDENTES_ERLANG)
        for m in varredura:
            c = m["atendentes"]
            if c < A - 2:
                continue
            ocup_s = f'{m["ocupacao"]*100:.0f}%'
            if not m["estavel"]:
                print(f'    {c:>6}  {ocup_s:>6}  {"100,0%":>8}  {"∞":>10}  {"0,0%":>8}  {"∞":>10}  '
                      f'✗ INSTÁVEL')
            else:
                pw_s = f'{m["p_espera"]*100:.1f}%'
                if m["espera_media_seg"] > 9999:
                    tme_s = f'{m["espera_media_seg"]:.0f}s'
                elif m["espera_media_seg"] >= 60:
                    tme_s = f'{m["espera_media_seg"]/60:.1f}min'
                else:
                    tme_s = f'{m["espera_media_seg"]:.1f}s'
                ns_s = f'{m["nivel_servico"]*100:.1f}%'
                fila_s = f'{m["tamanho_medio_fila"]:.1f}'

                if m["nivel_servico"] >= cfg["meta_ns"]:
                    situacao = f'✓ NS ≥ {cfg["meta_ns"]*100:.0f}%'
                elif m["ocupacao"] > 0.95:
                    situacao = '⚠ Quase colapsando'
                else:
                    situacao = '⚠ Abaixo da meta'

                print(f'    {c:>6}  {ocup_s:>6}  {pw_s:>8}  {tme_s:>10}  {ns_s:>8}  {fila_s:>10}  {situacao}')
        print()

    print(f'  CONCLUSÃO IMPORTANTE:')
    print(f'  ─────────────────────')
    print(f'  A equação de Erlang C é não-linear. Remover apenas 1 ou 2')
    print(f'  atendentes perto do limiar de estabilidade não causa uma')
    print(f'  degradação "pequena" — faz a fila ir para o INFINITO.')
    print(f'  Não é um declínio gradual; é um precipício.')
    print(f'  O cenário ingênuo de "12 funcionários" coloca sua operação')
    print(f'  além desse precipício durante 8 das 12 horas de funcionamento.\n')


# ─── GRÁFICOS ────────────────────────────────────────────────────────────────

def plotar_resultados(atual, novo, ingenuo, demanda):
    """Gera os gráficos comparativos de dimensionamento."""

    horas = np.arange(HORAS_LOJA)
    rotulos_hora = [f"{HORA_ABERTURA + h}:00" for h in range(HORAS_LOJA)]
    demanda_arr = np.array(demanda)

    cores = {
        "demanda": "#2196F3",
        "atual":   "#4CAF50",
        "novo":    "#FF5722",
        "ingenuo": "#9C27B0",
        "deficit": "#F44336",
        "excesso": "#FFCDD2",
        "ok":      "#C8E6C9",
    }

    fig = plt.figure(figsize=(18, 14))
    fig.suptitle("Impacto da Mudança de Escala no Dimensionamento da Loja",
                 fontsize=17, fontweight="bold", y=0.99)

    ax1 = fig.add_subplot(2, 3, 1)
    ax2 = fig.add_subplot(2, 3, 2)
    ax3 = fig.add_subplot(2, 3, 3)
    ax4 = fig.add_subplot(2, 3, 4)
    ax5 = fig.add_subplot(2, 3, (5, 6))

    ymax = max(max(novo["dimensionamento_real"]), max(demanda)) + 4

    def _plotar_cenario(ax, resultado, cor, demanda):
        sc = resultado["cenario"]
        dim = np.array(resultado["dimensionamento_real"])

        ax.bar(horas, demanda, color=cores["demanda"], alpha=0.4,
               label="Demanda", width=0.8)

        ax.step(np.append(horas, horas[-1]+1) - 0.5,
                list(dim) + [dim[-1]],
                where="post", color=cor, linewidth=2.5, label="Dimensionamento real")

        for h in range(HORAS_LOJA):
            d = demanda[h]
            s = dim[h]
            if s < d:
                ax.bar(h, d - s, bottom=s, color=cores["deficit"],
                       alpha=0.4, width=0.8, hatch="xx")
            elif s > d:
                ax.bar(h, s - d, bottom=d, color=cor,
                       alpha=0.15, width=0.8, hatch="//")

        ax.set_title(sc.nome, fontsize=10, fontweight="bold")
        ax.set_ylabel("Funcionários")
        ax.set_xticks(horas)
        ax.set_xticklabels(rotulos_hora, rotation=45, fontsize=7)
        ax.set_ylim(0, ymax)
        ax.legend(loc="upper right", fontsize=7)
        ax.grid(axis="y", alpha=0.3)

        for i, (s, e) in enumerate(sc.turnos):
            ax.axvspan(s - 0.4, e - 0.6, alpha=0.05, color=cor)
            meio = (s + e) / 2 - 0.5
            ax.text(meio, ymax * 0.92, f"Turno {i+1}\n({resultado['func_por_turno'][i]} func)",
                    ha="center", fontsize=7, color=cor, fontweight="bold")

        if resultado["total_sub_func_horas"] > 0:
            texto_caixa = (f"Subdimensionado: {resultado['total_sub_func_horas']} func-h/dia\n"
                           f"Superdimensionado: {resultado['total_super_func_horas']} func-h/dia\n"
                           f"Quadro total: {resultado['total_funcionarios']}")
            cor_caixa = cores["excesso"]
        else:
            texto_caixa = (f"Excesso: {resultado['horas_excesso_dia']} h/dia\n"
                           f"Eficiência: {resultado['eficiencia_dia']:.0f}%\n"
                           f"Quadro total: {resultado['total_funcionarios']}")
            cor_caixa = cores["ok"] if resultado["horas_excesso_dia"] == 0 else "#FFF9C4"

        ax.text(0.02, 0.02, texto_caixa,
                transform=ax.transAxes, fontsize=8, verticalalignment="bottom",
                bbox=dict(boxstyle="round,pad=0.3", facecolor=cor_caixa, alpha=0.85))

    # ── Linha de cima: 3 cenários ──
    _plotar_cenario(ax1, atual,   cores["atual"],   demanda)
    _plotar_cenario(ax2, novo,    cores["novo"],    demanda)
    _plotar_cenario(ax3, ingenuo, cores["ingenuo"], demanda)

    for h in range(HORAS_LOJA):
        s = ingenuo["dimensionamento_real"][h]
        d = demanda[h]
        if s < d:
            ax3.text(h, s + (d - s) / 2, "✗",
                     ha="center", va="center", fontsize=14,
                     color="#B71C1C", fontweight="bold")

    # ── Embaixo-esquerda: todos sobrepostos ──
    w = 0.25
    ax4.bar(horas - w, atual["dimensionamento_real"], w,
            label=f'Atual ({atual["total_funcionarios"]} func)', color=cores["atual"], alpha=0.8)
    ax4.bar(horas, novo["dimensionamento_real"], w,
            label=f'Novo correto ({novo["total_funcionarios"]} func)', color=cores["novo"], alpha=0.8)
    ax4.bar(horas + w, ingenuo["dimensionamento_real"], w,
            label=f'Ingênuo "12 func" ({ingenuo["total_funcionarios"]} real)', color=cores["ingenuo"], alpha=0.8)
    ax4.step(np.append(horas, horas[-1]+1) - 0.5,
             demanda + [demanda[-1]], where="post",
             color=cores["demanda"], linewidth=2, linestyle="--", label="Demanda")
    ax4.set_title("Todos os Cenários: Dimensionamento por Hora vs. Demanda", fontsize=11, fontweight="bold")
    ax4.set_ylabel("Funcionários")
    ax4.set_xticks(horas)
    ax4.set_xticklabels(rotulos_hora, rotation=45, fontsize=8)
    ax4.set_ylim(0, ymax)
    ax4.legend(loc="upper left", fontsize=8)
    ax4.grid(axis="y", alpha=0.3)
    ax4.axhline(y=8, color=cores["demanda"], alpha=0.3, linestyle=":")

    # ── Embaixo-direita: métricas ──
    rotulos_metricas = [
        "Quadro\ntotal",
        "Func. no turno\n/dia",
        "Horas pagas\n/semana",
        "Subdimensionado\nfunc-h/dia",
        "Superdimensionado\nfunc-h/dia",
    ]
    vals_atual = [atual["total_funcionarios"], atual["vagas_turno_por_dia"],
                  atual["horas_pagas_semana"],
                  atual["total_sub_func_horas"], atual["total_super_func_horas"]]
    vals_novo = [novo["total_funcionarios"], novo["vagas_turno_por_dia"],
                 novo["horas_pagas_semana"],
                 novo["total_sub_func_horas"], novo["total_super_func_horas"]]
    vals_ingenuo = [ingenuo["total_funcionarios"], ingenuo["vagas_turno_por_dia"],
                    ingenuo["horas_pagas_semana"],
                    ingenuo["total_sub_func_horas"], ingenuo["total_super_func_horas"]]

    x = np.arange(len(rotulos_metricas))
    w = 0.25
    b1 = ax5.bar(x - w, vals_atual, w, label="Atual", color=cores["atual"], alpha=0.8)
    b2 = ax5.bar(x, vals_novo, w, label="Novo (correto)", color=cores["novo"], alpha=0.8)
    b3 = ax5.bar(x + w, vals_ingenuo, w, label="Ingênuo (12 func)", color=cores["ingenuo"], alpha=0.8)

    ax5.set_title("Comparação de Métricas-Chave", fontsize=11, fontweight="bold")
    ax5.set_xticks(x)
    ax5.set_xticklabels(rotulos_metricas, fontsize=9)
    ax5.legend(loc="upper left", fontsize=9)
    ax5.grid(axis="y", alpha=0.3)

    for barras, cor in [(b1, cores["atual"]), (b2, cores["novo"]), (b3, cores["ingenuo"])]:
        for barra in barras:
            val = barra.get_height()
            if val > 0:
                ax5.text(barra.get_x() + barra.get_width()/2, val + 1,
                         f"{int(val)}", ha="center", va="bottom", fontsize=8,
                         fontweight="bold", color=cor)

    idx_sub = 3
    barra_ingenuo = b3[idx_sub]
    if barra_ingenuo.get_height() > 0:
        ax5.annotate("Clientes\nsem atendimento!",
                     xy=(barra_ingenuo.get_x() + barra_ingenuo.get_width()/2,
                         barra_ingenuo.get_height()),
                     xytext=(barra_ingenuo.get_x() + barra_ingenuo.get_width()/2 + 0.3,
                             barra_ingenuo.get_height() + 3),
                     fontsize=8, color="#B71C1C", fontweight="bold",
                     arrowprops=dict(arrowstyle="->", color="#B71C1C"),
                     ha="center")

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig("impacto_dimensionamento.png", dpi=150, bbox_inches="tight")
    print("  Gráfico salvo em: impacto_dimensionamento.png\n")
    plt.show()


# ─── GRÁFICOS ERLANG C ──────────────────────────────────────────────────────

def plotar_erlang():
    """Gera o gráfico Erlang C em dois painéis: qualidade de serviço vs. nº de atendentes."""

    fig, eixos = plt.subplots(1, 2, figsize=(18, 8))
    fig.suptitle("Erlang C: O Que o Subdimensionamento Faz com a Sua Fila",
                 fontsize=16, fontweight="bold", y=0.98)

    cores_espera = ["#1565C0", "#C62828"]
    cores_ns     = ["#2E7D32", "#E65100"]

    for idx, cfg in enumerate(CENARIOS_ERLANG):
        ax = eixos[idx]
        cor_espera = cores_espera[idx]
        cor_ns = cores_ns[idx]

        A = cfg["taxa_chegada"] * cfg["tma_minutos"] / 60.0
        min_estavel = math.ceil(A) + 1 if A == int(A) else math.ceil(A)
        meta_ns = cfg["meta_ns"]
        meta_t = cfg["meta_espera_seg"]

        varredura = varrer_erlang(cfg, FAIXA_ATENDENTES_ERLANG)

        atendentes = [m["atendentes"] for m in varredura]
        espera_media = []
        nivel_servico = []

        TETO_ESPERA_SEG = 600

        for m in varredura:
            if not m["estavel"]:
                espera_media.append(TETO_ESPERA_SEG)
                nivel_servico.append(0.0)
            else:
                espera_media.append(min(m["espera_media_seg"], TETO_ESPERA_SEG))
                nivel_servico.append(m["nivel_servico"] * 100)

        atend_arr = np.array(atendentes)
        espera_arr = np.array(espera_media)
        ns_arr = np.array(nivel_servico)

        # ── Eixo Y esquerdo: Tempo Médio de Espera ──
        ax.set_xlabel("Número de Funcionários", fontsize=11)
        ax.set_ylabel("Tempo Médio de Espera (segundos)", fontsize=11, color=cor_espera)
        ax.tick_params(axis="y", labelcolor=cor_espera)

        cores_barras = []
        for m in varredura:
            if not m["estavel"]:
                cores_barras.append("#F44336")
            elif m["espera_media_seg"] > 120:
                cores_barras.append("#FF9800")
            elif m["espera_media_seg"] > 30:
                cores_barras.append("#FFC107")
            else:
                cores_barras.append("#4CAF50")

        barras = ax.bar(atend_arr - 0.2, espera_arr, 0.4, color=cores_barras, alpha=0.75,
                         label="Tempo médio de espera", zorder=3)

        for i, m in enumerate(varredura):
            if not m["estavel"]:
                ax.text(atend_arr[i] - 0.2, TETO_ESPERA_SEG + 8, "∞",
                        ha="center", va="bottom", fontsize=16,
                        fontweight="bold", color="#B71C1C")

        ax.set_ylim(0, TETO_ESPERA_SEG + 80)
        ax.set_xticks(atendentes)
        ax.grid(axis="y", alpha=0.2, zorder=0)

        # ── Eixo Y direito: Nível de Serviço ──
        ax2 = ax.twinx()
        ax2.set_ylabel(f"Nível de Serviço (% em até {meta_t}s)", fontsize=11, color=cor_ns)
        ax2.tick_params(axis="y", labelcolor=cor_ns)

        ax2.plot(atend_arr, ns_arr, color=cor_ns, linewidth=2.5,
                 marker="o", markersize=5, label="Nível de Serviço", zorder=5)
        ax2.set_ylim(-5, 105)

        ax2.axhline(y=meta_ns * 100, color=cor_ns, linestyle="--",
                     alpha=0.5, linewidth=1)
        ax2.text(atend_arr[-1] + 0.3, meta_ns * 100,
                 f"Meta: {meta_ns*100:.0f}%", fontsize=8,
                 color=cor_ns, va="center")

        # ── Limiar de estabilidade ──
        ax.axvline(x=A, color="#B71C1C", linestyle=":", linewidth=2, alpha=0.7)
        ax.text(A, TETO_ESPERA_SEG + 60,
                f"← INSTÁVEL  |  Tráfego = {A:.1f} Erlangs  |  ESTÁVEL →",
                ha="center", va="top", fontsize=9, color="#B71C1C",
                fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#FFCDD2", alpha=0.9))

        ax.axvspan(atend_arr[0] - 0.5, A, alpha=0.06, color="#F44336", zorder=0)

        # ── Título ──
        ax.set_title(f'{cfg["nome"]}\n'
                      f'λ={cfg["taxa_chegada"]}/h, TMA={cfg["tma_minutos"]}min '
                      f'→ {A:.1f} Erlangs',
                      fontsize=11, fontweight="bold")

        # ── Anotação: onde atinge a meta de NS ──
        for m in varredura:
            if m["estavel"] and m["nivel_servico"] >= meta_ns:
                atend_meta = m["atendentes"]
                ax.annotate(
                    f'{atend_meta} atendentes\nnecessários p/\n{meta_ns*100:.0f}% NS',
                    xy=(atend_meta - 0.2, min(m["espera_media_seg"], TETO_ESPERA_SEG)),
                    xytext=(atend_meta + 2.5, TETO_ESPERA_SEG * 0.55),
                    fontsize=9, fontweight="bold", color="#1B5E20",
                    arrowprops=dict(arrowstyle="->", color="#1B5E20", lw=1.5),
                    ha="center",
                    bbox=dict(boxstyle="round,pad=0.3", facecolor="#C8E6C9", alpha=0.9))
                break

        # Legenda combinada
        linhas1, rotulos1 = ax.get_legend_handles_labels()
        linhas2, rotulos2 = ax2.get_legend_handles_labels()
        ax.legend(linhas1 + linhas2, rotulos1 + rotulos2, loc="center right", fontsize=8)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig("impacto_erlang_c.png", dpi=150, bbox_inches="tight")
    print("  Gráfico salvo em: impacto_erlang_c.png\n")
    plt.show()


# ─── PRINCIPAL ───────────────────────────────────────────────────────────────

def main():
    resultado_atual   = analisar(ATUAL,   DEMANDA_HORARIA)
    resultado_novo    = analisar(NOVO,    DEMANDA_HORARIA)
    resultado_ingenuo = analisar(INGENUO, DEMANDA_HORARIA)

    imprimir_relatorio(resultado_atual, resultado_novo, resultado_ingenuo)
    plotar_resultados(resultado_atual, resultado_novo, resultado_ingenuo, DEMANDA_HORARIA)
    plotar_erlang()


if __name__ == "__main__":
    main()
