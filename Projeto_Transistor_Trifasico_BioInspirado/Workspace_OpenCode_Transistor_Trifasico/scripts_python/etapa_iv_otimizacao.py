#!/usr/bin/env python3
"""Etapa IV (plano TVT-3C/N) — OTIMIZACAO GEOMETRICA E PARAMETRICA.

Varredura de sensibilidade no dispositivo de portas isoladas (Etapa III-b)
sobre as faixas do plano (pág. 9):

    Dopagem          1e14 .. 1e17 cm^-3
    Oxido de porta     5 .. 50 nm
    Comprimento canal  0,2 .. 2 um   (R_tri do nucleo de Reuleaux)
    Temperatura      250 .. 400 K

Espessura semicondutora (20..100 nm) NAO varia: simulacao 2D -> I_k em A/cm
de espessura, efeito e escala linear analitica (documentado no NEXT_STEPS 1e).

13 configuracoes (base uma unica vez + 3 por parametro):
  nd1e14, base, nd1e16, nd1e17 | tox5, tox10, tox25 | L02, L05, L10
  | T250, T350, T400

Reuso do codigo da III-b (etapa_iiib_portas_isoladas): ND, T e MSH sao
sobrescritos por configuracao. Malha: gerada do template
fem_gmsh_elmer/etapa_iv_nucleo.geo (tokens @...@), exceto a configuracao
base (e equivalentes com lc identico) que reusa malha_etapa_iiib.msh para
comparabilidade direta com a Etapa III-b.

Regra de malha (adaptada a fisica de cada config):
    lambda_D = sqrt(11.9*eps0*Vt/(q*ND))
    lc_fine   = min(R/50,  max(lambda_D/3, 1e-6))
    lc_coarse = min(R/10,  max(2*lambda_D, 4e-6))
    lc_ox     = min(lc_fine, t_ox)
(Em ND=1e17 o lambda_D=13 nm exigiria malha < piso de 10 nm; registro como
 limitacao de resolucao no NEXT_STEPS.)

Modo de uso:
    python scripts_python/etapa_iv_otimizacao.py            # orquestra tudo
    python scripts_python/etapa_iv_otimizacao.py --single base  # 1 config

Saida: resultados/etapa_09/{varredura_parametros,sensibilidade,kpis_etapa_iv}.csv
       resultados/etapa_09/etapa_iv_run.log
"""
import csv
import math
import re
import subprocess
import sys
import traceback
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
FEM = WS / "fem_gmsh_elmer"
OUT = WS / "resultados" / "etapa_09"
TPL = FEM / "etapa_iv_nucleo.geo"
MSH_BASE = FEM / "malha_etapa_iiib.msh"
VARREDURA = OUT / "varredura_parametros.csv"

BASE = {"nd": 1e15, "tox": 50.0, "L": 2.0, "T": 300.0}

CONFIGS = [
    ("nd1e14", {"nd": 1e14}),
    ("base",   {}),
    ("nd1e16", {"nd": 1e16}),
    ("nd1e17", {"nd": 1e17}),
    ("tox5",   {"tox": 5.0}),
    ("tox10",  {"tox": 10.0}),
    ("tox25",  {"tox": 25.0}),
    ("L02",    {"L": 0.2}),
    ("L05",    {"L": 0.5}),
    ("L10",    {"L": 1.0}),
    ("T250",   {"T": 250.0}),
    ("T350",   {"T": 350.0}),
    ("T400",   {"T": 400.0}),
]

GRADE = [
    (0.00, 0.00), (0.25, 0.00), (0.50, 0.00),
    (0.50, 0.25), (0.50, 0.50), (0.25, 0.50),
    (0.00, 0.50), (0.00, 0.25), (0.25, 0.25),
]
V_GM, DELTA_GM = 0.25, 0.05
DFA_MIN = 0.05     # criterio "controle de corrente adequado" (fracao modulada)

CAMPOS = [
    "nome", "ND_cm3", "t_ox_nm", "L_um", "T_K", "malha", "status",
    "cons_max", "I_T_op_Acm", "gm_max_Scm", "curvatura_pct", "dfrac_max",
    "iso_I0", "iso_max",
    "gm_I0_vx", "gm_I0_vy", "gm_I1_vx", "gm_I1_vy", "gm_I2_vx", "gm_I2_vy",
    "controle_adequado",
]


