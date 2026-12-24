#!/usr/bin/env python3
"""Etapa V (plano TVT-3C/N) — celula de referencia CMOS em ngspice.

Depois das Etapas I..IV-c (dispositivo TVT no DEVSIM), esta etapa monta a
**referencia CMOS** exigida pelo plano (p.10) e pelo NEXT_STEPS §4.4: um
inversor FO1/FO4 com modelo BSIM4 de um no real (PTM 65nm bulk), extraindo
as metricas que servirao de base para a comparacao tecnologica:

  Vm, VIL/VIH, ruidos NML/NMH (DC) · tpHL/tpLH FO1 e FO4 (transiente)
  · energia por operacao E_op (integral de VDD*i(Vdd)) · potencia estatica

Saida: resultados/etapa_12/{vtc,transiente}_cmose_65nm.csv + kpis_etapa_v.csv

Modo:  python scripts_python/etapa_v_cmose.py
"""
import csv
import math
import subprocess
import sys
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
DECK = WS / "spice_circuitos" / "cmose_referencia_65nm.cir"
OUT = WS / "resultados" / "etapa_12"
NGSPICE = "ngspice"

VDD = 1.1
VTC_CSV = OUT / "vtc_cmose_65nm.csv"
TRN_CSV = OUT / "transiente_cmose_65nm.csv"
KPIS = OUT / "kpis_etapa_v.csv"

# limites de sanidade (nao sao KPIs do plano: sao checagens do benchmark)
VM_MIN, VM_MAX = 0.4 * VDD, 0.6 * VDD
TP_MAX_PS = 50.0
EOP_MAX_FJ = 100.0


# --------------------------------------------------------------------------
def rodar_ngspice():
    OUT.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(
        [NGSPICE, "-b", str(DECK.relative_to(WS)),
         "-o", str((OUT / "ngspice_v.log").relative_to(WS))],
        cwd=str(WS), capture_output=True, text=True, timeout=600)
    vtc, trn = OUT / "vtc_raw.txt", OUT / "trans_raw.txt"
    if r.returncode != 0 or not (vtc.exists() and trn.exists()):
        raise RuntimeError(
            f"ngspice rc={r.returncode}: {(r.stderr or r.stdout)[-600:]}")
    return vtc, trn


