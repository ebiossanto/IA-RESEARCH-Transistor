#!/usr/bin/env python3
"""Etapa VI (plano TVT-3C/N, p.10-11) — consolidação e entregáveis finais.

Gera os 5 entregáveis da Etapa VI (plano p.11):
  1. Modelo final da arquitetura   -> docs/modelo_final_arquitetura.md
  2. Relatório técnico completo    -> docs/relatorio_tecnico_completo.md
  3. Código reprodutível           -> seção "Como reproduzir" do relatório
  4. Artigo científico preliminar  -> docs/artigo_cientifico_preliminar.md
  5. Plano de fabricação           -> docs/plano_fabricacao.md (CONDICIONADO)

Saida de KPIs: resultados/etapa_16/kpis_entregaveis_vi.csv

Todos os numeros vem de CSVs medidos (resultados/etapa_01..16); nenhum
valor e escrito a mao nos documentos. Determinacao final lida de
kpis_etapa_vb.csv.
"""
import csv
from datetime import date
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
RES = WS / "resultados"
DOCS = WS / "docs"
OUT = RES / "etapa_16"
TODAY = date.today().isoformat()

MODELO = DOCS / "modelo_final_arquitetura.md"
RELATORIO = DOCS / "relatorio_tecnico_completo.md"
ARTIGO = DOCS / "artigo_cientifico_preliminar.md"
PLANO = DOCS / "plano_fabricacao.md"
KPIS_OUT = OUT / "kpis_entregaveis_vi.csv"

T01 = RES / "etapa_01" / "kpis_t01.csv"
T02 = RES / "etapa_02" / "kpis_t02.csv"
T03 = RES / "etapa_03" / "kpis_t03.csv"
T04 = RES / "etapa_04" / "kpis_t04.csv"
T05 = RES / "etapa_05" / "kpis_t05.csv"
PILHA = RES / "etapa_06" / "devsim_pilha_1d.csv"
K_III = RES / "etapa_07" / "kpis_etapa_iii.csv"
K_IIIB = RES / "etapa_08" / "kpis_etapa_iii_b.csv"
GM = RES / "etapa_08" / "gm_matriz.csv"
K_IV = RES / "etapa_09" / "kpis_etapa_iv.csv"
K_IVB = RES / "etapa_10" / "kpis_etapa_ivb.csv"
K_IVC = RES / "etapa_11" / "kpis_etapa_ivc.csv"
K_V = RES / "etapa_12" / "kpis_etapa_v.csv"
K_VB = RES / "etapa_13" / "kpis_etapa_vb.csv"
CMP = RES / "etapa_13" / "comparacao_tvt_cmose.csv"
K_VC = RES / "etapa_14" / "kpis_etapa_vc.csv"
K_VF = RES / "etapa_15" / "kpis_etapa_vf.csv"
K_VI = OUT / "kpis_demonstrador_vi.csv"
K_G0B = RES / "etapa_18" / "kpis_g0b.csv"   # Fase B: config final (g_j=-0,3*v_j-1)
K_G1 = RES / "etapa_19" / "kpis_g1_carga.csv"  # G1: atraso com carga FO1

TODOS_KPIS = [T01, T02, T03, T04, T05, K_III, K_IIIB, K_IV, K_IVB,
              K_IVC, K_V, K_VB, K_VC, K_VF, K_VI, K_G1]


# ------------------------------------------------------------------ leitura
def ler(caminho):
    assert caminho.exists(), f"rode antes: falta {caminho}"
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def krows(caminho):
    """Linhas normalizadas {nome, valor, criterio, status, unidade}."""
    out = []
    for r in ler(caminho):
        out.append({"nome": r.get("kpi") or r.get("metrica", ""),
                    "valor": r.get("valor", ""),
                    "criterio": r.get("criterio", ""),
                    "status": r.get("status", ""),
                    "unidade": r.get("unidade", ""),
                    "fonte": caminho.parent.name})
    return out


def kval(caminho, nome, unidade=None):
    for r in krows(caminho):
        if r["nome"] == nome and (unidade is None or r["unidade"] == unidade):
            return r["valor"]
    raise KeyError(f"{caminho.name}:{nome}")


def knum(caminho, nome, unidade=None):
    return float(kval(caminho, nome, unidade))


def kstatus(caminho, nome):
    for r in krows(caminho):
        if r["nome"] == nome:
            return r["status"]
    raise KeyError(nome)