# --------------------------------------------------------------------------
# malha
# --------------------------------------------------------------------------
def lc_da_config(cfg):
    """lc_fine, lc_coarse, lc_ox da regra documentada no docstring."""
    R = cfg["L"] * 1e-4            # um -> cm
    tox = cfg["tox"] * 1e-7        # nm -> cm
    lam = math.sqrt(11.9 * 8.85e-14 * 0.0259 / (1.6e-19 * cfg["nd"]))
    lc_fine = min(R / 50.0, max(lam / 3.0, 1e-6))
    lc_coarse = min(R / 10.0, max(2.0 * lam, 4e-6))
    lc_ox = min(lc_fine, tox)
    return lc_fine, lc_coarse, lc_ox


def _igual(a, b):
    return abs(a - b) <= 1e-9 * max(abs(a), abs(b))


def garantir_malha(nome, cfg):
    """Retorna o caminho .msh; reusa a malha da III-b quando lc identico."""
    lc_fine, lc_coarse, lc_ox = lc_da_config(cfg)
    if (cfg["tox"] == BASE["tox"] and cfg["L"] == BASE["L"]
            and _igual(lc_fine, 4e-6) and _igual(lc_coarse, 2e-5)
            and _igual(lc_ox, 4e-6)):
        return MSH_BASE
    msh = FEM / f"malha_etapa_iv_{nome}.msh"
    if msh.exists() and msh.stat().st_mtime >= TPL.stat().st_mtime:
        return msh
    geo = FEM / f"etapa_iv_{nome}.geo"
    txt = TPL.read_text(encoding="utf-8")
    R = cfg["L"] * 1e-4
    tox = cfg["tox"] * 1e-7
    for tok, val in (("@R_TRI@", R), ("@T_OX@", tox),
                     ("@LC_FINE@", lc_fine), ("@LC_COARSE@", lc_coarse),
                     ("@LC_OX@", lc_ox)):
        txt = txt.replace(tok, f"{val:.6e}")
    sobra = re.search(r"@[A-Za-z_][A-Za-z0-9_]*@", txt)
    if sobra:
        raise RuntimeError(f"token {sobra.group()} nao substituido em {geo.name}")
    geo.write_text(txt, encoding="utf-8")
    r = subprocess.run(
        ["gmsh", "-2", str(geo), "-o", str(msh), "-format", "msh2",
         "-nopopup"],
        capture_output=True, text=True)
    if r.returncode != 0 or not msh.exists():
        raise RuntimeError(f"gmsh falhou para {nome}: {r.stderr[-500:]}")
    return msh


# --------------------------------------------------------------------------
# uma configuracao (filho)
# --------------------------------------------------------------------------
def metricas(m, linhas, gm):
    """Curvatura, dfrac (modulacao), isolamento, I_T de operacao."""
    def seg(vx, vy, chave):
        for l in linhas:
            if abs(l["vx"] - vx) < 1e-12 and abs(l["vy"] - vy) < 1e-12:
                return l[chave]
        raise KeyError((vx, vy))

    curv = {}
    for chave in ("I0_Acm", "I1_Acm", "I2_Acm"):
        c_vx = abs(seg(0.0, 0.0, chave) - 2 * seg(0.25, 0.0, chave)
                   + seg(0.5, 0.0, chave))
        c_vy = abs(seg(0.0, 0.0, chave) - 2 * seg(0.0, 0.25, chave)
                   + seg(0.0, 0.50, chave))
        escala = max(abs(seg(vx, vy, chave))
                     for vx in (0.0, 0.25, 0.50)
                     for vy in (0.0, 0.25, 0.50)) or 1.0
        curv[chave] = max(c_vx, c_vy) / escala

    dfrac = {}
    for k in range(3):
        fr = []
        for l in linhas:
            s = l["I0_Acm"] + l["I1_Acm"] + l["I2_Acm"]
            fr.append(l[f"I{k}_Acm"] / s)
        dfrac[k] = max(fr) - min(fr)

    iso = {}
    for k in range(3):
        a = abs(gm[f"I{k}_Acm"]["vx"])
        b = abs(gm[f"I{k}_Acm"]["vy"])
        iso[k] = min(a, b) / max(a, b) if max(a, b) > 0 else 1.0

    op = seg(0.25, 0.25, "I0_Acm") + seg(0.25, 0.25, "I1_Acm") \
        + seg(0.25, 0.25, "I2_Acm")
    return {
        "curv": max(curv.values()),
        "dfrac": max(dfrac.values()),
        "iso_I0": iso[0],
        "iso_max": max(iso.values()),
        "I_T_op": op,
    }


