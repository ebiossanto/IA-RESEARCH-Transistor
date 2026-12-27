# Plano de fabricação — CONDICIONADO (não autorizado ainda)

**Data:** 2026-12-27 · **Etapa VI** (plano p.11: "plano de fabricação,
**caso os resultados justifiquem**").

## 1. Veredito

**Determinação vigente (p.10 / §9): VANTAGEM_DEMONSTRADA**
(2 de 4 métricas comparáveis) — insuficiente, por
si só, para autorizar fabricação: os gates abaixo exigem mais.

> **CONDICIONADO — os resultados ATUAIS NÃO justificam fabricação.**
>
> Motivos: (1) gates G1, G2, G3 abertos — tp com carga 44107.81 ps > 44.759 ps (CMOS FO1): a vantagem de atraso medida **sem carga de saída** inverte com carga real, área 111.2× a favor do CMOS e 2D com D assumida; (2) **G0 FECHADO** na Fase B
> (3.380 % < 5 %, geometria fonte-central + fiação g_j = −0,3·v_j−1;
> base III-b = 31.101 % — registro
> histórico do requisito funcional).
>
> Este documento é o **plano condicional**: só se executa se os gates
> G0–G3 abaixo forem todos atendidos em simulação.

## 2. Gates de decisão (critérios numéricos de saída)

| Gate | Objetivo | Critério de saída | Valor atual | Status |
|---|---|---|---|---|
| **G0** | Distribuição precisa | erro máx. < 5 % em TODOS os pontos da grade | 3.380 % (Fase B; III-b = 31.101 %) | **FECHADO** |
| **G1** | Atraso com carga | tp TVT com carga de saída < 44.759 ps (CMOS FO1) | 44107.81 ps (C_load = 10 fF; sem carga: 35.50 ps) | **ABERTO** |
| **G2** | Área competitiva | razão área TVT/CMOS ≤ 10 (meta proposta, a validar) | 111.2× | **ABERTO** |
| **G3** | Vantagem consolidada | ≥ 3 de 4 métricas com vantagem + G0 cumprido | 2/4, G0 cumprido | **ABERTO** |

Só com **G0–G3 fechados** o plano passa de CONDICIONADO para
**AUTORIZADO** (estudo de fabricação/foundry).

## 3. Frentes de trabalho antes de qualquer fabricação (por gate)

- **G0 — FECHADO (Fase B, 2026-12-27):** geometria fonte-central simétrica
  (r_src = 0,15·R_tri, 3 faixas HfO₂, uma por lado) + fiação
  g_j = −0,3·v_j−1 → erro 3.380 %, piso 0,060 %, β = 0,900.
  Riscos residuais: o ganho de fiação 0,3 reduz o G_m (~9× vs fiação
  unitária) e a tolerância de borda/etching (item 2 abaixo) ainda não
  foi variada contra o gate.
- **G1 — ABERTO (Etapa G1, 2026-12-27):** carga FO1 de 10 fF (idêntica ao
  bench CMOS) anexada ao dreno d2 como nó flutuante (equilíbrio I_d2 = 0;
  fonte real V_S = 0,5 V pelo canal) → tp_HL
  4382.31 ps · tp_LH
  44107.81 ps → conservador 44107.81 ps.
  INVERTE com carga real: a corrente de carga do TVT (~µA com N_D = 1e15) é ~100× menor que a do NMOS FO1 do PTM 65 nm → τ do nó em ns. Próximos: estágio de saída com pull-down ativo, portões radiais (Fase C) ou reposicionamento como primitiva analógica de controle vetorial.
- **G2 — dimensionalidade:** estimar D realista e/ou migrar para 3D
  (malha 3D DEVSIM); revisar suposição D = 1 µm.
- **G3 — consolidação:** re-executar `etapa_vb_comparacao.py` com os
  novos dados e reemitir determinação.

## 4. Opções tecnológicas a avaliar (PROPOSTAS — revisão de literatura pendente)

Marcadas como perguntas de projeto, não como decisões:

1. **SOI / filme fino** para confinamento vertical do núcleo triangular?
2. **Etching anisotrópo** para o contorno Reuleaux — qual tolerância de
   borda o G0 aceita?
3. **High-k (HfO₂) vs SiO₂** no óxido de porta — E_ox atual com margem
   17,6× (Etapa IV-b) sugere folga para afinar tox e ganhar controle?
4. **Portões laterais** reforçam o controle vetorial (g_m sec/prim
   atual 0,99) sem aumentar acoplamento?
5. Contato do dreno: a singularidade E ~ h⁻¹ (Etapa IV-c) exige
   raio de contato específico?

## 5. Regra de parada

Nenhuma decisão de fabricação (foundry, máscara, PDK) é tomada enquanto
qualquer gate G0–G3 estiver aberto (hoje: G1, G2, G3).
Reavaliação: a cada ciclo de simulação que fechar um gate, atualizando
este documento e `kpis_entregaveis_vi.csv`.

## 6. Critério de sucesso do plano condicional

**AUTORIZADO** ⇔ G0 (erro < 5 %) **E** G1 (tp com carga < 44.759 ps)
**E** G3 (≥ 3/4 métricas). Caso contrário: **CANCELADO/REDIRECIONADO** —
o dispositivo é reposicionado como primitiva analógica de controle
vetorial (não como distribuidor softmax de precisão).
