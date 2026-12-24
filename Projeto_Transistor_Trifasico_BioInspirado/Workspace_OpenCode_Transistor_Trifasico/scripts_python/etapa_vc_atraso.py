#!/usr/bin/env python3
"""Etapa V-c (plano TVT-3C/N) — atraso de chaveamento do TVT (DEVSIM transient).

Fecha a metrica PENDENTE da Etapa V-b (comparacao TVT vs CMOS): o ATRASO.

Metodo (setup oficial DEVSIM):
  - Poisson elastico (sem time_node_model) + continuity com time_node_model
    (CreateSiliconDriftDiffusion) -> solve transient_dc -> transient_bdf1,
    dt = 0,5 ps, charge_error=1.0.
  - Rampa de portao de 5 ps (mesmo tr do bench CMOS: PULSE(0 1.1 10p 5p 5p)),
    duas bordas: subida Vx 0->0,5 V e descida 0,5->0 V, 150 ps de plateau.
  - Observavel: correntes de contato (A/cm) nos 3 drenos + fonte.

Atraso (definicao documentada):
  O degrau gera um pico capacitivo instantaneo (feedthrough do C_ox) que NAO
  e chaveamento. Mede-se o cruzamento de 50% entre o PICO e o estado final,
  apos o pico, descontando o cruzamento de 50% do degrau de entrada (2,5 ps):
      tp = t50_pos_feedthrough - 2,5 ps
  Canal com swing < 5% nao tem atraso definido (registrado como n/d).

Referencia CMOS (Etapa V, resultados/etapa_12): tp_HL FO1 = 44,759 ps.

Suposicoes explicitas:
  - fonte de portao ideal (sem resistencia de serie) e SEM carga de saida:
    o atraso medido e INTRINSECO (RC do canal ~ R_ch*C_g ~ 90 ps).
  - V_S = 0,5 V (protocolo III-b); estado inicial (0,0,25)/(0,5,0,25).

Saida: resultados/etapa_14/{transiente_tvt.csv, kpis_etapa_vc}.csv
Modo:  python scripts_python/etapa_vc_atraso.py
"""
import csv
import sys
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
OUT = WS / "resultados" / "etapa_14"
TRN_CSV = OUT / "transiente_tvt.csv"
KPIS = OUT / "kpis_etapa_vc.csv"

DT = 0.5e-12          # passo temporal (igual ao maxstep do bench CMOS)
N_RAMP = 10           # 10 x 0,5 ps = 5 ps de rampa (tr do PULSE CMOS)
N_PLAT = 300          # 300 x 0,5 ps = 150 ps de plateau
T_IN_50 = 0.5 * N_RAMP * DT   # cruzamento de 50% do degrau = 2,5 ps
SWING_MIN_PCT = 5.0   # swing minimo para definir atraso
TP_CMOS_PS = 44.759   # tp_HL FO1 medido na Etapa V

SOLVE = dict(absolute_error=1e3, relative_error=1e-6,
             maximum_iterations=200, maximum_divergence=50,
             charge_error=1.0, solver_type="direct")

sys.path.insert(0, str(WS / "scripts_python"))

from devsim import set_parameter, solve          # noqa: E402
from devsim.python_packages.simple_physics import GetContactBiasName  # noqa: E402
import etapa_iiib_portas_isoladas as m           # noqa: E402

FALHAS = []


def _passo(**kw):
    """solve() com captura de falha (registra e re-lanca)."""
    try:
        solve(**kw)
    except Exception as e:                       # noqa: BLE001
        FALHAS.append(str(e)[:120])
        raise


def correntes():
    """Correntes de contato (A/cm), sinal convencional de saida."""
    c = m.correntes()
    return {q: -c[q] for q in (*m.DRENOS, "src")}


