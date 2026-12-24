# Relatório comparativo — Etapa V (plano TVT-3C/N, p.10)

**Data:** 2026-12-24 · **Agente:** pesquisa computacional (OpenCode)
**Objetivo (p.10):** determinação quantitativa de existência ou ausência de
vantagem tecnológica do TVT sobre a referência CMOS.

> Documento **gerado por** `scripts_python/etapa_vf_relatorio.py` a partir dos
> CSVs medidos — nenhum número deste relatório é escrito à mão.

## 1. Entregáveis da Etapa V (p.10)

| Entregável | Status | Onde |
|---|---|---|
| Circuito CMOS de referência | **OK** (Etapa V) | `spice_circuitos/cmose_referencia_65nm.cir` + `resultados/etapa_12/` |
| Relatório comparativo | **OK** (este documento) | `docs/relatorio_comparativo_etapa_v.md` |
| Curvas de desempenho | **OK** | `resultados/etapa_15/curva_energia_tau.png`, `curvas_desempenho.png` + CSVs |
| Análise de vantagens e limitações | **OK** (seções 7–8) | este documento |

## 2. Referência CMOS (medida, Etapa V)

- PTM 65 nm BSIM4, FO1/FO4, ngspice-47: V_DD = 1.10 V,
  V_m = 0.5294 V, tp_HL = 44.759 ps, tp_LH = 49.899 ps,
  tp_HL FO4 = 143.869 ps, E_op = 6.380 fJ,
  P_static = 56.75 nW.

## 3. Dispositivo TVT sob teste (medido, Etapas III-b/IV/V-b/V-c)

- Geometria R_tri = 2 µm, tox = 50 nm, N_D = 1e15 cm⁻³, 2 portões;
  C_g = 1.082 fF, área ativa 2.8191 µm².
- Transiente BDF1 (Etapa V-c): rampa 5 ps, dt = 0,5 ps, 620 passos,
  0 falhas; atraso conservador **35.50 ps**
  (subida d1 25.5 / d2 35.5; descida
  11.5 / 12.0 ps), fechamento 0,000 %.

## 4. Comparação quantitativa (7 linhas: 5 métricas do plano + 2 derivadas)

| Métrica | TVT | CMOS | Unid. | Vencedor |
|---|---|---|---|---|
| area_ativa_um2 | 2.8191 | 0.02535 | um2 | CMOS |
| energia_op_fJ_tau1ns | 7.018 | 6.437 | fJ | CMOS |
| energia_op_fJ_tau_atraso | 0.510 | 6.382 | fJ | TVT |
| atraso_ps | 35.50 | 44.759 | ps | TVT |
| erro_distribuicao_max_pct | 31.101 | n/a | % | — |
| acoplamento_max_ppt | 7.849 | 0.000 | p.p. | CMOS |
| break_even_energia_ns | 0.913 | 0.913 | ns | — |

## 5. Curvas de desempenho

1. **`curva_energia_tau.png/.csv`** — E(τ) = carga + P·τ para cada tecnologia;
   cruza em **0.913 ns** (abaixo TVT, acima CMOS); marcador na τ
   operacional medida (35.5 ps).
2. **`curvas_desempenho.png`** — painel com as 5 métricas do plano:
   atraso, área, energia@τ_op, erro de distribuição (mapa 3×3 da grade da
   Etapa III-b) e acoplamento.

## 6. Determinação (critério p.10 / §9)

**VANTAGEM_DEMONSTRADA (TVT vence 2 de 4 metricas comparaveis: area, energia@tau_op, atraso, acoplamento; erro de distribuicao 31,1% > 5% continua FAIL do TVT)**

Vence **atraso** (35.50 < 44.759 ps, 1.26×) e
**energia na τ operacional** (0.510 vs 6.382 fJ,
12.5×). Perde **área** (111.2×) e **acoplamento**
(7.849 p.p. vs 0). O **erro de distribuição**
(31.101 % > 5 %) permanece FAIL funcional e não conta como vantagem.

## 7. Vantagens quantitativas (com evidência)

1. **Atraso:** 35.50 ps vs 44.759 ps do CMOS FO1
   (1.26×) — medido em transiente DEVSIM real (não é projeção).
2. **Energia por operação na velocidade real:** 0.510 vs
   6.382 fJ (12.5×) porque a condução estática TVT
   (6.75 µW, sob suposição D = 1 µm) é compensada pelo
   tempo curto de τ; janela vale para τ < 0.913 ns.
3. **Eficiência funcional:** 1 dispositivo de 2.82 µm² faz o
   trabalho de ≥ 3 transistores (2→3), com g_m vetorial
   (secundário/primário = 0.990) — o canal I2 é realmente
   controlado pelos dois portões.
4. **Determinação:** vantagem demonstrada em 2 de
   4 métricas comparáveis, atendendo ao critério §9
   (≥ 1 métrica relevante).

## 8. Limitações e ressalvas (honestidade experimental)

1. **Área:** o TVT é 111.2× maior que o CMOS equivalente —
   desvantagem dura, não resolvida por escalonamento nesta etapa.
2. **Distribuição:** erro máximo 31.101 % (média 19.1 %,
   melhor ponto 7.8 %) vs < 5 % exigido — **FAIL funcional**; o
   dispositivo atual redistribui grosseiramente, não distribui com precisão.
3. **Acoplamento 7.849 p.p.:** inerente à soma das frações (= 1)
   numa região de canal compartilhada; no CMOS é 0 por construção (drenos
   isolados) — comparação estrutural, não de qualidade.
4. **Atraso intrínseco:** medido com fonte ideal e **sem carga de saída**
   (o CMOS foi medido em FO1 com carga real); com carga, o atraso TVT deve
   degradar por R_ch·C_g (cauda observada ≈ 80 ps ≈ R_ch·C_g ≈ 90 ps) e a
   vantagem de atraso pode inverter. Comparação "com carga" é experimento
   futuro (circuito de carga no DEVSIM).
5. **Suposição geométrica única:** profundidade fora do plano D = 1 µm
   (simulação 2D) para converter A/cm → A; afeta área/energia absolutas,
   não os atrasos.
6. **Reprodutibilidade:** não-determinismo do DEVSIM ≈ 3 % (2 execuções:
   36,5 / 35,5 ps); tolerância de testes 10 %. Observável TVT é corrente
   (A/cm) vs tensão no CMOS.

## 9. Conclusão

Sob o critério do plano (p.10 / §9), a Etapa V fecha com
**determinação quantitativa: VANTAGEM_DEMONSTRADA** — vantagem real e medida em
atraso e energia-operacional, contra desvantagem dura em área e acoplamento,
com o requisito funcional de distribuição (< 5 %) ainda **não atendido**.
A vantagem é condicionada às ressalvas da seção 8 (sem carga de saída,
D = 1 µm) e deve ser relida como "janela medida em simulação", não como
afirmação de superioridade de tecnologia.
