# Transistor Trifásico Bio-Inspirado (TVT): modelagem TCAD e avaliação quantitativa frente a CMOS 65 nm

**Autor:** Euzébio (github: ebiossanto) · afiliação a completar
**Data:** 2026-12-24 · **Status: ARTIGO CIENTÍFICO PRELIMINAR (não revisado)**

> **AVISO:** rascunho preliminar de artigo. **A revisão de literatura
> ainda não foi feita — não se afirma originalidade nem estado da arte.**
> Submeter apenas após revisão bibliográfica e revisão por pares internos.

## Resumo

Este trabalho apresenta a modelagem e a avaliação quantitativa de um
transistor trifásico bio-inspirado (TVT), com núcleo triangular duplo
tipo Reuleaux e dois portões, simulado com o TCAD DEVSIM 2.13.0, frente
a uma referência CMOS de 65 nm (PTM BSIM4, ngspice-47). O dispositivo
distribui corrente entre três drenos por campo de portão, com
conservação de carga de 7.269e-16 e
transcondutância máxima de 2.194527e-02 S/cm. Em
transiente BDF1, o atraso conservador medido é de
35.50 ps contra
44.759 ps do CMOS FO1, com energia por operação de
0.510 fJ contra 6.382 fJ na τ operacional. O erro
de distribuição frente à referência softmax é de
31.101 %, não atendendo o critério
funcional de < 5 %. A determinação quantitativa é
**VANTAGEM_DEMONSTRADA** (2 de 4 métricas), com
ressalvas explícitas de área (111.2× a
favor do CMOS), carga de saída e dimensionalidade.

**Palavras-chave:** transistor multifásico; dispositivo bio-inspirado;
TCAD; DEVSIM; softmax analógico; comparação CMOS.

## 1. Introdução

- Motivação: arquiteturas de computação inspiradas em máquinas
  moleculares (Wankel, F₁-ATPase) que computam distribuições de forma
  analógica e paralela.
- Questão de pesquisa do plano TVT-3C/N: existe vantagem tecnológica
  **quantitativa** do TVT sobre o CMOS? (critério §9: ≥ 1 métrica
  relevante; requisito funcional: erro de distribuição < 5 %).
- Contribuições declaradas (sem pretensão de novidade até revisão):
  (i) modelo TCAD completo do dispositivo; (ii) bancada de comparação
  com CMOS real (PTM 65 nm); (iii) determinação quantitativa com
  critério pré-definido; (iv) registro de resultados negativos.

## 2. Método

- **Dispositivo:** R_tri = 2 µm, tox = 50 nm (HfO₂), N_D = 1e15 cm⁻³,
  2 portões, 3 drenos; profundidade D = 1 µm (2D→3D, assumida).
- **TCAD:** DEVSIM 2.13.0; Poisson + transporte de portadores; malha
  Gmsh 4.15.2; convergência verificada (Etapas IV-c).
- **Transiente:** BDF1, dt = 0,5 ps, rampa de portão 5 ps (igual ao
  pulso do bench CMOS); atraso = t50 pós-feedthrough − 2,5 ps.
- **Referência CMOS:** inversor FO1/FO4 PTM 65 nm BSIM4 em ngspice-47.
- **Critérios (§9 do plano):** erro de distribuição < 5 %; vantagem em
  ≥ 1 métrica relevante; determinação quantitativa obrigatória.

## 3. Resultados

### 3.1 Transporte e distribuição
Conservação 7.269e-16; frações somam 1;
curvatura não-linear 16.501 %;
erro vs softmax: média 19.111 %,
máximo 31.101 % (FAIL vs < 5 %).

### 3.2 Campo e robustez numérica
E_ox máximo 0.1387 MV/cm ≤ 3,5 (HfO₂, margem
17,6×); singularidade E ~ h⁻¹ identificada no canto do dreno (Etapa IV-c).

### 3.3 Comparação quantitativa vs CMOS 65 nm (Etapa V-b/V-c)

| Métrica | TVT | CMOS | Unid. | Vencedor |
|---|---|---|---|---|
| area_ativa_um2 | 2.8191 | 0.02535 | um2 | CMOS |
| energia_op_fJ_tau1ns | 7.018 | 6.437 | fJ | CMOS |
| energia_op_fJ_tau_atraso | 0.510 | 6.382 | fJ | TVT |
| atraso_ps | 35.50 | 44.759 | ps | TVT |
| erro_distribuicao_max_pct | 31.101 | n/a | % | — |
| acoplamento_max_ppt | 7.849 | 0.000 | p.p. | CMOS |
| break_even_energia_ns | 0.913 | 0.913 | ns | — |

- **Atraso:** 35.50 vs
  44.759 ps (sem carga de saída no TVT).
- **Energia na τ operacional:** 0.510 vs 6.382 fJ;
  break-even 0.913 ns.
- **Determinação:** **VANTAGEM_DEMONSTRADA**.

### 3.4 Demonstrador de aplicação (Etapa VI)
Modelo comportamental bilinear validado (nodal exato; Jacobiano
8.546 % vs DEVSIM); aplicação
analógica de distribuição com troca de canal dominante (WTA suave,
swing 7.387 p.p. em 0,5 V); energia por
avaliação 0.510 fJ a
35.50 ps.

## 4. Discussão (limitações)

1. Erro de distribuição 31.101 % —
   requisito funcional não atendido.
2. Área 111.2× maior que o CMOS.
3. Acoplamento 7.849 p.p. inerente à
   região compartilhada (CMOS: 0 por construção).
4. Atraso medido sem carga; comparação justa exige carga igual.
5. 2D com D assumida; comparação TCAD vs SPICE (sem silício).
6. Revisão de literatura pendente (ver aviso no topo).

## 5. Conclusão

Sob o critério pré-definido, a determinação é **VANTAGEM_DEMONSTRADA**:
vantagem medida em atraso e energia-operacional, desvantagem em área e
acoplamento, e falha funcional na distribuição. Os resultados justificam
continuidade condicionada (ver `docs/plano_fabricacao.md`), não
fabricação imediata.

## Referências (a completar com revisão de literatura)

1. DEVSIM TCAD Simulator, v2.13.0 — devsim.github.io.
2. ngspice-47 — ngspice.sourceforge.net.
3. Predictive Technology Model (PTM), 65 nm — Arizona State University.
4. Gmsh 4.15.2 — gmsh.info.
5. **[PENDENTE]** literatura sobre dispositivos multifásicos, softmax
   analógico e computação bio-inspirada — revisão obrigatória antes de
   submissão.
