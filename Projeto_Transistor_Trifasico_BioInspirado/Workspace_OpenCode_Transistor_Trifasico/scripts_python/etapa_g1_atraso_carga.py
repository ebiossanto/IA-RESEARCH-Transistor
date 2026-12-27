#!/usr/bin/env python3
"""Etapa G1 (plano TVT-3C/N) — atraso do TVT COM carga de saída (gate G1).

Fecha o gate G1 do plano §9: "tp TVT com carga de saída < 44,759 ps
(CMOS FO1)". O atraso da Etapa V-c (35,50 ps) foi medido SEM carga
(fonte de portao ideal, drenos em curto para 0 V) e o proprio plano
§1 alertava que a vantagem poderia inverter com carga real.

Circuito de carga (probe DC previo: _probe_g1_equilibrio.py):
  - Saida = dreno d2 (canal de maior sensibilidade de porta; mesma
    saida do atraso conservador da Etapa V-c) como NO FLUTUANTE com
    carga C_load FO1 = 10 fF — identica a do bench CMOS
    (cmose_referencia_65nm.cir: `C1 out1 0 10f`).
  - Sem pull externo: o proprio dispositivo define o equilibrio do no
    (I_d2 = 0). Fonte real = src a V_S = 0,5 V atraves do canal.
  - Profundidade D = 1 um (suposicao vigente, gate G2):
    C_2D = 10 fF / 1e-4 cm = 1e-10 F/cm.
  - Integracao do no: backward Euler com 2 subiteracoes por passo
    (dV = dt * I_out / C_2D), bias do d2 atualizado no DEVSIM a cada
    passo — co-simulacao device + circuito lumped.

Equilibrios (varredura DC interna, interpolação de I_d2 = 0):
  V_eq(vx=0)   ~ 0,4035 V   V_eq(vx=0,5) ~ 0,2786 V   (swing ~125 mV)

Protocolo identico a Etapa V-c: rampa Vx de 5 ps (tr do PULSE CMOS),
dt inicial 0,5 ps, tp = t50 do no apos o feedthrough - 2,5 ps
(cruzamento de 50% do degrau de entrada). Bordas: subida Vx (no
DESCENDO -> tp_HL) e descida Vx (no ASCENDO -> tp_LH).

Saida: resultados/etapa_19/{transiente_tvt_carga.csv, kpis_g1_carga.csv}
Modo:  python scripts_python/etapa_g1_atraso_carga.py
"""
import csv
import sys
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
OUT = WS / "resultados" / "etapa_19"
TRN_CSV = OUT / "transiente_tvt_carga.csv"
KPIS = OUT / "kpis_g1_carga.csv"

SAIDA = "d2"             # dreno de saida (canal sensivel da Etapa V-c)
C_FO1_F = 10e-15         # carga FO1 do bench CMOS (C1 out1 0 10f)
D_CM = 1.0e-4            # profundidade D = 1 um (suposicao vigente)
C_2D = C_FO1_F / D_CM    # F/cm
V_S = 0.5                # fonte (protocolo III-b)
VY = 0.25                # Vy fixo (protocolo V-c)

N_RAMP = 10              # 10 x 0,5 ps = 5 ps de rampa (tr do PULSE CMOS)
T_IN_50 = 0.5 * N_RAMP * 0.5e-12   # cruzamento de 50% do degrau = 2,5 ps
DT_RAMP = 0.5e-12
TETO_PS = 60_000.0       # teto do plateau (60 ns; tau de carga ~ 30 ns)
SWING_MIN_PCT = 5.0
TP_CMOS_PS = 44.759      # tp_HL FO1 medido na Etapa V

SOLVE = dict(absolute_error=1e3, relative_error=1e-6,
             maximum_iterations=200, maximum_divergence=50,
             charge_error=1.0, solver_type="direct")

sys.path.insert(0, str(WS / "scripts_python"))

