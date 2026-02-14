# Impacto da Mudança de Escala na Operação da Loja

## 1. O problema

Uma loja funciona **12 horas por dia**, **7 dias por semana** (por exemplo, das 8h às 20h). A cada hora, precisamos de **8 funcionários** no piso de atendimento para dar conta da demanda. Essa é a nossa **curva de demanda**:

| 8h | 9h | 10h | 11h | 12h | 13h | 14h | 15h | 16h | 17h | 18h | 19h |
|:--:|:--:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
|  8 |  8 |  8  |  8  |  8  |  8  |  8  |  8  |  8  |  8  |  8  |  8  |

Hoje, os funcionários trabalham **6 horas por dia, 6 dias por semana**, com **1 dia de folga**. A mudança exige que passem a trabalhar **8 horas por dia, 5 dias por semana**, com **2 dias de folga**.

A pergunta é simples: **quantos funcionários precisamos agora e como isso afeta a operação?**

---

## 2. A escala atual funciona perfeitamente

Com turnos de 6 horas em uma loja de 12 horas, os turnos se **encaixam perfeitamente**, sem sobreposição:

- **Turno 1:** 8h às 14h (6 horas)
- **Turno 2:** 14h às 20h (6 horas)

$$
6\text{h} + 6\text{h} = 12\text{h} \quad \text{(cobertura completa, zero sobreposição)}
$$

Cada turno precisa de 8 funcionários, então **16 vagas de turno por dia**. Como cada funcionário trabalha 6 dias por semana, o quadro total necessário é:

$$
\text{Vagas semanais} = 16 \times 7 = 112
$$

$$
\text{Funcionários} = \left\lceil \frac{112}{6} \right\rceil = \left\lceil 18{,}67 \right\rceil = 19
$$

Resultado: **19 funcionários**, cada um trabalhando **36 horas/semana** (6h × 6 dias), com **eficiência próxima de 100%** — quase nenhuma hora paga desperdiçada.

---

## 3. A nova escala: por que turnos de 8h criam um problema

Aqui está o ponto-chave que muita gente não percebe:

> **Turnos de 8 horas não cabem em uma janela de 12 horas sem sobreposição.**

Se a loja abre por 12 horas e cada turno dura 8 horas, o segundo turno precisa começar **antes** do primeiro acabar. A única forma de cobrir todo o horário é com **sobreposição**:

- **Turno 1:** 8h às 16h (8 horas)
- **Turno 2:** 12h às 20h (8 horas)
- **Sobreposição:** 12h às 16h (4 horas)

$$
8\text{h} + 8\text{h} = 16\text{h de trabalho pago, mas a loja só precisa de 12h de cobertura}
$$

Isso gera uma diferença de **4 horas por turno** onde dois turnos estão simultaneamente ativos. Mas a demanda continua sendo 8 funcionários por hora — **não 16**.

### O impacto hora a hora

| Período | Turnos ativos | Funcionários presentes | Demanda | Situação |
|:--------|:--------------|:----------------------:|:-------:|:--------:|
| 8h–12h  | Apenas Turno 1  | 8 | 8 | ✓ OK |
| **12h–16h** | **Turno 1 + Turno 2** | **16** | **8** | **⚠ 8 pessoas sobrando** |
| 16h–20h | Apenas Turno 2  | 8 | 8 | ✓ OK |

Durante 4 horas por dia, temos **8 funcionários a mais do que precisamos**. Isso representa:

$$
\text{Desperdício diário} = 8 \text{ func.} \times 4 \text{ horas} = 32 \text{ funcionário-horas/dia}
$$

### Quantos funcionários precisamos?

Cada turno continua precisando de 8 pessoas (para cobrir as horas em que é o único turno ativo), totalizando **16 vagas de turno por dia**. Agora, cada funcionário trabalha apenas 5 dias:

$$
\text{Vagas semanais} = 16 \times 7 = 112
$$

$$
\text{Funcionários} = \left\lceil \frac{112}{5} \right\rceil = \left\lceil 22{,}4 \right\rceil = 23
$$