def borda(v0, v1):
    """Rampa de 5 ps + plateau de 150 ps; retorna serie [(t, correntes)]."""
    serie = []
    for k in range(1, N_RAMP + 1):
        v = v0 + (v1 - v0) * k / N_RAMP
        set_parameter(device="tvt", name=GetContactBiasName("gx"), value=v)
        m._bias["vx"] = v
        _passo(type="transient_bdf1", tdelta=DT, **SOLVE)
        serie.append((k * DT, correntes()))
    for k in range(N_RAMP + 1, N_RAMP + N_PLAT + 1):
        _passo(type="transient_bdf1", tdelta=DT, **SOLVE)
        serie.append((k * DT, correntes()))
    return serie


def extrai_atraso(serie, a0, af):
    """tp = t50_pos_feedthrough - 2,5 ps. Tambem retorna pico e swing %.

    serie: [(t_s, valor)] de UM canal (float, nao dict).
    """
    swing_pct = abs(af - a0) / max(abs(a0), 1e-30) * 100.0
    vals = list(serie)
    if swing_pct < SWING_MIN_PCT:
        return {"tp_ps": None, "pico": None, "t_pico_ps": None,
                "swing_pct": swing_pct,
                "motivo": f"swing {swing_pct:.1f}% < {SWING_MIN_PCT}%"}

    # overshoot: extremo alem do final, na direcao da mudanca
    pico_t, pico_v = (max(vals, key=lambda x: x[1]) if af > a0
                      else min(vals, key=lambda x: x[1]))
    tem_overshoot = (abs(pico_v - af) > 0.02 * abs(af - a0)
                     and pico_t < 0.9 * vals[-1][0])
    if tem_overshoot:
        nivel = 0.5 * (pico_v + af)
        cruz = next((t for t, r in vals if t > pico_t
                     and (r <= nivel if af < pico_v else r >= nivel)), None)
    else:
        # monotono: 50% entre inicial e final
        nivel = 0.5 * (a0 + af)
        cruz = next((t for t, r in vals
                     if (r >= nivel if af > a0 else r <= nivel)), None)
    if cruz is None:
        return {"tp_ps": None, "pico": pico_v, "t_pico_ps": pico_t * 1e12,
                "swing_pct": swing_pct, "motivo": "50% nao alcanca no plateau"}
    tp = (cruz - T_IN_50) * 1e12
    return {"tp_ps": max(tp, 0.0), "pico": pico_v,
            "t_pico_ps": pico_t * 1e12, "swing_pct": swing_pct,
            "motivo": "ok (feedthrough)" if tem_overshoot else "monotono"}


