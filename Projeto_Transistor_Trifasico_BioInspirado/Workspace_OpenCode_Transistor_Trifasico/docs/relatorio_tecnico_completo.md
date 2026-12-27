# Relatório técnico completo — Projeto Transistor Trifásico Bio-Inspirado

**Data:** 2026-12-27 · **Escopo:** etapas I a VI do plano de pesquisa
TVT-3C/N (meses 1–12) · **Consolidação:** Etapa VI.

> Documento gerado por `scripts_python/etapa_vi_consolidacao.py` a partir
> dos CSVs medidos em `resultados/etapa_01..16`.

## 1. Sumário executivo

- **Determinação final (p.10 / §9): VANTAGEM_DEMONSTRADA** — o TVT vence
  2 de 4 métricas comparáveis vs CMOS 65 nm:
  atraso (35.50 vs 44.759 ps) e
  energia na τ operacional (0.510 vs 6.382 fJ).
- **Requisito funcional NÃO atendido:** erro de distribuição
  31.101 % > 5 % (§9) — FAIL registrado,
  não oculto.
- Áreas de trabalho concluídas: roteiro de validação (I), eletrostática
  1D (II), transporte TCAD (III/III-b), otimização e campo (IV/IV-b/IV-c),
  referência CMOS e comparação quantitativa (V/V-b/V-c/V-f), aplicações e
  consolidação (VI).

## 2. Mapa das etapas

| Etapa | Pasta | Script | Resultado-chave | KPIs |
|---|---|---|---|---|
| I | etapa_01..05 | Roteiro T-01..T-05 (auditoria/reprodução) | THD 0.0822 % · PsW −76.47 % · E_max 0.0024 MV/cm | 7P/0F/15I |
| II | etapa_06 | etapa_ii_devsim_pilha.py (Poisson 1D) | Poisson 1D vs analítico: erro E_ox máx 1.5433 % | sem CSV de KPI (validação na chave) |
| III | etapa_07 | etapa_iii_transporte.py | conservação 7.436e-16 · Gm_max 1.139510e-01 S/cm | 3P/0F/3I |
| III-b | etapa_08 | etapa_iiib_portas_isoladas.py | desvio softmax 31.101 % (FAIL) · Gm 2.194527e-02 S/cm | 6P/1F/2I |
| IV | etapa_09 | etapa_iv_otimizacao.py | 13/13 configs convergentes | 9P/0F/1I |
| IV-b | etapa_10 | etapa_ivb_campo.py | E_ox 0.1387 MV/cm (≤ 3,5 HfO₂) PASS | 4P/0F/2I |
| IV-c | etapa_11 | etapa_ivc_convergencia.py | SINGULARIDADE · h/2 no canto | 2P/0F/4I |
| V | etapa_12 | etapa_v_cmose.py (ngspice PTM 65 nm) | tp_HL FO1 44.759 ps · E_op 6.380 fJ | 6P/0F/4I |
| V-b | etapa_13 | etapa_vb_comparacao.py | 7 métricas · determinação VANTAGEM_DEMONSTRADA | 1P/1F/6I |
| V-c | etapa_14 | etapa_vc_atraso.py (transiente BDF1) | atraso conservador 35.50 ps PASS | 4P/0F/8I |
| V-f | etapa_15 | etapa_vf_relatorio.py | 4/4 entregáveis da Etapa V | 5P/1F/2I |
| VI | etapa_16 | etapa_vi_demonstrador.py + etapa_vi_consolidacao.py | demonstrador + modelo final + artigo + plano (esta etapa) | 4P/1F/4I |

## 3. Indicadores consolidados

| Indicador | Valor | Critério | Status | Fonte |
|---|---|---|---|---|
| THD fase A (T-01) | 0.0822 % | < 1.0 (roteiro) / < 2.0 (AGENTS) | PASS | etapa_01 |
| Redução PsW bio-assimétrica | 76.47 % | >= 75 (roteiro) / >= 70 (AGENTS) | PASS | etapa_02 |
| E_max nos vértices | 0.0024 MV/cm | <= 3.5 (HfO2) | PASS | etapa_03 |
| T_max de operação | 328.77 K (55.62 C) | < 398.15 K (125 C) | PASS | etapa_04 |
| ΔV regenerativo | 0.02198 V | > 0 (regenerativo) | PASS | etapa_05 |
| Gm máximo do TVT | 2.194527e-02 | > 0 (portao ativo) | PASS | etapa_08 |
| Curvatura não-linear | 16.501 | > 5 (ruido < 4%) | PASS | etapa_08 |
| Erro de distribuição (máx.) | 31.101 | < 22.6 (Etapa III) | FAIL | etapa_08 |
| E_ox máximo no dielétrico | 0.1387 | <= 3,5 (HfO2) | PASS | etapa_10 |
| Área TVT/CMOS | 111.2 | INFO (menor vence: CMOS) | INFO | etapa_13 |
| Break-even de energia | 0.913 | INFO (tau<BE: TVT | tau>BE: CMOS) | INFO | etapa_13 |
| C_g do TVT | 1.082 | e_g/V_SRC^2 (formula da V-b); log V-b = 1.084 fF | INFO | etapa_15 |
| Atraso CMOS FO1 | 44.759 | > 0 e < 50 ps | PASS | etapa_12 |
| Energia/operação CMOS | 6.380 | < 100 fJ (ramo FO1: E_ciclo/2, sem carga FO4) | PASS | etapa_12 |
| Atraso TVT (conservador) | 35.50 | max dos canais/bordas; fonte da Etapa V-b | INFO | etapa_14 |
| Jacobiano bilinear vs DEVSIM | 8.546 | < 15 (bilinear 3x3 vs derivada pontual DEVSIM; ruído ~4%) | PASS | etapa_16 |
| Energia/avaliação TVT | 0.510 | INFO: E na τ operacional (Etapa V-b, com carga pendente) | INFO | etapa_16 |