### Comparação direta

| Métrica | Escala Atual | Nova Escala | Variação |
|:--------|:-----------:|:-----------:|:--------:|
| Total de funcionários | 19 | 23 | **+4 (+21%)** |
| Horas/funcionário/semana | 36h | 40h | +4h |
| Horas pagas/semana | 684h | 920h | **+236h (+35%)** |
| Horas desperdiçadas/semana | 12h | 248h | +236h |
| Eficiência | 98,2% | 73,0% | **−25 p.p.** |

> **Resumo:** precisamos de 4 funcionários a mais, pagamos 236 horas a mais por semana, e a eficiência cai de 98% para 73%. A causa é a sobreposição forçada dos turnos.

---

## 4. Desmontando o argumento "96 ÷ 8 = 12 funcionários"

Alguém pode argumentar:

> *"A demanda é 8 funcionários × 12 horas = 96 funcionário-horas por dia. Se cada pessoa trabalha 8 horas, basta 96 ÷ 8 = 12 funcionários."*

Esse raciocínio tem **dois erros graves**.

### Erro #1 — Geometria dos turnos

Os 12 funcionários precisam ser distribuídos em dois turnos sobrepostos. A divisão mais equilibrada é 6 + 6:

| Período | Funcionários presentes | Demanda | Resultado |
|:--------|:----------------------:|:-------:|:---------:|
| 8h–12h  | 6 | 8 | **✗ Faltam 2** |
| 12h–16h | 12 | 8 | ⚠ Sobram 4 |
| 16h–20h | 6 | 8 | **✗ Faltam 2** |

Ou seja, durante **8 das 12 horas** (manhã e fim de tarde), faltam funcionários. E durante as **4 horas do meio do dia**, sobram. Temos ao mesmo tempo:

$$
\text{Déficit} = 2 \text{ func.} \times 8 \text{ horas} = 16 \text{ funcionário-horas sem cobertura/dia}
$$

$$
\text{Desperdício} = 4 \text{ func.} \times 4 \text{ horas} = 16 \text{ funcionário-horas ociosas/dia}
$$

> **Clientes sem atendimento E dinheiro desperdiçado ao mesmo tempo.**

### Erro #2 — Cobertura semanal

A loja abre 7 dias, mas cada funcionário só trabalha 5. Mesmo que 12 por dia fosse suficiente (e não é), o quadro total seria:

$$
\text{Funcionários} = \left\lceil \frac{12 \times 7}{5} \right\rceil = \left\lceil \frac{84}{5} \right\rceil = \left\lceil 16{,}8 \right\rceil = 17
$$

E como na realidade precisamos de 16 por dia (e não 12), a conta correta é **23 funcionários** — quase o dobro do que o raciocínio ingênuo sugere.

---

## 5. O efeito na fila: por que subdimensionar é um precipício

Até aqui, mostramos que faltam pessoas no piso. Mas qual é o efeito **prático** para o cliente? A teoria de filas, especificamente a **equação de Erlang C**, nos dá a resposta.

### O conceito básico

Imagine um sistema com:

- **λ (lambda):** taxa de chegada de clientes por hora
- **TMA:** tempo médio de atendimento (quanto tempo cada cliente leva para ser atendido)
- **c:** número de atendentes disponíveis

A **intensidade de tráfego** (em Erlangs) é:

$$
A = \lambda \times \frac{\text{TMA (em minutos)}}{60}
$$

Ela representa a "carga" do sistema — quantos atendentes estariam 100% ocupados se não houvesse fila.

### A regra de ouro

$$
\boxed{\text{Se } c \leq A \text{, a fila cresce infinitamente. O sistema é instável.}}
$$

Isso significa que se você tem **menos atendentes do que Erlangs de tráfego**, a fila nunca para de crescer. Não é "um pouco pior" — é **matematicamente impossível** de funcionar.

### Exemplo prático: tráfego da sua loja

Com os parâmetros da loja:

$$
\lambda = 40 \text{ clientes/hora}, \quad \text{TMA} = 10 \text{ min}
$$

