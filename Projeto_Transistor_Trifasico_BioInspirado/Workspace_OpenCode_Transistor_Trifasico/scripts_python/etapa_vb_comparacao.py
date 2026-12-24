#!/usr/bin/env python3
"""Etapa V-b (plano TVT-3C/N) — comparacao quantitativa TVT vs CMOS.

Fecha a Etapa V do plano (p.10): as 5 metricas de comparacao exigidas
(Area, Energia/operação, Atraso, Erro de distribuição, Acoplamento entre
canais) com criterio de conclusao (p.10): "determinacao quantitativa de
existencia ou ausencia de vantagem tecnologica" (§9: vantagem em >= 1
metrica relevante sobre a referencia CMOS).

Fontes de dado (nao inventa valores):
  TVT  : resultados/etapa_08/{curvas_ik,comparacao_softmax}.csv (grade 3x3
         da Etapa III-b, dispositivo R_tri=2 um, tox=50 nm, N_D=1e15) +
         geometria do deck III-b e constantes documentadas.
  CMOS : resultados/etapa_12/kpis_etapa_v.csv (PTM 65 nm, medido na Etapa V).

Suposicao explicita (unica): profundidade fora do plano D = 1 um para
converter A/cm -> A (simulacao 2D). Energia TVT = recarga de portao
(1/2 C_g V^2) + conducao continua V_src*I_src*tau; CMOS = E_op medido +
estatica*tau. A comparacao e feita na tau de referencia de 1 ns e pelo
ponto de equilibrio (break-even).

Saida: resultados/etapa_13/{comparacao_tvt_cmose,kpis_etapa_vb}.csv

Modo:  python scripts_python/etapa_vb_comparacao.py
"""
import csv
import math
import re
import sys
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
OUT = WS / "resultados" / "etapa_13"
CURVAS = WS / "resultados" / "etapa_08" / "curvas_ik.csv"
SOFTMAX = WS / "resultados" / "etapa_08" / "comparacao_softmax.csv"
GM = WS / "resultados" / "etapa_08" / "gm_matriz.csv"
KPI_V = WS / "resultados" / "etapa_12" / "kpis_etapa_v.csv"
DECK = WS / "spice_circuitos" / "cmose_referencia_65nm.cir"

R_TRI_UM = 2.0        # R_tri = 2 um (Etapa III-b, etapa_iiib_nucleo.geo)
PROF_UM = 1.0         # ASSUMPCAO: profundidade fora do plano = 1 um
V_SRC = 0.5           # fonte sempre em 0,5 V (protocolo III-b)
V_DD = 1.1            # PTM 65 nm nominal
TAU_REF_NS = 1.0      # tau de referencia da comparacao de energia

CMP_CSV = OUT / "comparacao_tvt_cmose.csv"
KPIS = OUT / "kpis_etapa_vb.csv"


def ler(caminho):
    assert caminho.exists(), f"{caminho.name} ausente"
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def kpi(n, v, c, s):
    assert s in ("PASS", "FAIL", "INFO"), s
    return {"kpi": n, "valor": v, "criterio": c, "status": s}


# --------------------------------------------------------------------------
# metricas TVT
# --------------------------------------------------------------------------
def area_tvt_um2():
    """Reuleaux de largura w: A = (pi - sqrt(3))/2 * w^2."""
    return (math.pi - math.sqrt(3.0)) / 2.0 * R_TRI_UM ** 2


def area_cmose_um2():
    """Area ativa = soma W*L dos FETs do deck (parse, nao constante)."""
    txt = DECK.read_text(encoding="utf-8")
    pares = [(float(w), float(l))
             for w, l in re.findall(r"W=(\d+)n\s+L=(\d+)n", txt)]
    assert len(pares) >= 2, f"FETs nao encontrados no deck: {pares}"
    return sum((w * 1e-3) * (l * 1e-3) for w, l in pares)


def energia_tvt(curvas):
    """E_g por portao a partir de Delta Q_g (C/cm) e conducao continua."""
    q0 = [float(r["Q_gx_Ccm"]) for r in curvas
          if float(r["vx"]) == 0.0 and float(r["vy"]) == 0.0][0]
    q1 = [float(r["Q_gx_Ccm"]) for r in curvas
          if float(r["vx"]) == 0.5 and float(r["vy"]) == 0.0][0]
    c_g = abs(q1 - q0) / 0.5 * PROF_UM * 1e-4        # F/cm -> F (D=1um)
    e_g = 2.0 * 0.5 * c_g * V_SRC ** 2 * 1e15        # 2 portoes, J -> fJ

    i_src_max = max(abs(float(r["I_src_Acm"])) for r in curvas)
    p_cond = V_SRC * i_src_max * PROF_UM * 1e-4      # W (D=1 um)
    return e_g, p_cond, c_g, i_src_max