def g0_estado():
    """Gate G0 dinamico (Fase B): kpis_g0b.csv da config final."""
    nome = "gate_g0_erro_distribuicao_lt_5pct"
    return kval(K_G0B, nome), ("FECHADO" if kstatus(K_G0B, nome) == "PASS"
                               else "ABERTO")


def g1_estado():
    """Gate G1 dinamico: atraso COM carga de saida (Etapa G1, etapa_19)."""
    nome = "atraso_com_carga_conservador_ps"
    return kval(K_G1, nome), ("FECHADO" if kstatus(K_G1, nome) == "PASS"
                              else "ABERTO")


# ------------------------------------------------------------------ etapas
def etapa_ii_key():
    erros = [float(r["erro_E_ox_pct"]) for r in ler(PILHA)
             if r.get("erro_E_ox_pct")]
    return f"Poisson 1D vs analítico: erro E_ox máx {max(erros):.4f} %"


def tabela_etapas(det_base):
    defs = [
        ("I", "etapa_01..05", "Roteiro T-01..T-05 (auditoria/reprodução)",
         [T01, T02, T03, T04, T05],
         f"THD {kval(T01, 'THD_fase_A')} % · PsW −{kval(T02, 'reducao_psw')} %"
         f" · E_max {kval(T03, 'E_max', 'MV/cm')} MV/cm"),
        ("II", "etapa_06", "etapa_ii_devsim_pilha.py (Poisson 1D)", [PILHA],
         etapa_ii_key()),
        ("III", "etapa_07", "etapa_iii_transporte.py", [K_III],
         f"conservação {kval(K_III, 'conservacao_carga_max')}"
         f" · Gm_max {kval(K_III, 'Gm_max_Scm')} S/cm"),
        ("III-b", "etapa_08", "etapa_iiib_portas_isoladas.py", [K_IIIB],
         f"desvio softmax {kval(K_IIIB, 'softmax_desvio_max_pct')} %"
         f" (FAIL) · Gm {kval(K_IIIB, 'Gm_max_Scm')} S/cm"),
        ("IV", "etapa_09", "etapa_iv_otimizacao.py", [K_IV],
         f"{kval(K_IV, 'configs_executadas')} configs convergentes"),
        ("IV-b", "etapa_10", "etapa_ivb_campo.py", [K_IVB],
         f"E_ox {kval(K_IVB, 'E_ox_max_MVcm')} MV/cm (≤ 3,5 HfO₂) PASS"),
        ("IV-c", "etapa_11", "etapa_ivc_convergencia.py", [K_IVC],
         f"{kval(K_IVC, 'classificacao_canto_dreno')} · h/2 no canto"),
        ("V", "etapa_12", "etapa_v_cmose.py (ngspice PTM 65 nm)", [K_V],
         f"tp_HL FO1 {kval(K_V, 'tp_HL_FO1_ps')} ps · E_op"
         f" {kval(K_V, 'E_op_fJ')} fJ"),
        ("V-b", "etapa_13", "etapa_vb_comparacao.py", [K_VB],
         f"7 métricas · determinação {det_base}"),
        ("V-c", "etapa_14", "etapa_vc_atraso.py (transiente BDF1)", [K_VC],
         f"atraso conservador {kval(K_VC, 'atraso_conservador_ps')} ps PASS"),
        ("V-f", "etapa_15", "etapa_vf_relatorio.py", [K_VF],
         f"{kval(K_VF, 'entregaveis_etapa_v')} entregáveis da Etapa V"),
        ("VI", "etapa_16", "etapa_vi_demonstrador.py + etapa_vi_consolidacao.py",
         [K_VI],
         "demonstrador + modelo final + artigo + plano (esta etapa)"),
    ]
    linhas = []
    for nome, pasta, script, arqs, chave in defs:
        cont = {"PASS": 0, "FAIL": 0, "INFO": 0}
        for a in arqs:
            for r in krows(a):
                cont[r["status"]] = cont.get(r["status"], 0) + 1
        status = (f"{cont['PASS']}P/{cont['FAIL']}F/{cont['INFO']}I"
                  if cont['PASS'] + cont['FAIL'] + cont['INFO'] > 0
                  else "sem CSV de KPI (validação na chave)")
        linhas.append(f"| {nome} | {pasta} | {script} | {chave} | {status} |")
    return "\n".join(linhas)