$$
A = 40 \times \frac{10}{60} = 6{,}67 \text{ Erlangs}
$$

Isso significa que, no mínimo, precisamos de **7 atendentes** para que a fila não exploda. Veja o que acontece conforme variamos o número de funcionários:

| Atendentes | Ocupação | Espera média | Nível de Serviço (80% em 60s) | Situação |
|:----------:|:--------:|:------------:|:-----------------------------:|:--------:|
| 6 | 111% | **∞** | **0%** | ✗ INSTÁVEL |
| 7 | 95% | 25,8 min | 16,7% | ⚠ Quase colapsando |
| 8 | 83% | 4,0 min | 53,4% | ⚠ Abaixo da meta |
| 9 | 74% | 1,3 min | 75,2% | ⚠ Abaixo da meta |
| 10 | 67% | 31,4 seg | 87,5% | ✓ Atinge a meta |
| 12 | 56% | 5,2 seg | 97,3% | ✓ Confortável |

### O que isso significa para o cenário ingênuo

No cenário de "12 funcionários" divididos 6+6, durante 8 horas do dia temos apenas **6 atendentes**. Com 6,67 Erlangs de tráfego e 6 atendentes:

$$
\text{Ocupação} = \frac{6{,}67}{6} = 111\% \quad \Rightarrow \quad \text{FILA INFINITA}
$$

> Não é uma degradação gradual. É um precipício. Com 6 atendentes, a fila simplesmente **não para de crescer**. Cada cliente que chega encontra mais gente na fila do que o anterior. Em poucas horas, a situação é incontrolável.

Enquanto isso, nas 4 horas do meio do dia, temos 12 atendentes — mais do que o necessário. Então temos ao mesmo tempo **fila infinita na abertura e no fim do dia** e **pessoas ociosas no meio do dia**. O pior dos dois mundos.

---

## 6. Resumo executivo

| | Escala Atual | Nova Escala (correta) | Argumento Ingênuo |
|:---|:---:|:---:|:---:|
| **Turno** | 6h/dia, 6 dias | 8h/dia, 5 dias | 8h/dia, 5 dias |
| **Funcionários** | **19** | **23** | ~~12~~ (na verdade 17) |
| **Horas pagas/semana** | 684h | 920h | 680h |
| **Cobertura** | ✓ Perfeita | ✓ Completa (com excesso) | ✗ 8h subdimensionadas |
| **Fila (horas de pico)** | Controlada | Controlada | **∞ (colapso)** |

### As três lições

1. **Turnos de 8h não cabem em 12h sem sobreposição.** A diferença de 4 horas entre turno e jornada da loja gera inevitavelmente um excesso de pessoal no meio do dia. Isso é uma consequência geométrica, não uma questão de gestão.

2. **O cálculo "96 ÷ 8 = 12" ignora duas restrições do mundo real:** a impossibilidade de encaixar os turnos sem sobreposição e a necessidade de cobrir 7 dias com funcionários que trabalham apenas 5.

3. **Subdimensionar perto do limite não é "um pouco pior" — é catastrófico.** A equação de Erlang C mostra que, abaixo de um limiar crítico, a fila de espera vai para o infinito. O cenário ingênuo coloca a operação nessa zona de colapso durante a maior parte do dia.

---

## Apêndice A — Fórmula de Erlang C

A equação de Erlang C calcula a probabilidade de que um cliente que chega precise esperar na fila (ou seja, todos os atendentes estão ocupados). É o modelo padrão usado em dimensionamento de call centers, lojas, filas de serviço e qualquer sistema com múltiplos servidores paralelos.

### Parâmetros

| Símbolo | Significado |
|:-------:|:------------|
| \( \lambda \) | Taxa de chegada de clientes (clientes por hora) |
| \( \mu \) | Taxa de atendimento por atendente (clientes por hora por atendente) |
| \( \text{TMA} \) | Tempo médio de atendimento \( = 1/\mu \) |
| \( A \) | Intensidade de tráfego em Erlangs \( = \lambda / \mu = \lambda \times \text{TMA} \) |
| \( c \) | Número de atendentes |
| \( \rho \) | Ocupação \( = A / c \) |