def ler_wrdata(caminho):
    linhas = []
    with open(caminho, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln or ln.startswith(("*", "#")):
                continue
            vals = [float(x) for x in ln.split()]
            if vals:
                linhas.append(vals)
    return linhas


# --------------------------------------------------------------------------
# metricas do DC (VTC)
# --------------------------------------------------------------------------
def metricas_dc(vtc):
    # colunas: escala, v(out1), v(in)
    out = [r[1] for r in vtc]
    vin = [r[2] for r in vtc]
    g = [(out[i + 1] - out[i]) / (vin[i + 1] - vin[i])
         for i in range(len(vin) - 1)]

    # Vm: v(out) == v(in)
    vm = None
    for i in range(len(vin) - 1):
        d0, d1 = out[i] - vin[i], out[i + 1] - vin[i + 1]
        if d0 == 0.0:
            vm = vin[i]
            break
        if d0 * d1 < 0.0:
            t = d0 / (d0 - d1)
            vm = vin[i] + t * (vin[i + 1] - vin[i])
            break

    # VIL/VIH: ganho = -1 (1a e 2a cruzamento de derivada)
    cruz = []
    for i in range(len(g)):
        if (g[i] + 1.0) * (g[i + 1] + 1.0) < 0.0:
            t = (g[i] + 1.0) / (g[i] + 1.0 - (g[i + 1] + 1.0))
            cruz.append(vin[i] + t * (vin[i + 1] - vin[i]))
            if len(cruz) == 2:
                break
    vil, vih = (cruz + [None, None])[:2] if len(cruz) >= 2 else (None, None)
    nml = vil if vil is not None else None          # V_OL = 0
    nmh = VDD - vih if vih is not None else None    # V_OH = VDD
    return {"Vm_V": vm, "VIL_V": vil, "VIH_V": vih,
            "NML_V": nml, "NMH_V": nmh, "vin": vin, "vout": out}


# --------------------------------------------------------------------------
# metricas do transiente
# --------------------------------------------------------------------------
def _cruza(t, v, alvo, inicio, fim, subindo):
    """Cruzamento de v=alvo em [inicio,fim] com interpolacao linear."""
    for i in range(len(t) - 1):
        if not (inicio <= t[i] <= fim):
            continue
        a, b = v[i], v[i + 1]
        if (subindo and a < alvo <= b) or (not subindo and a > alvo >= b):
            f = (alvo - a) / (b - a)
            return t[i] + f * (t[i + 1] - t[i])
    return None


def metricas_trans(trn):
    # colunas: escala, v(out1), v(out2), v(in), i(Vdd1), i(Vdd2)
    t = [r[0] for r in trn]
    o1 = [r[1] for r in trn]
    o2 = [r[2] for r in trn]
    vin = [r[3] for r in trn]
    ivdd = [r[4] for r in trn]      # ramo FO1 (celula de referencia)
    ivdd2 = [r[5] for r in trn]     # ramo FO4

    # bordas de Vin: subidas (~10-15p, ~1.01n, ~2.01n) e descidas
    # (~515p, ~1.515n, ~2.515n) — cruzamento de VDD/2 com interpolação
    sobe, desce = [], []
    for i in range(len(t) - 1):
        if vin[i] < VDD / 2 <= vin[i + 1]:
            f = (VDD / 2 - vin[i]) / (vin[i + 1] - vin[i])
            sobe.append(t[i] + f * (t[i + 1] - t[i]))
        elif vin[i] >= VDD / 2 > vin[i + 1]:
            f = (vin[i] - VDD / 2) / (vin[i] - vin[i + 1])
            desce.append(t[i] + f * (t[i + 1] - t[i]))
    # regime estabelecido: 2a subida (Vin sobe -> out cai: tpHL) e
    # 1a descida apos ela (Vin desce -> out sobe: tpLH)
    t_rise = sobe[1] if len(sobe) > 1 else (sobe[0] if sobe else None)
    t_fall = next((x for x in desce if t_rise and x > t_rise), None)

    def atraso(out, borda, subindo_out):
        if borda is None:
            return None
        tc = _cruza(t, out, VDD / 2, borda - 50e-12, borda + 200e-12,
                    subindo_out)
        return None if tc is None else (tc - borda) * 1e12   # ps

    tp_hl = atraso(o1, t_rise, subindo_out=False)
    tp_lh = atraso(o1, t_fall, subindo_out=True)
    tp_hl_f4 = atraso(o2, t_rise, subindo_out=False)

    # janela de 1 ciclo estabelecido: 2a subida -> 3a subida de Vin
    if len(sobe) > 2:
        t0, t1 = sobe[1], sobe[2]
    elif sobe:
        t0, t1 = sobe[0], sobe[0] + 1e-9
    else:
        t0 = t1 = None

    e_ciclo = p_static = None
    if t0 is not None:
        # trapezio sobre VDD * (-i(Vdd))  [entrega de energia ao circuito]
        e = 0.0
        for i in range(len(t) - 1):
            if not (t0 <= t[i] < t1):
                continue
            dt = t[i + 1] - t[i]
            p0 = -VDD * ivdd[i]
            p1 = -VDD * ivdd[i + 1]
            e += 0.5 * (p0 + p1) * dt
        e_ciclo = e * 1e15                       # J -> fJ (ciclo completo)
        # estatica: janela com Vin em 0 (100p..450p), fora das bordas
        ps = [-VDD * ivdd[i] for i in range(len(t))
              if 100e-12 <= t[i] <= 450e-12]
        p_static = sum(ps) / len(ps) if ps else None

    swing = (max(o1), min(o1))
    return {"tp_HL_FO1_ps": tp_hl, "tp_LH_FO1_ps": tp_lh,
            "tp_HL_FO4_ps": tp_hl_f4, "E_ciclo_fJ": e_ciclo,
            "P_static_W": p_static, "swing": swing,
            "t": t, "o1": o1, "o2": o2, "vin": vin,
            "ivdd": ivdd, "ivdd2": ivdd2}


# --------------------------------------------------------------------------
def gravar_csvs(dc, tr):
    with open(VTC_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["vin_V", "vout_V"])
        for a, b in zip(dc["vin"], dc["vout"]):
            w.writerow([f"{a:.5f}", f"{b:.5f}"])

    with open(TRN_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "v_out1_V", "v_out2_V", "v_in_V",
                    "i_vdd1_A", "i_vdd2_A"])
        for i in range(len(tr["t"])):
            w.writerow([f"{tr['t'][i]:.12e}", f"{tr['o1'][i]:.6e}",
                        f"{tr['o2'][i]:.6e}", f"{tr['vin'][i]:.6e}",
                        f"{tr['ivdd'][i]:.6e}", f"{tr['ivdd2'][i]:.6e}"])