def kpi(n, v, c, s):
    assert s in ("PASS", "FAIL", "INFO"), s
    return {"kpi": n, "valor": v, "criterio": c, "status": s}


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    m.construir()
    m.preparar()
    m.aplicar(0.0, 0.25)
    _passo(type="transient_dc", **SOLVE)
    ini = correntes()
    print(f"[vc] inicial (0;0,25): d1={ini['d1']:.4e} d2={ini['d2']:.4e}",
          flush=True)

    # --- borda de subida (t=0 grava o DC inicial exato) ---
    s_up = [(0.0, ini)] + borda(0.0, 0.5)
    _passo(type="dc", **SOLVE)
    fin_up = correntes()

    # --- borda de descida (reancora o tempo apos snap DC) ---
    _passo(type="transient_dc", **SOLVE)
    ini_dn = correntes()
    s_dn = [(0.0, ini_dn)] + borda(0.5, 0.0)
    _passo(type="dc", **SOLVE)
    fin_dn = correntes()

    # fechamento: estado final da descida deve voltar ao inicial
    fech = abs(fin_dn["d1"] - ini["d1"]) / abs(ini["d1"]) * 100.0

    # --- extracao ---
    res = {}
    for rot, serie, a0, af in (("subida", s_up, ini, fin_up),
                               ("descida", s_dn, ini_dn, fin_dn)):
        for q in ("d1", "d2", "d0"):
            sq = [(t, r[q]) for t, r in serie]
            res[(rot, q)] = extrai_atraso(sq, a0[q], af[q])
            r = res[(rot, q)]
            print(f"[vc] {rot:>7} {q}: a0={a0[q]:.3e} af={af[q]:.3e} "
                  f"swing={r['swing_pct']:.1f}%  "
                  f"tp={r['tp_ps'] if r['tp_ps'] is None else round(r['tp_ps'], 2)}"
                  f"  ({r['motivo']})", flush=True)

    # --- CSV do transiente ---
    with open(TRN_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["borda", "t_ps", "i_d0_Acm", "i_d1_Acm", "i_d2_Acm",
                    "i_src_Acm"])
        for rot, serie in (("subida", s_up), ("descida", s_dn)):
            for t, r in serie:
                w.writerow([rot, f"{t * 1e12:.3f}", f"{r['d0']:.6e}",
                            f"{r['d1']:.6e}", f"{r['d2']:.6e}",
                            f"{r['src']:.6e}"])

    # --- KPIs ---
    tps = [res[k]["tp_ps"] for k in res
           if k[1] in ("d1", "d2") and res[k]["tp_ps"] is not None]
    conservador = max(tps) if tps else None
    pico_d1 = res[("subida", "d1")]

    kpis = [
        kpi("transiente_convergiu", f"{len(FALHAS)} falhas",
            "0 falhas em 2 bordas x 310 passos",
            "PASS" if not FALHAS else "FAIL"),
        kpi("bordas_medidas", "2/2 (subida+descida)", "= 2", "PASS"),
        kpi("atraso_subida_d1_ps",
            "n/d" if res[("subida", "d1")]["tp_ps"] is None
            else f"{res[('subida', 'd1')]['tp_ps']:.2f}",
            "0 < tp < 500 (swing >= 5%)", "INFO"),
        kpi("atraso_descida_d1_ps",
            "n/d" if res[("descida", "d1")]["tp_ps"] is None
            else f"{res[('descida', 'd1')]['tp_ps']:.2f}",
            "0 < tp < 500 (swing >= 5%)", "INFO"),
        kpi("atraso_subida_d2_ps",
            "n/d" if res[("subida", "d2")]["tp_ps"] is None
            else f"{res[('subida', 'd2')]['tp_ps']:.2f}",
            "0 < tp < 500 (swing >= 5%)", "INFO"),
        kpi("atraso_descida_d2_ps",
            "n/d" if res[("descida", "d2")]["tp_ps"] is None
            else f"{res[('descida', 'd2')]['tp_ps']:.2f}",
            "0 < tp < 500 (swing >= 5%)", "INFO"),
        kpi("atraso_conservador_ps",
            "PENDENTE" if conservador is None else f"{conservador:.2f}",
            "max dos canais/bordas; fonte da Etapa V-b", "INFO"),
        kpi("vantagem_atraso_vs_cmose",
            "PENDENTE" if conservador is None
            else f"TVT {conservador:.1f} vs CMOS {TP_CMOS_PS:.1f} ps",
            f"atraso_TVT < tp_HL CMOS ({TP_CMOS_PS} ps) [plano §9]",
            "INFO" if conservador is None
            else ("PASS" if conservador < TP_CMOS_PS else "FAIL")),
        kpi("feedthrough_d1_subida",
            f"pico {pico_d1['pico']:.4e} A/cm @ {pico_d1['t_pico_ps']:.1f} ps",
            "INFO: acoplamento capacitivo direto (nao e chaveamento)",
            "INFO"),
        kpi("fechamento_borda_descida_pct", f"{fech:.3f}",
            "< 5 (volta ao estado inicial)", "PASS" if fech < 5 else "FAIL"),
        kpi("swing_d1_subida_pct", f"{res[('subida', 'd1')]['swing_pct']:.1f}",
            "INFO", "INFO"),
        kpi("swing_d2_subida_pct", f"{res[('subida', 'd2')]['swing_pct']:.1f}",
            "INFO", "INFO"),
    ]
    with open(KPIS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio", "status"])
        w.writeheader()
        w.writerows(kpis)

    print("[vc] KPIs:", flush=True)
    for k in kpis:
        print(f"[vc]   {k['kpi']:>30} [{k['status']}] {k['valor'][:56]}",
              flush=True)
    ok = all(k["status"] in ("PASS", "INFO") for k in kpis)
    print("[vc] Etapa V-c:", "PASS" if ok else "FAIL", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