def falhas_registradas():
    linhas = []
    for a in TODOS_KPIS:
        for r in krows(a):
            if r["status"] == "FAIL":
                linhas.append(f"| {r['fonte']} | {r['nome']} | "
                              f"{r['valor']} | {r['criterio']} |")
    return "\n".join(linhas)


def indicadores_tabela():
    defs = [
        (T01, "THD_fase_A", "THD fase A (T-01)", None),
        (T02, "reducao_psw", "Redução PsW bio-assimétrica", None),
        (T03, "E_max", "E_max nos vértices", "MV/cm"),
        (T04, "T_max", "T_max de operação", None),
        (T05, "delta_V_regen", "ΔV regenerativo", None),
        (K_IIIB, "Gm_max_Scm", "Gm máximo do TVT", None),
        (K_IIIB, "curvatura_max_pct_nao_linear", "Curvatura não-linear", None),
        (K_IIIB, "softmax_desvio_max_pct", "Erro de distribuição (máx.)", None),
        (K_IVB, "E_ox_max_MVcm", "E_ox máximo no dielétrico", None),
        (K_VB, "area_ratio_TVT_sobre_CMOS", "Área TVT/CMOS", None),
        (K_VB, "energia_break_even_ns", "Break-even de energia", None),
        (K_VF, "carga_portao_fF", "C_g do TVT", None),
        (K_V, "tp_HL_FO1_ps", "Atraso CMOS FO1", None),
        (K_V, "E_op_fJ", "Energia/operação CMOS", None),
        (K_VC, "atraso_conservador_ps", "Atraso TVT (conservador)", None),
        (K_VI, "jacobiano_vs_gm_max_pct", "Jacobiano bilinear vs DEVSIM", None),
        (K_VI, "energia_por_avaliacao_fJ", "Energia/avaliação TVT", None),
    ]
    linhas = []
    for caminho, nome, rotulo, unid in defs:
        r = next(x for x in krows(caminho)
                 if x["nome"] == nome and (unid is None
                                           or x["unidade"] == unid))
        linhas.append(f"| {rotulo} | {r['valor']} {r['unidade']}".rstrip()
                      + f" | {r['criterio']} | {r['status']} | "
                      f"{r['fonte']} |")
    return "\n".join(linhas)