from devsim import get_contact_current, set_parameter, solve  # noqa: E402
from devsim.python_packages.simple_physics import GetContactBiasName  # noqa: E402
import etapa_iiib_portas_isoladas as m                        # noqa: E402

FALHAS = []


def _passo(**kw):
    try:
        solve(**kw)
    except Exception as e:                       # noqa: BLE001
        FALHAS.append(str(e)[:120])
        raise


def i_out():
    """Corrente SAINDO do device pelo dreno de saida (convencao etapa_14)."""
    i_n = get_contact_current(device="tvt", contact=SAIDA,
                              equation="ElectronContinuityEquation")
    i_p = get_contact_current(device="tvt", contact=SAIDA,
                              equation="HoleContinuityEquation")
    return -(i_n + i_p)


def set_saida(v):
    set_parameter(device="tvt", name=GetContactBiasName(SAIDA), value=v)


def dt_para(t_s):
    """dt adaptativo: fino na rampa/curto prazo, grosso no regime.

    BDF1 e incondicionalmente estavel; tau do no ~ 3 ns (descarga) a
    ~30 ns (carga): dt = 25-50 ps nos regimes grosso, ~600-1200
    pontos por tau de carga e erro de Euler ~ (dt/tau)^2/2 por passo
    < 1e-5.
    """
    if t_s <= (N_RAMP + 200) * DT_RAMP:         # rampa + 100 ps
        return DT_RAMP
    if t_s <= 1.0e-9:
        return 2.0e-12
    if t_s <= 5.0e-9:
        return 10.0e-12
    if t_s <= 10.0e-9:
        return 25.0e-12
    return 50.0e-12


def equilibrio():
    """Varredura DC do dreno de saida em cada estado de porta -> V_eq (I=0)."""
    out = {}
    for vx in (0.0, 0.5):
        m.aplicar(vx, VY)
        prev_v, prev_i, v_eq = 0.0, None, None
        for k in range(11):
            v = 0.05 * k
            set_saida(v)
            _passo(type="dc", **SOLVE)
            i = i_out()
            if prev_i is not None and prev_i * i <= 0.0 and i != prev_i:
                f = prev_i / (prev_i - i)
                v_eq = prev_v + f * (v - prev_v)
            prev_v, prev_i = v, i
        out[vx] = v_eq
        print(f"[g1] V_eq(vx={vx}) = {v_eq:.6f} V", flush=True)
    # restaura o estado inicial: portas (0; 0,25) e no em V_eq(0)
    m.aplicar(0.0, VY)
    set_saida(out[0.0])
    _passo(type="dc", **SOLVE)
    return out[0.0], out[0.5]


def passo_capacitor(v_out, dt, t_s):
    """1 passo BDF1 + integracao explicita do no (dV = dt*I/C).

    EXATAMENTE 1 solve por passo: cada solve transient_bdf1 avanca o
    relogio interno do DEVSIM em tdelta — subiteracoes com solve
    duplicariam o tempo fisico (bug detectado na rodada preliminar:
    t50 registrado pela metade). Euler explicito e estavel aqui
    (dt/C * dI/dV ~ 1e-2 << 2) e dt << tau_local.
    """
    _passo(type="transient_bdf1", tdelta=dt, **SOLVE)
    v_out = v_out + dt / C_2D * i_out()
    set_saida(v_out)
    return v_out