def rodar_single(nome, cfg):
    sys.path.insert(0, str(WS / "scripts_python"))
    import etapa_iiib_portas_isoladas as m

    msh = garantir_malha(nome, cfg)
    m.ND = cfg["nd"]
    m.T = cfg["T"]
    m.MSH = msh
    print(f"[{nome}] ND={cfg['nd']:.0e} tox={cfg['tox']:g}nm "
          f"L={cfg['L']:g}um T={cfg['T']:g}K malha={msh.name}", flush=True)

    m.construir()
    m.preparar()

    linhas = []
    for vx, vy in GRADE:
        p = m.ponto(vx, vy)
        linhas.append(p)
        print(f"  sweep ({vx:.2f},{vy:.2f}) I=({p['I0_Acm']:.3e},"
              f"{p['I1_Acm']:.3e},{p['I2_Acm']:.3e}) "
              f"cons={p['conservacao_rel']:.1e}", flush=True)

    gm = {c: {} for c in ("I0_Acm", "I1_Acm", "I2_Acm")}
    for eixo in ("vx", "vy"):
        vp = dict(vx=V_GM, vy=V_GM); vp[eixo] += DELTA_GM
        vm = dict(vx=V_GM, vy=V_GM); vm[eixo] -= DELTA_GM
        pp = m.ponto(vp["vx"], vp["vy"])
        pm = m.ponto(vm["vx"], vm["vy"])
        for chave in gm:
            gm[chave][eixo] = (pp[chave] - pm[chave]) / (2.0 * DELTA_GM)
    m.ponto(V_GM, V_GM)

    met = metricas(m, linhas, gm)
    cons = max(l["conservacao_rel"] for l in linhas)
    positivos = all(l[c] > 0.0 for l in linhas for c in
                    ("I0_Acm", "I1_Acm", "I2_Acm"))
    gm_max = max(abs(gm[k][e]) for k in gm for e in ("vx", "vy"))
    status = "OK" if (cons < 1e-9 and positivos) else "FAIL"
    adequado = (status == "OK" and gm_max > 0.0
                and met["dfrac"] >= DFA_MIN)

    row = {
        "nome": nome,
        "ND_cm3": f"{cfg['nd']:.0e}",
        "t_ox_nm": f"{cfg['tox']:g}",
        "L_um": f"{cfg['L']:g}",
        "T_K": f"{cfg['T']:g}",
        "malha": msh.name,
        "status": status,
        "cons_max": f"{cons:.3e}",
        "I_T_op_Acm": f"{met['I_T_op']:.6e}",
        "gm_max_Scm": f"{gm_max:.6e}",
        "curvatura_pct": f"{met['curv'] * 100:.3f}",
        "dfrac_max": f"{met['dfrac']:.4f}",
        "iso_I0": f"{met['iso_I0']:.4f}",
        "iso_max": f"{met['iso_max']:.4f}",
        "gm_I0_vx": f"{gm['I0_Acm']['vx']:.6e}",
        "gm_I0_vy": f"{gm['I0_Acm']['vy']:.6e}",
        "gm_I1_vx": f"{gm['I1_Acm']['vx']:.6e}",
        "gm_I1_vy": f"{gm['I1_Acm']['vy']:.6e}",
        "gm_I2_vx": f"{gm['I2_Acm']['vx']:.6e}",
        "gm_I2_vy": f"{gm['I2_Acm']['vy']:.6e}",
        "controle_adequado": str(adequado),
    }
    anexar(row)
    print(f"[{nome}] {status} I_T={met['I_T_op']:.3e} gm_max={gm_max:.3e} "
          f"dfrac={met['dfrac']:.3f} curv={met['curv']*100:.1f}% "
          f"adequado={adequado}", flush=True)