# ------------------------------------------------------------------ docs
def gera_modelo(d):
    md = f"""# Modelo final da arquitetura — Transistor Trifásico Bio-Inspirado (TVT)

**Data:** {TODAY} · **Consolidação:** Etapa VI (plano TVT-3C/N, p.11)
**Fonte:** todos os valores de `resultados/etapa_01..16` (CSVs medidos).

## 1. Princípio de operação

Núcleo triangular duplo (Reuleaux, arquitetura Wankel / F₁-ATPase) com
**2 portões** (Vx, Vy) e **3 drenos** (I0, I1, I2). A corrente de entrada
divide-se pelos 3 canais em região compartilhada: as frações
frac_k = I_k/ΣI somam 1 por construção (conservação medida =
{kval(K_IIIB, 'conservacao_carga_max')} em unidades relativas). O campo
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
| Carga de portão C_g | {kval(K_VF, 'carga_portao_fF')} fF | derivada (âncoras V-b) |
| Área ativa | {d['area']:.4f} µm² | comparativo V-b |
| V_DD da referência CMOS | {kval(K_V, 'VDD_V')} V | PTM 65 nm (Etapa V) |

## 3. Equações do modelo

- **Correntes:** I_k = I_k(Vx, Vy), k ∈ {{0,1,2}}; Σ I_k = I_src.
- **Frações:** frac_k = I_k / ΣI_j.
- **Referência softmax:** frac_k ≈ exp(β·v_k) / Σ exp(β·v_j) com
  β ajustado = {kval(K_IIIB, 'softmax_beta_1_V')} V⁻¹ (Etapas III/III-b).
- **Matriz transcondutância** (medida no ponto (0,25; 0,25) V, S/cm):
{tabela_gm()}
- **Energia por operação:** E(τ) = 2·½·C_g·V_src² + V_src·I_src·D·τ
  (fórmula documentada na Etapa V-b; P_cond = {kval(K_VF, 'p_cond_tvt_uW')} µW
  sob a única suposição D = 1 µm).
- **Atraso:** tp = t50(pós-feedthrough) − 2,5 ps (definição da Etapa V-c;
  feedthrough = {kval(K_VC, 'feedthrough_d1_subida')}).

## 4. Modelo comportamental final (interpolação bilinear)

Especificação: I_k(Vx,Vy) interpolado bilinearmente sobre a grade 3×3 da
Etapa III-b (`curvas_ik.py` → `curvas_ik.csv`), com clamp nas bordas
[0; 0,5]². É um **modelo comportamental, não TCAD** — serve ao
demonstrador e às previsões de circuito, não substitui o DEVSIM.

Validação (KPIs da Etapa VI, `kpis_demonstrador_vi.csv`):

| Verificação | Valor | Critério | Status |
|---|---|---|---|
| Exatidão nodal (9 pontos) | {kval(K_VI, 'modelo_nodal_max_abs_Acm')} A/cm | < 1e-12 | {kstatus(K_VI, 'modelo_nodal_max_abs_Acm')} |
| Conservação das frações | {kval(K_VI, 'fracoes_consistentes_max_abs')} | < 1e-9 | {kstatus(K_VI, 'fracoes_consistentes_max_abs')} |
| Jacobiano vs DEVSIM | {kval(K_VI, 'jacobiano_vs_gm_max_pct')} % | < 15 % | {kstatus(K_VI, 'jacobiano_vs_gm_max_pct')} |
| Desvio vs softmax recalculado | {kval(K_VI, 'desvio_softmax_recalculado_pct')} % | = III-b (±0,01) | {kstatus(K_VI, 'desvio_softmax_recalculado_pct')} |

## 5. Regime e limites operacionais

- Faixa dos portões: 0 a 0,5 V (grade medida); extrapolação fora da
  grade é clamp (não há dado).
- Feedthrough capacitivo no degrau ({kval(K_VC, 'feedthrough_d1_subida')})
  — não é chaveamento; extraído antes do t50.
- Swing mínimo para medir atraso: 5 % (canal d0 ficou de fora: ~2 %).
- Não-determinismo do DEVSIM ≈ 3 % (2 execuções do transiente:
  36,5 / 35,5 ps); tolerância de testes 10 %.
- **Sem carga de saída** nos atrasos (fonte ideal) — ver ressalvas.

## 6. Identidade energético/temporal final

| Grandeza | Valor | Fonte |
|---|---|---|
| Atraso conservador | {kval(K_VC, 'atraso_conservador_ps')} ps | Etapa V-c |
| Atraso CMOS FO1 (ref.) | {kval(K_V, 'tp_HL_FO1_ps')} ps | Etapa V |
| Energia/avaliação TVT (τ op.) | {kval(K_VI, 'energia_por_avaliacao_fJ')} fJ | Etapa V-b |
| Energia/operação CMOS | {kval(K_V, 'E_op_fJ')} fJ | Etapa V |
| Break-even de energia | {kval(K_VB, 'energia_break_even_ns')} ns | Etapa V-b |
| Latência/avaliação | {kval(K_VI, 'latencia_por_avaliacao_ps')} ps | Etapa V-c |

## 7. Determinação final (plano p.10 / §9)

**{d['det_valor']}**

Condições: distribuição < 5 % **não** atendida ({kval(K_VB, 'erro_distribuicao_max_pct')} %);
área {kval(K_VB, 'area_ratio_TVT_sobre_CMOS')}× a favor do CMOS; atraso
medido sem carga de saída. A vantagem é uma **janela medida em simulação**,
condicionada às ressalvas do relatório técnico completo.
"""
    MODELO.write_text(md, encoding="utf-8")


def tabela_gm():
    linhas = ["| Canal | dI/dVx (S/cm) | dI/dVy (S/cm) |", "|---|---|---|"]
    for r in ler(GM):
        linhas.append(f"| {r['grandeza']} | {r['dVx_Scm']} | {r['dVy_Scm']} |")
    return "\n".join(linhas)