def kpi(nome, valor, criterio, status):
    assert status in ("PASS", "FAIL", "INFO"), status
    return {"kpi": nome, "valor": valor, "criterio": criterio,
            "status": status}


def gravar_kpis(dc, tr):
    e_op = None
    if tr["E_ciclo_fJ"] is not None:
        e_op = tr["E_ciclo_fJ"] / 2.0     # 1 subida + 1 descida por ciclo

    def fmt(x, nd=4):
        return "" if x is None else f"{x:.{nd}f}"

    vm = dc["Vm_V"]
    kpis = [
        kpi("VDD_V", f"{VDD:.2f}", "PTM 65nm nominal", "INFO"),
        kpi("Vm_V", fmt(vm),
            f"em [{VM_MIN:.3f}, {VM_MAX:.3f}] (0,4..0,6 x VDD)",
            "PASS" if vm and VM_MIN <= vm <= VM_MAX else "FAIL"),
        kpi("NML_V", fmt(dc["NML_V"]), "> 0",
            "PASS" if (dc["NML_V"] or 0) > 0 else "FAIL"),
        kpi("NMH_V", fmt(dc["NMH_V"]), "> 0",
            "PASS" if (dc["NMH_V"] or 0) > 0 else "FAIL"),
        kpi("tp_HL_FO1_ps", fmt(tr["tp_HL_FO1_ps"], 3),
            f"> 0 e < {TP_MAX_PS:.0f} ps",
            "PASS" if tr["tp_HL_FO1_ps"] and 0 < tr["tp_HL_FO1_ps"]
            < TP_MAX_PS else "FAIL"),
        kpi("tp_LH_FO1_ps", fmt(tr["tp_LH_FO1_ps"], 3),
            f"> 0 e < {TP_MAX_PS:.0f} ps",
            "PASS" if tr["tp_LH_FO1_ps"] and 0 < tr["tp_LH_FO1_ps"]
            < TP_MAX_PS else "FAIL"),
        kpi("tp_HL_FO4_ps", fmt(tr["tp_HL_FO4_ps"], 3),
            "INFO (carga 40 fF; referencia de fanout)",
            "INFO"),
        kpi("E_op_fJ", fmt(e_op, 3),
            f"< {EOP_MAX_FJ:.0f} fJ (ramo FO1: E_ciclo/2, sem carga FO4)",
            "PASS" if e_op and 0 < e_op < EOP_MAX_FJ else "FAIL"),
        kpi("P_static_W", f"{tr['P_static_W']:.3e}"
            if tr["P_static_W"] is not None else "",
            "INFO (janela Vin=0, fora das bordas)", "INFO"),
        kpi("swing_out_V",
            f"{tr['swing'][0]:.3f}..{tr['swing'][1]:.3f}",
            "INFO (rail-to-rail esperado)", "INFO"),
    ]
    with open(KPIS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio",
                                          "status"])
        w.writeheader()
        w.writerows(kpis)
    return kpis


# --------------------------------------------------------------------------
def main():
    print("[1/4] ngspice -b cmose_referencia_65nm.cir ...", flush=True)
    vtc, trn = rodar_ngspice()
    print("[2/4] extraindo metricas DC/transiente ...", flush=True)
    dc = metricas_dc(ler_wrdata(vtc))
    tr = metricas_trans(ler_wrdata(trn))
    print("[3/4] gravando CSVs ...", flush=True)
    gravar_csvs(dc, tr)
    kpis = gravar_kpis(dc, tr)
    print("[4/4] KPIs:", flush=True)
    for k in kpis:
        print(f"  {k['kpi']:>16} = {k['valor']:>12}  [{k['status']}]")
    ok = all(k["status"] in ("PASS", "INFO") for k in kpis)
    print("KPI Etapa V (referencia CMOS):", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
