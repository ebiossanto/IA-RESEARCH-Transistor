# Modelo final da arquitetura — Transistor Trifásico Bio-Inspirado (TVT)

**Data:** 2026-12-24 · **Consolidação:** Etapa VI (plano TVT-3C/N, p.11)
**Fonte:** todos os valores de `resultados/etapa_01..16` (CSVs medidos).

## 1. Princípio de operação

Núcleo triangular duplo (Reuleaux, arquitetura Wankel / F₁-ATPase) com
**2 portões** (Vx, Vy) e **3 drenos** (I0, I1, I2). A corrente de entrada
divide-se pelos 3 canais em região compartilhada: as frações
frac_k = I_k/ΣI somam 1 por construção (conservação medida =
7.269e-16 em unidades relativas). O campo
dos portões redistribui a corrente entre os canais — o dispositivo
computa uma **distribuição analógica** endógena (aproximação grosseira de
softmax, Etapa III-b).

## 2. Geometria e parâmetros finais

| Parâmetro | Valor | Fonte |
|---|---|---|
| Raio do triângulo R_tri | 2 µm | deck III-b |
| Espessura do óxido tox | 50 nm (HfO₂) | deck III-b |
| Doping N_D | 1e15 cm⁻³ | deck III-b |
| Profundidade D (2D → 3D) | 1 µm | **ASSUMIÇÃO** Etapa V-b |
| Tensão de condução V_src | 0,5 V | Etapa V-b |
| Grade dos portões | 0 / 0,25 / 0,5 V (3×3) | Etapa III-b |
| Carga de portão C_g | 1.082 fF | derivada (âncoras V-b) |
| Área ativa | 2.8191 µm² | comparativo V-b |
| V_DD da referência CMOS | 1.10 V | PTM 65 nm (Etapa V) |

## 3. Equações do modelo

- **Correntes:** I_k = I_k(Vx, Vy), k ∈ {0,1,2}; Σ I_k = I_src.
- **Frações:** frac_k = I_k / ΣI_j.
- **Referência softmax:** frac_k ≈ exp(β·v_k) / Σ exp(β·v_j) com
  β ajustado = 1.000 V⁻¹ (Etapas III/III-b).
- **Matriz transcondutância** (medida no ponto (0,25; 0,25) V, S/cm):
| Canal | dI/dVx (S/cm) | dI/dVy (S/cm) |
|---|---|---|
| I0_Acm | -2.588260e-03 | 2.116502e-02 |
| I1_Acm | 2.194527e-02 | -2.499964e-03 |
| I2_Acm | 1.463634e-02 | 1.448556e-02 |
- **Energia por operação:** E(τ) = 2·½·C_g·V_src² + V_src·I_src·D·τ
  (fórmula documentada na Etapa V-b; P_cond = 6.748 µW
  sob a única suposição D = 1 µm).
- **Atraso:** tp = t50(pós-feedthrough) − 2,5 ps (definição da Etapa V-c;
  feedthrough = pico 7.8876e-02 A/cm @ 5.0 ps).

## 4. Modelo comportamental final (interpolação bilinear)

Especificação: I_k(Vx,Vy) interpolado bilinearmente sobre a grade 3×3 da
Etapa III-b (`curvas_ik.py` → `curvas_ik.csv`), com clamp nas bordas
[0; 0,5]². É um **modelo comportamental, não TCAD** — serve ao
demonstrador e às previsões de circuito, não substitui o DEVSIM.

Validação (KPIs da Etapa VI, `kpis_demonstrador_vi.csv`):

| Verificação | Valor | Critério | Status |
|---|---|---|---|
| Exatidão nodal (9 pontos) | 0.000e+00 A/cm | < 1e-12 | PASS |
| Conservação das frações | 5.551e-17 | < 1e-9 | PASS |
| Jacobiano vs DEVSIM | 8.546 % | < 15 % | PASS |
| Desvio vs softmax recalculado | 31.101 % | = III-b (±0,01) | PASS |

## 5. Regime e limites operacionais

- Faixa dos portões: 0 a 0,5 V (grade medida); extrapolação fora da
  grade é clamp (não há dado).
- Feedthrough capacitivo no degrau (pico 7.8876e-02 A/cm @ 5.0 ps)
  — não é chaveamento; extraído antes do t50.
- Swing mínimo para medir atraso: 5 % (canal d0 ficou de fora: ~2 %).
- Não-determinismo do DEVSIM ≈ 3 % (2 execuções do transiente:
  36,5 / 35,5 ps); tolerância de testes 10 %.
- **Sem carga de saída** nos atrasos (fonte ideal) — ver ressalvas.

## 6. Identidade energético/temporal final

| Grandeza | Valor | Fonte |
|---|---|---|
| Atraso conservador | 35.50 ps | Etapa V-c |
| Atraso CMOS FO1 (ref.) | 44.759 ps | Etapa V |
| Energia/avaliação TVT (τ op.) | 0.510 fJ | Etapa V-b |
| Energia/operação CMOS | 6.380 fJ | Etapa V |
| Break-even de energia | 0.913 ns | Etapa V-b |
| Latência/avaliação | 35.50 ps | Etapa V-c |

## 7. Determinação final (plano p.10 / §9)

**VANTAGEM_DEMONSTRADA (TVT vence 2 de 4 metricas comparaveis: area, energia@tau_op, atraso, acoplamento; erro de distribuicao 31,1% > 5% continua FAIL do TVT)**

Condições: distribuição < 5 % **não** atendida (31.101 %);
área 111.2× a favor do CMOS; atraso
medido sem carga de saída. A vantagem é uma **janela medida em simulação**,
condicionada às ressalvas do relatório técnico completo.