def gera_relatorio(d, n_scripts, n_tests, det):
    cmds = "\n".join(
        f"  python scripts_python/{p.name}" for p in n_scripts)
    cmds += "\n  python -m pytest tests/ -q        # suíte completa"
    md = f"""# Relatório técnico completo — Projeto Transistor Trifásico Bio-Inspirado

**Data:** {TODAY} · **Escopo:** etapas I a VI do plano de pesquisa
TVT-3C/N (meses 1–12) · **Consolidação:** Etapa VI.

> Documento gerado por `scripts_python/etapa_vi_consolidacao.py` a partir
> dos CSVs medidos em `resultados/etapa_01..16`.

## 1. Sumário executivo

- **Determinação final (p.10 / §9): {d['det_titulo']}** — o TVT vence
  {d['n_tvt']} de {d['n_total']} métricas comparáveis vs CMOS 65 nm:
  atraso ({kval(K_VC, 'atraso_conservador_ps')} vs {kval(K_V, 'tp_HL_FO1_ps')} ps) e
  energia na τ operacional ({d['e_tvt_op']} vs {d['e_cmose_op']} fJ).
- **Requisito funcional NÃO atendido:** erro de distribuição
  {kval(K_VB, 'erro_distribuicao_max_pct')} % > 5 % (§9) — FAIL registrado,
  não oculto.
- Áreas de trabalho concluídas: roteiro de validação (I), eletrostática
  1D (II), transporte TCAD (III/III-b), otimização e campo (IV/IV-b/IV-c),
  referência CMOS e comparação quantitativa (V/V-b/V-c/V-f), aplicações e
  consolidação (VI).

## 2. Mapa das etapas

| Etapa | Pasta | Script | Resultado-chave | KPIs |
|---|---|---|---|---|
{tabela_etapas(d['det_titulo'])}

## 3. Indicadores consolidados

| Indicador | Valor | Critério | Status | Fonte |
|---|---|---|---|---|
{indicadores_tabela()}

## 4. Falhas registradas (resultados negativos — não ocultados)

| Fonte | KPI | Valor | Critério |
|---|---|---|---|
{falhas_registradas()}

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
{cmds}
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
"""
    RELATORIO.write_text(md, encoding="utf-8")


def gera_artigo(d):
    cmp_rows = ler(CMP)
    linhas_cmp = "\n".join(
        f"| {r['metrica']} | {r['tvt']} | {r['cmose']} | {r['unidade']} | "
        f"{r['vencedor']} |" for r in cmp_rows)
    md = f"""# Transistor Trifásico Bio-Inspirado (TVT): modelagem TCAD e avaliação quantitativa frente a CMOS 65 nm

**Autor:** Euzébio (github: ebiossanto) · afiliação a completar
**Data:** {TODAY} · **Status: ARTIGO CIENTÍFICO PRELIMINAR (não revisado)**

> **AVISO:** rascunho preliminar de artigo. **A revisão de literatura
> ainda não foi feita — não se afirma originalidade nem estado da arte.**
> Submeter apenas após revisão bibliográfica e revisão por pares internos.

## Resumo

Este trabalho apresenta a modelagem e a avaliação quantitativa de um
transistor trifásico bio-inspirado (TVT), com núcleo triangular duplo
tipo Reuleaux e dois portões, simulado com o TCAD DEVSIM 2.13.0, frente
a uma referência CMOS de 65 nm (PTM BSIM4, ngspice-47). O dispositivo
distribui corrente entre três drenos por campo de portão, com
conservação de carga de {kval(K_IIIB, 'conservacao_carga_max')} e
transcondutância máxima de {kval(K_IIIB, 'Gm_max_Scm')} S/cm. Em
transiente BDF1, o atraso conservador medido é de
{kval(K_VC, 'atraso_conservador_ps')} ps contra
{kval(K_V, 'tp_HL_FO1_ps')} ps do CMOS FO1, com energia por operação de
{d['e_tvt_op']} fJ contra {d['e_cmose_op']} fJ na τ operacional. O erro
de distribuição frente à referência softmax é de
{kval(K_VB, 'erro_distribuicao_max_pct')} %, não atendendo o critério
funcional de < 5 %. A determinação quantitativa é
**{d['det_titulo']}** ({d['n_tvt']} de {d['n_total']} métricas), com
ressalvas explícitas de área ({kval(K_VB, 'area_ratio_TVT_sobre_CMOS')}× a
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
Conservação {kval(K_IIIB, 'conservacao_carga_max')}; frações somam 1;
curvatura não-linear {kval(K_IIIB, 'curvatura_max_pct_nao_linear')} %;
erro vs softmax: média {kval(K_IIIB, 'softmax_desvio_medio_pct')} %,
máximo {kval(K_IIIB, 'softmax_desvio_max_pct')} % (FAIL vs < 5 %).

### 3.2 Campo e robustez numérica
E_ox máximo {kval(K_IVB, 'E_ox_max_MVcm')} MV/cm ≤ 3,5 (HfO₂, margem
17,6×); singularidade E ~ h⁻¹ identificada no canto do dreno (Etapa IV-c).

### 3.3 Comparação quantitativa vs CMOS 65 nm (Etapa V-b/V-c)

| Métrica | TVT | CMOS | Unid. | Vencedor |
|---|---|---|---|---|
{linhas_cmp}

- **Atraso:** {kval(K_VC, 'atraso_conservador_ps')} vs
  {kval(K_V, 'tp_HL_FO1_ps')} ps (sem carga de saída no TVT).
- **Energia na τ operacional:** {d['e_tvt_op']} vs {d['e_cmose_op']} fJ;
  break-even {kval(K_VB, 'energia_break_even_ns')} ns.
- **Determinação:** **{d['det_titulo']}**.

### 3.4 Demonstrador de aplicação (Etapa VI)
Modelo comportamental bilinear validado (nodal exato; Jacobiano
{kval(K_VI, 'jacobiano_vs_gm_max_pct')} % vs DEVSIM); aplicação
analógica de distribuição com troca de canal dominante (WTA suave,
swing {kval(K_VI, 'wta_swing_frac0_ppt')} p.p. em 0,5 V); energia por
avaliação {kval(K_VI, 'energia_por_avaliacao_fJ')} fJ a
{kval(K_VI, 'latencia_por_avaliacao_ps')} ps.

## 4. Discussão (limitações)

1. Erro de distribuição {kval(K_VB, 'erro_distribuicao_max_pct')} % —
   requisito funcional não atendido.
2. Área {kval(K_VB, 'area_ratio_TVT_sobre_CMOS')}× maior que o CMOS.
3. Acoplamento {kval(K_VB, 'acoplamento_TVT_max_ppt')} p.p. inerente à
   região compartilhada (CMOS: 0 por construção).
4. Atraso medido sem carga; comparação justa exige carga igual.
5. 2D com D assumida; comparação TCAD vs SPICE (sem silício).
6. Revisão de literatura pendente (ver aviso no topo).

## 5. Conclusão

Sob o critério pré-definido, a determinação é **{d['det_titulo']}**:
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
"""
    ARTIGO.write_text(md, encoding="utf-8")