def falhar(nome, cfg, exc):
    row = {c: "" for c in CAMPOS}
    row.update({
        "nome": nome,
        "ND_cm3": f"{cfg['nd']:.0e}",
        "t_ox_nm": f"{cfg['tox']:g}",
        "L_um": f"{cfg['L']:g}",
        "T_K": f"{cfg['T']:g}",
        "status": "ERRO",
        "controle_adequado": "False",
    })
    anexar(row)
    print(f"[{nome}] ERRO: {exc}", flush=True)
    traceback.print_exc()


def anexar(row):
    novo = not VARREDURA.exists() or VARREDURA.stat().st_size == 0
    with open(VARREDURA, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        if novo:
            w.writeheader()
        w.writerow(row)


def ler_linhas():
    if not VARREDURA.exists():
        return []
    with open(VARREDURA, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# --------------------------------------------------------------------------
# resumo (pai)
# --------------------------------------------------------------------------
def _subset(rows, chave, fixo):
    sel = [r for r in rows if r["status"] == "OK"
           and all(r[k] == v for k, v in fixo.items())]
    sel.sort(key=lambda r: float(r[chave]))
    return sel


def resumir():
    normalizar()
    rows = ler_linhas()
    ok = [r for r in rows if r["status"] == "OK"]

    # --- sensibilidade: 1 varredura por parâmetro (demais na base) ---
    varreduras = [
        ("ND_cm3",  {"t_ox_nm": "50", "L_um": "2", "T_K": "300"}),
        ("t_ox_nm", {"ND_cm3": "1e+15", "L_um": "2", "T_K": "300"}),
        ("L_um",    {"ND_cm3": "1e+15", "t_ox_nm": "50", "T_K": "300"}),
        ("T_K",     {"ND_cm3": "1e+15", "t_ox_nm": "50", "L_um": "2"}),
    ]
    sens = []
    for param, fixo in varreduras:
        sel = _subset(rows, param, fixo)
        if len(sel) < 2:
            continue
        lo, hi = sel[0], sel[-1]
        g_lo, g_hi = float(lo["gm_max_Scm"]), float(hi["gm_max_Scm"])
        i_lo, i_hi = float(lo["I_T_op_Acm"]), float(hi["I_T_op_Acm"])
        d_lo, d_hi = float(lo["dfrac_max"]), float(hi["dfrac_max"])
        var_g = (g_hi - g_lo) / g_lo * 100.0 if g_lo else float("nan")
        var_i = (i_hi - i_lo) / i_lo * 100.0 if i_lo else float("nan")
        elast = ""
        if param in ("ND_cm3", "L_um") and g_lo > 0 and g_hi > 0:
            p_lo, p_hi = float(lo[param]), float(hi[param])
            if p_lo > 0 and p_hi > 0 and p_lo != p_hi:
                elast = f"{(math.log(g_hi) - math.log(g_lo)) / (math.log(p_hi) - math.log(p_lo)):.3f}"
        sens.append({
            "parametro": param,
            "n_configs": len(sel),
            "p_min": lo[param], "p_max": hi[param],
            "gm_max_pmin": lo["gm_max_Scm"], "gm_max_pmax": hi["gm_max_Scm"],
            "gm_var_pct": f"{var_g:.2f}",
            "I_T_var_pct": f"{var_i:.2f}",
            "dfrac_pmin": lo["dfrac_max"], "dfrac_pmax": hi["dfrac_max"],
            "elast_gm": elast,
            "efeito_maior_que_ruido_4pct": str(abs(var_g) > 4.0),
        })
    caminho = OUT / "sensibilidade.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sens[0]))
        w.writeheader()
        w.writerows(sens)
    print(f"gravado: {caminho}")

    # --- KPIs ---
    n_ok = len(ok)
    n_cfg = len(CONFIGS)
    adequadas = sum(r["controle_adequado"] == "True" for r in ok)
    cons_max = max((float(r["cons_max"]) for r in ok), default=float("nan"))
    positivos = all(r["status"] == "OK" for r in rows)

    def faixa(param, alvo_min, alvo_max):
        vals = [float(r[param]) for r in ok]
        if not vals:
            return "FAIL"
        return "PASS" if min(vals) <= alvo_min and max(vals) >= alvo_max else "FAIL"

    kpis = [
        {"kpi": "configs_executadas", "valor": f"{n_ok}/{n_cfg}",
         "criterio": f"={n_cfg}",
         "status": "PASS" if n_ok == n_cfg else "FAIL"},
        {"kpi": "configs_convergentes_sinal_ok",
         "valor": str(positivos), "criterio": "True",
         "status": "PASS" if positivos else "FAIL"},
        {"kpi": "conservacao_carga_max", "valor": f"{cons_max:.3e}",
         "criterio": "< 1e-9",
         "status": "PASS" if cons_max < 1e-9 else "FAIL"},
        {"kpi": "configs_controle_adequado", "valor": str(adequadas),
         "criterio": ">= 1 (criterio do plano)",
         "status": "PASS" if adequadas >= 1 else "FAIL"},
        {"kpi": "faixa_dopagem_cm3", "valor": "1e14..1e17",
         "criterio": "plano 1e14..1e17",
         "status": faixa("ND_cm3", 1e14, 1e17)},
        {"kpi": "faixa_oxido_nm", "valor": "5..50",
         "criterio": "plano 5..50 nm",
         "status": faixa("t_ox_nm", 5.0, 50.0)},
        {"kpi": "faixa_comprimento_um", "valor": "0.2..2",
         "criterio": "plano 0.2..2 um",
         "status": faixa("L_um", 0.2, 2.0)},
        {"kpi": "faixa_temperatura_K", "valor": "250..400",
         "criterio": "plano 250..400 K",
         "status": faixa("T_K", 250.0, 400.0)},
        {"kpi": "espessura_semicondutora_nm",
         "valor": "nao variavel (2D: I em A/cm)",
         "criterio": "plano 20..100 nm -> escala analitica",
         "status": "INFO"},
        {"kpi": "robustez_pct", "valor": f"{100.0 * n_ok / n_cfg:.0f}",
         "criterio": "= 100",
         "status": "PASS" if n_ok == n_cfg else "FAIL"},
    ]
    caminho = OUT / "kpis_etapa_iv.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio", "status"])
        w.writeheader()
        w.writerows(kpis)
    print(f"gravado: {caminho}")

    ok_geral = all(k["status"] in ("PASS", "INFO") for k in kpis)
    print("KPI Etapa IV:", "PASS" if ok_geral else "FAIL")
    return 0 if ok_geral else 1