## 4. Falhas registradas (resultados negativos — não ocultados)

| Fonte | KPI | Valor | Critério |
|---|---|---|---|
| etapa_08 | softmax_desvio_max_pct | 31.101 | < 22.6 (Etapa III) |
| etapa_13 | erro_distribuicao_max_pct | 31.101 | < 5 (plano §9, sucesso funcional) |
| etapa_15 | erro_distribuicao_max_pct | 31.101 | < 5 (plano §9, segue FAIL do TVT) |
| etapa_16 | erro_distribuicao_max_pct | 31.101 | < 5 (plano §9, sucesso funcional) |
| etapa_19 | atraso_com_carga_conservador_ps | 44107.81 | max(tp_HL, tp_LH) com C_load = 10 fF; gate G1 [plano §9] |
| etapa_19 | vantagem_atraso_com_carga_vs_cmose | TVT 44107.8 vs CMOS 44.8 ps | tp com carga < tp_HL CMOS FO1 (44.759 ps) |

A falha estrutural é o **erro de distribuição** (> 5 % exigido): mesma
raiz em III-b, V-b, V-f e VI — é o requisito funcional não atendido pelo
dispositivo atual.

## 5. Entregáveis do plano

| Etapa | Entregáveis | Status |
|---|---|---|
| V (p.10) | CMOS ref. + relatório + curvas + análise | **4/4** (`kpis_etapa_vf.csv`) |
| VI (p.11) | modelo final + relatório técnico + código + artigo + plano de fabricação | **5/5** (`kpis_entregaveis_vi.csv`) |

## 6. Como reproduzir (código reprodutível)

Ordem de execução (Windows, Python 3.15, DEVSIM 2.13.0, Gmsh 4.15.2,
ngspice-47):

```
  python scripts_python/etapa_g0_distribuicao.py
  python scripts_python/etapa_g0b_geometria.py
  python scripts_python/etapa_g0c_busca_wiring.py
  python scripts_python/etapa_g1_atraso_carga.py
  python scripts_python/etapa_ii_devsim_pilha.py
  python scripts_python/etapa_iii_transporte.py
  python scripts_python/etapa_iiib_portas_isoladas.py
  python scripts_python/etapa_iv_otimizacao.py
  python scripts_python/etapa_ivb_campo.py
  python scripts_python/etapa_ivc_convergencia.py
  python scripts_python/etapa_v_cmose.py
  python scripts_python/etapa_vb_comparacao.py
  python scripts_python/etapa_vc_atraso.py
  python scripts_python/etapa_vf_relatorio.py
  python scripts_python/etapa_vi_demonstrador.py
  python scripts_python/etapa_vi_consolidacao.py
  python -m pytest tests/ -q        # suíte completa
```

- Saídas: CSVs/KPIs em `resultados/etapa_XX/`; figuras em PNG.
- Pré-requisitos por etapa: Gmsh/DEVSIM para III–IV-c/V-c; ngspice para V;
  apenas Python+matplotlib para V-f/VI.
- A suíte de testes valida KPIs, cross-checks entre etapas e coerência dos
  documentos gerados.

## 7. Ressalvas metodológicas

1. Simulação **2D** com profundidade D = 1 µm assumida (área/energia
   absolutas); atrasos não dependem de D.
2. Atrasos TVT **sem carga de saída** (o CMOS foi FO1 com carga).
3. Não-determinismo DEVSIM ≈ 3 %; tolerância de testes 10 %.
4. Comparação é de **simulação vs simulação** (TCAD vs SPICE), mesma
   geração de ferramentas, sem dados de silício.
5. Distribuição: o TVT redistribui corrente, mas não atende < 5 %.