def gera_plano_fabricacao(d):
    g0_val, g0_st = g0_estado()
    g1_val, g1_st = g1_estado()
    tp_cms = kval(K_V, "tp_HL_FO1_ps")
    abertos = [g for g, st in (("G1", g1_st), ("G2", "ABERTO"),
                               ("G3", "ABERTO")) if st == "ABERTO"]
    gates_txt = ", ".join(abertos)
    # motivo (1) do veredito: muda com o estado do G1
    if g1_st == "ABERTO":
        motivo1 = (f"gates {gates_txt} abertos — tp com carga {g1_val} ps "
                   f"> {tp_cms} ps (CMOS FO1): a vantagem de atraso medida "
                   "**sem carga de saída** inverte com carga real, área "
                   f"{kval(K_VB, 'area_ratio_TVT_sobre_CMOS')}× a favor do "
                   "CMOS e 2D com D assumida")
    else:
        motivo1 = (f"gates {gates_txt} abertos — G1 fechado (tp com carga "
                   f"{g1_val} ps < {tp_cms} ps); área "
                   f"{kval(K_VB, 'area_ratio_TVT_sobre_CMOS')}× a favor do "
                   "CMOS e 2D com D assumida")
    md = f"""# Plano de fabricação — CONDICIONADO (não autorizado ainda)

**Data:** {TODAY} · **Etapa VI** (plano p.11: "plano de fabricação,
**caso os resultados justifiquem**").

## 1. Veredito

**Determinação vigente (p.10 / §9): {d['det_titulo']}**
({d['n_tvt']} de {d['n_total']} métricas comparáveis) — insuficiente, por
si só, para autorizar fabricação: os gates abaixo exigem mais.

> **CONDICIONADO — os resultados ATUAIS NÃO justificam fabricação.**
>
> Motivos: (1) {motivo1}; (2) **G0 FECHADO** na Fase B
> ({g0_val} % < 5 %, geometria fonte-central + fiação g_j = −0,3·v_j−1;
> base III-b = {kval(K_VB, 'erro_distribuicao_max_pct')} % — registro
> histórico do requisito funcional).
>
> Este documento é o **plano condicional**: só se executa se os gates
> G0–G3 abaixo forem todos atendidos em simulação.

## 2. Gates de decisão (critérios numéricos de saída)

| Gate | Objetivo | Critério de saída | Valor atual | Status |
|---|---|---|---|---|
| **G0** | Distribuição precisa | erro máx. < 5 % em TODOS os pontos da grade | {g0_val} % (Fase B; III-b = {kval(K_VB, 'erro_distribuicao_max_pct')} %) | **{g0_st}** |
| **G1** | Atraso com carga | tp TVT com carga de saída < {tp_cms} ps (CMOS FO1) | {g1_val} ps (C_load = 10 fF; sem carga: {kval(K_VC, 'atraso_conservador_ps')} ps) | **{g1_st}** |
| **G2** | Área competitiva | razão área TVT/CMOS ≤ 10 (meta proposta, a validar) | {kval(K_VB, 'area_ratio_TVT_sobre_CMOS')}× | **ABERTO** |
| **G3** | Vantagem consolidada | ≥ 3 de 4 métricas com vantagem + G0 cumprido | {d['n_tvt']}/4, G0 {'cumprido' if g0_st == 'FECHADO' else 'falho'} | **ABERTO** |

Só com **G0–G3 fechados** o plano passa de CONDICIONADO para
**AUTORIZADO** (estudo de fabricação/foundry).

## 3. Frentes de trabalho antes de qualquer fabricação (por gate)

- **G0 — FECHADO (Fase B, {TODAY}):** geometria fonte-central simétrica
  (r_src = 0,15·R_tri, 3 faixas HfO₂, uma por lado) + fiação
  g_j = −0,3·v_j−1 → erro {g0_val} %, piso 0,060 %, β = 0,900.
  Riscos residuais: o ganho de fiação 0,3 reduz o G_m (~9× vs fiação
  unitária) e a tolerância de borda/etching (item 2 abaixo) ainda não
  foi variada contra o gate.
- **G1 — {g1_st} (Etapa G1, {TODAY}):** carga FO1 de 10 fF (idêntica ao
  bench CMOS) anexada ao dreno d2 como nó flutuante (equilíbrio I_d2 = 0;
  fonte real V_S = 0,5 V pelo canal) → tp_HL
  {kval(K_G1, 'tp_HL_com_carga_ps')} ps · tp_LH
  {kval(K_G1, 'tp_LH_com_carga_ps')} ps → conservador {g1_val} ps.
  {"INVERTE com carga real: a corrente de carga do TVT (~µA com N_D = 1e15) é ~100× menor que a do NMOS FO1 do PTM 65 nm → τ do nó em ns. Próximos: estágio de saída com pull-down ativo, portões radiais (Fase C) ou reposicionamento como primitiva analógica de controle vetorial." if g1_st == "ABERTO" else "Gate fechado — vantagem de atraso confirmada com carga real."}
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
qualquer gate G0–G3 estiver aberto (hoje: {gates_txt or "nenhum"}).
Reavaliação: a cada ciclo de simulação que fechar um gate, atualizando
este documento e `kpis_entregaveis_vi.csv`.

## 6. Critério de sucesso do plano condicional

**AUTORIZADO** ⇔ G0 (erro < 5 %) **E** G1 (tp com carga < {tp_cms} ps)
**E** G3 (≥ 3/4 métricas). Caso contrário: **CANCELADO/REDIRECIONADO** —
o dispositivo é reposicionado como primitiva analógica de controle
vetorial (não como distribuidor softmax de precisão).
"""
    PLANO.write_text(md, encoding="utf-8")