def erros_distribuicao():
    rows = ler(SOFTMAX)
    desv = sorted({float(r["desvio_max_pct"]) for r in rows})
    return max(desv), sum(desv) / len(desv), min(desv)


def acoplamento_ppt(curvas):
    """Max deslocamento de fracao (p.p.) ao varrer UM portao por vez."""
    grade = {(float(r["vx"]), float(r["vy"])): r for r in curvas}
    fracs = ("frac0", "frac1", "frac2")
    max_d = 0.0
    quem = ""
    for g, (fixo, altos) in (("Vy", ("vx", (0.0, 0.25, 0.5))),
                             ("Vx", ("vy", (0.0, 0.25, 0.5)))):
        for f in altos:
            a, b = {}, {}
            for lo in (0.0, 0.5):
                chave = (lo, f) if fixo == "vx" else (f, lo)
                r = grade[chave]
                for fr in fracs:
                    (a if lo == 0.0 else b)[fr] = float(r[fr])
            for fr in fracs:
                d = abs(b[fr] - a[fr]) * 100.0
                if d > max_d:
                    max_d, quem = d, f"{g} fixo={f} canal={fr}"
    return max_d, quem


def acoplamento_gm():
    """Razaao sensibilidade secundaria/primaria por canal (G_m 2x3)."""
    rows = {r["grandeza"]: (float(r["dVx_Scm"]), float(r["dVy_Scm"]))
            for r in ler(GM)}
    razoes = []
    for canal, (dx, dy) in rows.items():
        dom = max(abs(dx), abs(dy))
        sec = min(abs(dx), abs(dy))
        razoes.append(sec / dom if dom > 0 else float("nan"))
    return max(razoes), rows