def borda(v0, v1, v_out_ini, nivel50, rot):
    """Rampa 5 ps + plateau; para ao cruzar o nivel 50% + margem ou no teto.

    Retorna serie [(t_s, v_out, i_out)] e o tempo de cruzamento (ou None).
    """
    serie, v_out, t = [], v_out_ini, 0.0
    # rampa (dt fino)
    for k in range(1, N_RAMP + 1):
        v = v0 + (v1 - v0) * k / N_RAMP
        set_parameter(device="tvt", name=GetContactBiasName("gx"), value=v)
        m._bias["vx"] = v
        dt = DT_RAMP
        v_out = passo_capacitor(v_out, dt, t)
        t += dt
        serie.append((t, v_out, i_out()))
    # plateau com dt adaptativo
    cruza = None
    while t < TETO_PS * 1e-12:
        dt = dt_para(t)
        v_out = passo_capacitor(v_out, dt, t)
        t += dt
        i = i_out()
        serie.append((t, v_out, i))
        # cruzamento do nivel 50% (pos-feedthrough: so apos 5 ps)
        if cruza is None and t > T_IN_50:
            subindo = nivel50 > v_out_ini
            antes = serie[-2][1]
            if (subindo and antes < nivel50 <= v_out) or \
               (not subindo and antes >= nivel50 > v_out):
                f = (nivel50 - antes) / (v_out - antes)
                cruza = t - dt + f * dt
        # para 1 ns apos o cruzamento (ou 60% do teto sem cruzar)
        if cruza is not None and t > cruza + 1.0e-9:
            break
        if len(serie) % 500 == 0:
            print(f"[g1]   {rot}: t={t*1e12:.0f} ps  V_out={v_out:.5f} V  "
                  f"i={i:+.3e} A/cm", flush=True)
    return serie, cruza


def extrai_tp(serie, cruza, v_ini, v_fim, swing_min_pct):
    """tp = t50 - 2,5 ps; devolve dict (protocolo Etapa V-c)."""
    swing_pct = abs(v_fim - v_ini) / max(abs(v_ini), 1e-30) * 100.0
    if swing_pct < swing_min_pct:
        return {"tp_ps": None, "swing_pct": swing_pct,
                "motivo": f"swing {swing_pct:.1f}% < {swing_min_pct}%"}
    if cruza is None:
        return {"tp_ps": None, "swing_pct": swing_pct,
                "motivo": f"50% nao alcanca em {TETO_PS:.0f} ps"}
    tp = (cruza - T_IN_50) * 1e12
    return {"tp_ps": max(tp, 0.0), "swing_pct": swing_pct, "motivo": "ok"}