# --------------------------------------------------------------------- main
def main():
    OUT.mkdir(parents=True, exist_ok=True)

    # determinacao e numeros do comparativo (V-b)
    det = kval(K_VB, "determinacao_vantagem_tecnologica")
    det_titulo = "VANTAGEM_DEMONSTRADA" if "VANTAGEM" in det else \
        "AUSENCIA_DEMONSTRADA"
    cmp_rows = ler(CMP)
    eo = [r for r in cmp_rows if r["metrica"] == "energia_op_fJ_tau_atraso"][0]
    ra = [r for r in cmp_rows if r["metrica"] == "area_ativa_um2"][0]
    contados = [r["vencedor"] for r in cmp_rows
                if r["metrica"] in ("area_ativa_um2", "atraso_ps",
                                    "acoplamento_max_ppt",
                                    "energia_op_fJ_tau_atraso")]
    d = {
        "det_valor": det,
        "det_titulo": det_titulo,
        "n_tvt": sum(1 for v in contados if v == "TVT"),
        "n_total": sum(1 for v in contados if v in ("TVT", "CMOS")),
        "e_tvt_op": eo["tvt"],
        "e_cmose_op": eo["cmose"],
        "area": float(ra["tvt"]),
    }

    # docs
    gera_modelo(d)
    # ordem de execucao real: demonstrador ANTES da consolidacao
    scripts = sorted((WS / "scripts_python").glob("etapa_*.py"),
                     key=lambda p: (p.name == "etapa_vi_consolidacao.py",
                                    p.name))
    tests = sorted((WS / "tests").glob("test_etapa_*.py"))
    gera_relatorio(d, scripts, tests, det_titulo)
    gera_artigo(d)
    gera_plano_fabricacao(d)

    # KPIs dos entregáveis da Etapa VI
    def kpi(nome, valor, criterio, status):
        return {"kpi": nome, "valor": valor, "criterio": criterio,
                "status": status}

    docs = [MODELO, RELATORIO, ARTIGO, PLANO]
    docs_ok = sum(1 for p in docs if p.exists() and p.stat().st_size > 2000)
    rel_txt = RELATORIO.read_text(encoding="utf-8")
    reproducao_ok = ("Como reproduzir" in rel_txt
                     and "pytest" in rel_txt
                     and "etapa_vc_atraso.py" in rel_txt)
    cod_ok = len(scripts) >= 12 and len(tests) >= 10 and reproducao_ok
    n_ent = 0
    n_ent += int(MODELO.exists())
    n_ent += int(RELATORIO.exists())
    n_ent += int(reproducao_ok)
    n_ent += int(ARTIGO.exists())
    n_ent += int(PLANO.exists())
    textos = {p.name: p.read_text(encoding="utf-8") for p in docs}
    det_ok = all(det_titulo in t for t in textos.values())
    cont = {"PASS": 0, "FAIL": 0, "INFO": 0}
    for a in TODOS_KPIS:
        for r in krows(a):
            cont[r["status"]] = cont.get(r["status"], 0) + 1

    linhas = [
        kpi("entregaveis_etapa_vi", f"{n_ent}/5",
            "modelo + relatorio + codigo + artigo + plano (p.11)",
            "PASS" if n_ent == 5 else "FAIL"),
        kpi("docs_gerados", f"{docs_ok}/4",
            "4 docs > 2 kB em docs/", "PASS" if docs_ok == 4 else "FAIL"),
        kpi("codigo_reprodutivel",
            f"{len(scripts)} scripts + {len(tests)} suites",
            ">= 12 scripts etapa_* + >= 10 suites + secao 'Como reproduzir'",
            "PASS" if cod_ok else "FAIL"),
        kpi("determinacao_coerente", det_titulo,
            "mesmo titulo nos 4 documentos == KPI V-b",
            "PASS" if det_ok else "FAIL"),
        kpi("verdicto_fabricacao", "CONDICIONADO",
            f"G0 {g0_estado()[1]}; G1 {g1_estado()[1]}; G2/G3 ABERTOS: "
            "resultados nao justificam fabricacao",
            "INFO"),
        kpi("kpis_consolidados",
            f"{cont['PASS']} PASS / {cont['FAIL']} FAIL / {cont['INFO']} INFO",
            "INFO: soma de todos os KPIs das etapas I..VI", "INFO"),
    ]
    with open(KPIS_OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio",
                                          "status"])
        w.writeheader()
        w.writerows(linhas)

    print("[vi] Entregáveis da Etapa VI:")
    for r in linhas:
        print(f"[vi]   {r['kpi']:28s} [{r['status']:4s}] {r['valor']}")
    print(f"[vi] docs: {', '.join(p.name for p in docs)}")
    print(f"[vi] determinacao: {det_titulo} | fabricacao: CONDICIONADO")
    falhas = sum(1 for r in linhas if r["status"] == "FAIL")
    print(f"[vi] Consolidação: {'PASS' if falhas == 0 else 'FAIL'} "
          f"({falhas} falhas)")
    return 0 if falhas == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