### A fórmula

A probabilidade de espera (Erlang C) é:

$$
E_C(c, A) = \frac{\dfrac{A^c}{c!} \cdot \dfrac{c}{c - A}}{\displaystyle\sum_{k=0}^{c-1} \frac{A^k}{k!} + \frac{A^c}{c!} \cdot \frac{c}{c - A}}
$$

Esta fórmula só é válida quando \( c > A \) (o sistema é estável). Quando \( c \leq A \), a ocupação é ≥ 100% e a fila cresce indefinidamente.

### Métricas derivadas

A partir de \( E_C(c, A) \), calculamos:

**Tempo Médio de Espera (TME):**

$$
\text{TME} = \frac{E_C(c, A)}{c \cdot \mu - \lambda}
$$

É o tempo médio que um cliente espera na fila antes de ser atendido. Quando \( c \) se aproxima de \( A \), esse valor tende ao infinito.

**Nível de Serviço (NS):**

$$
\text{NS}(t) = 1 - E_C(c, A) \cdot e^{-(c \cdot \mu - \lambda) \cdot t}
$$

É a probabilidade de que um cliente seja atendido dentro de \( t \) segundos. Tipicamente, a meta é algo como "80% dos clientes atendidos em até 60 segundos".

**Tamanho Médio da Fila:**

$$
L_q = \lambda \times \text{TME}
$$

É a quantidade média de pessoas esperando na fila em qualquer momento (pela Lei de Little).

### Por que é não-linear

O comportamento mais importante de Erlang C é que as métricas **não degradam linearmente**. Tirar 1 atendente quando você tem 15 quase não faz diferença. Tirar 1 atendente quando você tem 7 (com 6,67 Erlangs de tráfego) faz a fila ir para o infinito.

Esse comportamento de "precipício" é o que torna o dimensionamento tão crítico — e é exatamente por isso que o cálculo ingênuo de "96 ÷ 8 = 12" é tão perigoso.

---

## Apêndice B — Equações de dimensionamento de escala

### Cálculo do quadro de funcionários

Dado:
- \( V \) = vagas de turno necessárias por dia (ex: 16)
- \( D \) = dias que a loja opera por semana (ex: 7)
- \( d \) = dias que cada funcionário trabalha por semana (ex: 5 ou 6)

$$
\text{Total de funcionários} = \left\lceil \frac{V \times D}{d} \right\rceil
$$

O símbolo \( \lceil \cdot \rceil \) representa o **teto** (arredondamento para cima), pois não é possível contratar uma fração de pessoa.

### Cálculo das horas de sobreposição

Dado:
- \( T \) = duração do turno (horas)
- \( L \) = horas de funcionamento da loja

Se \( 2T > L \) (dois turnos não cabem sem sobreposição):

$$
\text{Sobreposição} = 2T - L
$$

No nosso caso:

$$
\text{Sobreposição} = 2 \times 8 - 12 = 4 \text{ horas}
$$

### Cálculo do desperdício por sobreposição

$$
\text{Desperdício diário} = \text{funcionários por turno} \times \text{horas de sobreposição}
$$

No nosso caso, com 8 funcionários por turno e 4h de sobreposição, o excesso é de 8 pessoas durante 4 horas, mas a demanda nessas horas é coberta por apenas um turno. Portanto:

$$
\text{Funcionários excedentes na sobreposição} = (8 + 8) - 8 = 8
$$

$$
\text{Desperdício} = 8 \times 4 = 32 \text{ funcionário-horas/dia}
$$

### Eficiência

$$
\text{Eficiência} = \frac{\text{Horas de demanda}}{\text{Horas pagas}} \times 100\%
$$

Escala atual:

$$
\text{Eficiência} = \frac{672}{684} \times 100\% = 98{,}2\%
$$

Nova escala:

$$
\text{Eficiência} = \frac{672}{920} \times 100\% = 73{,}0\%
$$