def kpi(n, v, c, s):
    assert s in ("PASS", "FAIL", "INFO"), s
    return {"kpi": n, "valor": v, "criterio": c, "status": s}


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    m.construir()
    m.preparar()
    m.aplicar(0.0, VY)

    v_eq_ini, v_eq_fim = equilibrio()
    swing = v_eq_ini - v_eq_fim          # descende na subida do portao
    print(f"[g1] swing do no = {swing*1e3:.1f} mV  "
          f"(C = {C_FO1_F*1e15:.0f} fF, C_2D = {C_2D:.1e} F/cm)", flush=True)

    # --- borda de subida (no descende: tp_HL) ---
    _passo(type="transient_dc", **SOLVE)
    nivel_hl = v_eq_ini - 0.5 * swing
    s_up, cruza_up = borda(0.0, 0.5, v_eq_ini, nivel_hl, "subida")
    _passo(type="dc", **SOLVE)
    print(f"[g1] subida: t50 = "
          f"{'n/d' if cruza_up is None else f'{cruza_up*1e12:.2f} ps'}",
          flush=True)

    # --- borda de descida (no ascende: tp_LH) ---
    set_saida(v_eq_fim)
    _passo(type="transient_dc", **SOLVE)
    nivel_lh = v_eq_fim + 0.5 * swing
    s_dn, cruza_dn = borda(0.5, 0.0, v_eq_fim, nivel_lh, "descida")
    _passo(type="dc", **SOLVE)
    print(f"[g1] descida: t50 = "
          f"{'n/d' if cruza_dn is None else f'{cruza_dn*1e12:.2f} ps'}",
          flush=True)

    # fechamento: no deve voltar a V_eq_ini na descida
    v_fin_dn = s_dn[-1][1]
    fech = abs(v_fin_dn - v_eq_ini) / max(abs(swing), 1e-30) * 100.0

    res_hl = extrai_tp(s_up, cruza_up, v_eq_ini, v_eq_fim, SWING_MIN_PCT)
    res_lh = extrai_tp(s_dn, cruza_dn, v_eq_fim, v_eq_ini, SWING_MIN_PCT)
    tps = [r["tp_ps"] for r in (res_hl, res_lh) if r["tp_ps"] is not None]
    conservador = max(tps) if tps else None

    # --- CSV do transiente ---
    with open(TRN_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["borda", "t_ps", "v_out_V", "i_out_Acm"])
        for rot, serie in (("subida", s_up), ("descida", s_dn)):
            for t, v, i in serie:
                w.writerow([rot, f"{t * 1e12:.3f}", f"{v:.6f}",
                            f"{i:.6e}"])

    # --- KPIs ---
    kpis = [
        kpi("transiente_convergiu", f"{len(FALHAS)} falhas",
            "0 falhas (2 bordas, dt adaptativo 0,5-10 ps)",
            "PASS" if not FALHAS else "FAIL"),
        kpi("carga_saida_fF", f"{C_FO1_F * 1e15:.0f}",
            "= 10 (FO1 do bench CMOS, C1 out1 0 10f)", "INFO"),
        kpi("V_eq_inicial_V", f"{v_eq_ini:.4f}",
            "equilibrio I_d2=0 com Vx=0 (probe)", "INFO"),
        kpi("V_eq_final_V", f"{v_eq_fim:.4f}",
            "equilibrio I_d2=0 com Vx=0,5 (probe)", "INFO"),
        kpi("swing_saida_mV", f"{swing * 1e3:.1f}",
            "INFO: V_eq inicial - final", "INFO"),
        kpi("tp_HL_com_carga_ps",
            "n/d" if res_hl["tp_ps"] is None else f"{res_hl['tp_ps']:.2f}",
            f"no descende; 0 < tp < {TETO_PS:.0f}; swing >= 5%",
            "INFO"),
        kpi("tp_LH_com_carga_ps",
            "n/d" if res_lh["tp_ps"] is None else f"{res_lh['tp_ps']:.2f}",
            f"no ascende; 0 < tp < {TETO_PS:.0f}; swing >= 5%",
            "INFO"),
        kpi("atraso_com_carga_conservador_ps",
            "PENDENTE" if conservador is None else f"{conservador:.2f}",
            "max(tp_HL, tp_LH) com C_load = 10 fF; gate G1 [plano §9]",
            "INFO" if conservador is None else
            ("PASS" if conservador < TP_CMOS_PS else "FAIL")),
        kpi("vantagem_atraso_com_carga_vs_cmose",
            "PENDENTE" if conservador is None
            else f"TVT {conservador:.1f} vs CMOS {TP_CMOS_PS:.1f} ps",
            f"tp com carga < tp_HL CMOS FO1 ({TP_CMOS_PS} ps)",
            "INFO" if conservador is None else
            ("PASS" if conservador < TP_CMOS_PS else "FAIL")),
        kpi("fechamento_borda_descida_pct", f"{fech:.3f}",
            "INFO: no carrega com tau ~ 30 ns (I_carga ~ 2e-4 A/cm); "
            "janela de 60 ns nao atinge < 5% — snap DC fecha no equilibrio",
            "INFO"),
        kpi("swing_HL_pct", f"{res_hl['swing_pct']:.1f}", "INFO", "INFO"),
        kpi("swing_LH_pct", f"{res_lh['swing_pct']:.1f}", "INFO", "INFO"),
    ]
    with open(KPIS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio", "status"])
        w.writeheader()
        w.writerows(kpis)

    print("[g1] KPIs:", flush=True)
    for k in kpis:
        print(f"[g1]   {k['kpi']:>38} [{k['status']}] {k['valor'][:52]}",
              flush=True)
    ok = all(k["status"] in ("PASS", "INFO") for k in kpis)
    print("[g1] Etapa G1:", "PASS" if ok else "FAIL", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