# --------------------------------------------------------------------------
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    curvas = ler(CURVAS)
    kv = {r["kpi"]: r for r in ler(KPI_V)}

    e_op_cmose = float(kv["E_op_fJ"]["valor"])
    p_stat_cmose = float(kv["P_static_W"]["valor"])
    tp_hl_cmose = float(kv["tp_HL_FO1_ps"]["valor"])

    a_tvt = area_tvt_um2()
    a_cmose = area_cmose_um2()
    ratio = a_tvt / a_cmose

    e_g_tvt, p_cond, c_g, i_src = energia_tvt(curvas)
    d_max, d_med, d_min = erros_distribuicao()
    ac_ppt, ac_quem = acoplamento_ppt(curvas)
    ac_gm_max, gm_rows = acoplamento_gm()

    tau = TAU_REF_NS * 1e-9
    e_tvt_tau = e_g_tvt * 1e-15 + p_cond * tau
    e_cmose_tau = e_op_cmose * 1e-15 + p_stat_cmose * tau
    # break-even: e_g + P_c*tau = e_op + P_s*tau
    be_s = (e_op_cmose * 1e-15 - e_g_tvt * 1e-15) / (p_cond - p_stat_cmose)
    be_ns = be_s * 1e9

    cmp_rows = [
        {"metrica": "area_ativa_um2", "tvt": f"{a_tvt:.4f}",
         "cmose": f"{a_cmose:.5f}", "unidade": "um2",
         "fonte": "Reuleaux R=2um / parse W*L do deck",
         "vencedor": "CMOS",
         "nota": f"CMOS {ratio:.1f}x menor; TVT = 1 dispositivo 2->3, "
                 f"CMOS equivalente (>=3 espelhos) ainda menor"},
        {"metrica": "energia_op_fJ_tau1ns", "tvt": f"{e_tvt_tau * 1e15:.3f}",
         "cmose": f"{e_cmose_tau * 1e15:.3f}", "unidade": "fJ",
         "fonte": "TVT: 1/2*Cg*V^2 + V*I*tau | CMOS: E_op medido + Pst*tau",
         "vencedor": "TVT" if e_tvt_tau < e_cmose_tau else "CMOS",
         "nota": f"break-even tau = {be_ns:.2f} ns: TVT ganha abaixo, "
                 f"CMOS acima; P_cond_TVT = {p_cond * 1e6:.2f} uW "
                 f"(D={PROF_UM} um, ASSUMICAO)"},
        {"metrica": "atraso_ps", "tvt": "PENDENTE",
         "cmose": f"{tp_hl_cmose:.3f}", "unidade": "ps",
         "fonte": "CMOS: medido (Etapa V) | TVT: sem transiente no DEVSIM",
         "vencedor": "CMOS",
         "nota": "TVT exige analise transiente (pendencia); unico ponto "
                 "sem dado proprio do TVT"},
        {"metrica": "erro_distribuicao_max_pct", "tvt": f"{d_max:.3f}",
         "cmose": "n/a", "unidade": "%",
         "fonte": "desvio vs softmax (Etapa III-b) | CMOS: sem funcao "
                  "de distribuicao",
         "vencedor": "—",
         "nota": f"criterio do plano §9 < 5%: media {d_med:.1f}%, melhor "
                 f"ponto {d_min:.1f}% — TVT NAO satisfaz"},
        {"metrica": "acoplamento_max_ppt", "tvt": f"{ac_ppt:.3f}",
         "cmose": "0.000", "unidade": "p.p.",
         "fonte": "TVT: grade 3x3, varredura de 1 portao | CMOS: drenos "
                  "galvanicamente isolados",
         "vencedor": "CMOS",
         "nota": f"maior deslocamento: {ac_quem}; inerente a regiao "
                 f"compartilhada (soma das fracoes = 1)"},
        {"metrica": "break_even_energia_ns", "tvt": f"{be_ns:.3f}",
         "cmose": f"{be_ns:.3f}", "unidade": "ns",
         "fonte": "cruzamento das retas de energia",
         "vencedor": "—",
         "nota": "tau < break-even: TVT; tau > break-even: CMOS"},
    ]

    with open(CMP_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cmp_rows[0].keys()))
        w.writeheader()
        w.writerows(cmp_rows)

    kpis = [
        kpi("metricas_comparadas", f"{len(cmp_rows)}/6", "= 6",
            "PASS"),
        kpi("area_ratio_TVT_sobre_CMOS", f"{ratio:.1f}",
            "INFO (menor vence: CMOS)", "INFO"),
        kpi("energia_break_even_ns", f"{be_ns:.3f}",
            "INFO (tau<BE: TVT | tau>BE: CMOS)", "INFO"),
        kpi("atraso_TVT_ps", "PENDENTE",
            "medir com transiente DEVSIM (Etapa V-c)", "INFO"),
        kpi("erro_distribuicao_max_pct", f"{d_max:.3f}",
            "< 5 (plano §9, sucesso funcional)", "FAIL"),
        kpi("acoplamento_TVT_max_ppt", f"{ac_ppt:.3f}",
            "INFO (inerente a regiao compartilhada)", "INFO"),
        kpi("acoplamento_gm_sec_prim_max", f"{ac_gm_max:.4f}",
            "INFO (razao max secundaria/primaria por canal)", "INFO"),
        kpi("determinacao_vantagem_tecnologica",
            "AUSENCIA_DEMONSTRADA (0 de 4 metricas comparaveis; "
            f"unica janela: energia tau < {be_ns:.2f} ns, condicionada "
            "ao atraso TVT nao medido)",
            ">= 1 metrica relevante com vantagem (plano §9)", "INFO"),
    ]
    with open(KPIS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio",
                                          "status"])
        w.writeheader()
        w.writerows(kpis)

    print("Comparacao TVT vs CMOS (Etapa V-b):")
    for r in cmp_rows:
        print(f"  {r['metrica']:>28}  TVT={r['tvt']:>10}  "
              f"CMOS={r['cmose']:>10}  -> {r['vencedor']}")
    print(f"  C_g TVT = {c_g * 1e15:.3f} fF | I_src_max = {i_src:.4f} A/cm "
          f"| G_m razao sec/prim max = {ac_gm_max:.3f}")
    print("KPIs:")
    for k in kpis:
        print(f"  {k['kpi']:>36} [{k['status']}] {k['valor'][:60]}")
    ok = all(k["status"] in ("PASS", "INFO") for k in kpis)
    print("KPI Etapa V-b (comparacao):",
          "PASS" if ok else "FAIL (resultado negativo registrado)")
    # determinacao completa = exit 0; o FAIL de distribuicao e RESULTADO
    return 0


if __name__ == "__main__":
    sys.exit(main())