# --------------------------------------------------------------------------
# orquestrador (pai)
# --------------------------------------------------------------------------
def normalizar():
    """Reescreve a varredura mantendo a ULTIMA linha por config (re-run limpo)."""
    if not VARREDURA.exists():
        return
    ultima = {}
    ordem = []
    for r in ler_linhas():
        if r["nome"] not in ultima:
            ordem.append(r["nome"])
        ultima[r["nome"]] = r
    with open(VARREDURA, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for nome in ordem:
            w.writerow(ultima[nome])


def orquestrar():
    OUT.mkdir(parents=True, exist_ok=True)
    normalizar()
    feitas = {r["nome"] for r in ler_linhas() if r["status"] == "OK"}
    log_path = OUT / "etapa_iv_run.log"
    with open(log_path, "a", encoding="utf-8") as log:
        for nome, ov in CONFIGS:
            if nome in feitas:
                print(f"[{nome}] ja executada, pulando")
                continue
            cfg = {**BASE, **ov}
            log.write(f"\n===== {nome} =====\n")
            log.flush()
            print(f"--- {nome} ({len(feitas) + 1}/{len(CONFIGS)}) ---")
            r = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()),
                 "--single", nome],
                stdout=log, stderr=subprocess.STDOUT, text=True)
            if r.returncode != 0:
                print(f"[{nome}] filho returncode={r.returncode}")
            feitas.add(nome)
    print(f"log: {log_path}")
    normalizar()
    return resumir()


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--single":
        nome = sys.argv[2]
        ov = dict(CONFIGS[[c[0] for c in CONFIGS].index(nome)][1])
        cfg = {**BASE, **ov}
        OUT.mkdir(parents=True, exist_ok=True)
        try:
            rodar_single(nome, cfg)
        except Exception as exc:          # noqa: BLE001
            falhar(nome, cfg, exc)
            return 1
        return 0
    return orquestrar()


if __name__ == "__main__":
    raise SystemExit(main())
