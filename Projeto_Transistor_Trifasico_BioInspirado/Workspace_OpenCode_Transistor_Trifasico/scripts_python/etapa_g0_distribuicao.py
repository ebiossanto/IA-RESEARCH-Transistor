#!/usr/bin/env python3
"""Pos-plano G0 — fechar o gate G0: erro de distribuicao < 5% (plano sec. 9).

Gate G0 (docs/plano_fabricacao.md): "erro max < 5% em TODOS os pontos da
grade" — requisito funcional da sec. 9 do plano, registrado como FAIL na
Etapa III-b (31.101%). Este script ataca o G0 em duas fases:

  Fase A (ESTE SCRIPT): varredura parametrica DEVSIM dentro das faixas do
    plano (p. 9: ND 1e14..1e17, t_ox 5..50 nm, L 0,2..2 um) em COMBINACOES
    das direcoes de maxima sensibilidade da Etapa IV (nd, tox, L). Cada
    config = grade 3x3 + ajuste de beta + erro de distribuicao (mesmo
    metodo da III-b, metrica identica).
  Fase B (PENDENTE): redesenho geometrico (fonte central simetrica) — so
    se a Fase A nao alcancar < 5%.

Hipoise a testar: o piso do erro vem do split estrutural em (0,0) — a
fonte ocupa UM lado do triangulo, d2 (vertice oposto) fica estrelado
(2,2% da corrente) e o ref em (0,0) e sempre (1/3,1/3,1/3) para qualquer
beta. Parametros (ND, t_ox, L) mudam a forca do controle de porta, nao a
simetria de alimentacao -> dificilmente corrigem o piso.

Reuso: deck DEVSIM da Etapa III-b (etapa_iiib_portas_isoladas) e template
de malha da Etapa IV (etapa_iv_nucleo.geo, tokens @...@). Malha propria
(prefixo g0), reusa malha_etapa_iiib.msh quando lc identico.

REGRA DE MALHA G0 (desvio documentado da Etapa IV): lc_ox = lc_fine em
vez de min(lc_fine, t_ox). A regra da IV com t_ox=5 nm gerou 206.923
equacoes (vs 11.339 da base) e ~3 min/ponto, para um oxido que nao tem
equacoes de portadores (so Poisson — campo linear entre elementos). A
base da III-b ja usou lc_ox = lc_fine = 40 nm para t_ox = 50 nm. Para
t_ox >= 40 nm as regras coincidem; a base continua identica. Cross-check
de sanidade: dfrac de a_tox5 vs Etapa IV tox5 (0.1213) em kpis_g0.csv.

Saida: resultados/etapa_17/{varredura_g0.csv, pontos_g0.csv,
       kpis_g0.csv, erro_g0.png, etapa_g0_run.log}

Modo de uso:
    python scripts_python/etapa_g0_distribuicao.py               # orquestra
    python scripts_python/etapa_g0_distribuicao.py --single a_tox5
"""
import csv
import math
import re
import subprocess
import sys
import traceback
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt          # noqa: E402

WS = Path(__file__).resolve().parent.parent
FEM = WS / "fem_gmsh_elmer"
OUT = WS / "resultados" / "etapa_17"
TPL = FEM / "etapa_iv_nucleo.geo"
MSH_BASE = FEM / "malha_etapa_iiib.msh"
VARREDURA = OUT / "varredura_g0.csv"
PONTOS = OUT / "pontos_g0.csv"

BASE = {"nd": 1e15, "tox": 50.0, "L": 2.0, "T": 300.0}

# combinacoes das direcoes de maior sensibilidade (Etapa IV: nd, tox, L)
CONFIGS = [
    ("a_nd1e14",          {"nd": 1e14}),
    ("a_tox5",            {"tox": 5.0}),
    ("a_L05",             {"L": 0.5}),
    ("a_nd1e14_tox5",     {"nd": 1e14, "tox": 5.0}),
    ("a_tox5_L05",        {"tox": 5.0, "L": 0.5}),
    ("a_nd1e14_tox5_L05", {"nd": 1e14, "tox": 5.0, "L": 0.5}),
]

GRADE = [
    (0.00, 0.00), (0.25, 0.00), (0.50, 0.00),
    (0.50, 0.25), (0.50, 0.50), (0.25, 0.50),
    (0.00, 0.50), (0.00, 0.25), (0.25, 0.25),
]
V_GM, DELTA_GM = 0.25, 0.05
G0_ALVO = 5.0          # % (gate G0 / meta funcional da sec. 9)

CAMPOS = [
    "nome", "ND_cm3", "t_ox_nm", "L_um", "malha", "status",
    "cons_max", "beta_aj", "erro_max_pct", "erro_medio_pct",
    "erro_00_pct", "f0_00", "f1_00", "f2_00",
    "I_T_op_Acm", "gm_max_Scm", "dfrac_max",
]
CAMPOS_PONTOS = [
    "config", "vx", "vy", "I0_Acm", "I1_Acm", "I2_Acm",
    "frac0", "frac1", "frac2", "ref0", "ref1", "ref2", "erro_pct",
]


# --------------------------------------------------------------------------
# malha (mesma regra da Etapa IV, prefixo g0)
# --------------------------------------------------------------------------
def lc_da_config(cfg):
    R = cfg["L"] * 1e-4            # um -> cm
    tox = cfg["tox"] * 1e-7        # nm -> cm (ver docstring: regra G0)
    lam = math.sqrt(11.9 * 8.85e-14 * 0.0259 / (1.6e-19 * cfg["nd"]))
    lc_fine = min(R / 50.0, max(lam / 3.0, 1e-6))
    lc_coarse = min(R / 10.0, max(2.0 * lam, 4e-6))
    lc_ox = lc_fine                # G0: oxido so-Poisson, sem refinar alem
    return lc_fine, lc_coarse, lc_ox


def _igual(a, b):
    return abs(a - b) <= 1e-9 * max(abs(a), abs(b))


def garantir_malha(nome, cfg):
    """Caminho .msh; reusa a malha da III-b quando lc identico (comparavel)."""
    lc_fine, lc_coarse, lc_ox = lc_da_config(cfg)
    if (cfg["tox"] == BASE["tox"] and cfg["L"] == BASE["L"]
            and _igual(lc_fine, 4e-6) and _igual(lc_coarse, 2e-5)
            and _igual(lc_ox, 4e-6)):
        return MSH_BASE
    msh = FEM / f"malha_g0_{nome}.msh"
    if msh.exists() and msh.stat().st_mtime >= TPL.stat().st_mtime:
        return msh
    geo = FEM / f"g0_{nome}.geo"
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
def rodar_single(nome, cfg):
    sys.path.insert(0, str(WS / "scripts_python"))
    import etapa_iiib_portas_isoladas as m

    msh = garantir_malha(nome, cfg)
    m.ND = cfg["nd"]
    m.T = cfg["T"]
    m.MSH = msh
    print(f"[{nome}] ND={cfg['nd']:.0e} tox={cfg['tox']:g}nm "
          f"L={cfg['L']:g}um malha={msh.name}", flush=True)

    m.construir()
    m.preparar()

    linhas = []
    for vx, vy in GRADE:
        p = m.ponto(vx, vy)
        linhas.append(p)
        print(f"  sweep ({vx:.2f},{vy:.2f}) I=({p['I0_Acm']:.3e},"
              f"{p['I1_Acm']:.3e},{p['I2_Acm']:.3e}) "
              f"cons={p['conservacao_rel']:.1e}", flush=True)

    # transcondutancia (sanidade: dispositivo segue ativo)
    gm = {c: {} for c in ("I0_Acm", "I1_Acm", "I2_Acm")}
    for eixo in ("vx", "vy"):
        vp = dict(vx=V_GM, vy=V_GM); vp[eixo] += DELTA_GM
        vm = dict(vx=V_GM, vy=V_GM); vm[eixo] -= DELTA_GM
        pp = m.ponto(vp["vx"], vp["vy"])
        pm = m.ponto(vm["vx"], vm["vy"])
        for chave in gm:
            gm[chave][eixo] = (pp[chave] - pm[chave]) / (2.0 * DELTA_GM)
    m.ponto(V_GM, V_GM)

    # erro de distribuicao: MESMO metodo da Etapa III-b (beta por LS)
    beta, erros, dados, softmax = m.ajustar_softmax(linhas)
    erro_max = max(erros) * 100.0
    erro_med = sum(erros) / len(erros) * 100.0
    p00 = next(l for l in linhas if l["vx"] == 0.0 and l["vy"] == 0.0)
    f00 = [p00[f"I{k}_Acm"] / (p00["I0_Acm"] + p00["I1_Acm"]
                               + p00["I2_Acm"]) for k in range(3)]
    erro_00 = max(abs(f - 1.0 / 3.0) for f in f00) * 100.0

    fracs = {k: [] for k in range(3)}
    for l in linhas:
        s = l["I0_Acm"] + l["I1_Acm"] + l["I2_Acm"]
        for k in range(3):
            fracs[k].append(l[f"I{k}_Acm"] / s)
    dfrac = max(max(fr) - min(fr) for fr in fracs.values())

    cons = max(l["conservacao_rel"] for l in linhas)
    positivos = all(l[c] > 0.0 for l in linhas for c in
                    ("I0_Acm", "I1_Acm", "I2_Acm"))
    gm_max = max(abs(gm[k][e]) for k in gm for e in ("vx", "vy"))
    op = next(l for l in linhas
              if abs(l["vx"] - 0.25) < 1e-12 and abs(l["vy"] - 0.25) < 1e-12)
    i_op = op["I0_Acm"] + op["I1_Acm"] + op["I2_Acm"]
    status = "OK" if (cons < 1e-9 and positivos and gm_max > 0) else "FAIL"

    row = {
        "nome": nome,
        "ND_cm3": f"{cfg['nd']:.0e}",
        "t_ox_nm": f"{cfg['tox']:g}",
        "L_um": f"{cfg['L']:g}",
        "malha": msh.name,
        "status": status,
        "cons_max": f"{cons:.3e}",
        "beta_aj": f"{beta:.3f}",
        "erro_max_pct": f"{erro_max:.3f}",
        "erro_medio_pct": f"{erro_med:.3f}",
        "erro_00_pct": f"{erro_00:.3f}",
        "f0_00": f"{f00[0]:.6f}",
        "f1_00": f"{f00[1]:.6f}",
        "f2_00": f"{f00[2]:.6f}",
        "I_T_op_Acm": f"{i_op:.6e}",
        "gm_max_Scm": f"{gm_max:.6e}",
        "dfrac_max": f"{dfrac:.4f}",
    }
    anexar(row)

    # pontos detalhados (figura + testes)
    with open(PONTOS, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_PONTOS)
        if f.tell() == 0:
            w.writeheader()
        for (vx, vy, ik), e in zip(dados, erros):
            fr = [x / sum(ik) for x in ik]
            sm = softmax(beta, vx, vy)
            w.writerow({
                "config": nome, "vx": vx, "vy": vy,
                "I0_Acm": f"{ik[0]:.6e}", "I1_Acm": f"{ik[1]:.6e}",
                "I2_Acm": f"{ik[2]:.6e}",
                "frac0": f"{fr[0]:.6f}", "frac1": f"{fr[1]:.6f}",
                "frac2": f"{fr[2]:.6f}",
                "ref0": f"{sm[0]:.6f}", "ref1": f"{sm[1]:.6f}",
                "ref2": f"{sm[2]:.6f}",
                "erro_pct": f"{e * 100:.3f}",
            })

    print(f"[{nome}] {status} beta={beta:.3f} erro_max={erro_max:.3f}% "
          f"erro_00={erro_00:.3f}% (G0 alvo < {G0_ALVO:g}%) "
          f"f00=({f00[0]:.3f},{f00[1]:.3f},{f00[2]:.3f})", flush=True)


def falhar(nome, cfg, exc):
    row = {c: "" for c in CAMPOS}
    row.update({
        "nome": nome,
        "ND_cm3": f"{cfg['nd']:.0e}",
        "t_ox_nm": f"{cfg['tox']:g}",
        "L_um": f"{cfg['L']:g}",
        "status": "ERRO",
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


def normalizar():
    """Reescreve a varredura mantendo a ULTIMA linha por config."""
    if not VARREDURA.exists():
        return
    ultima, ordem = {}, []
    for r in ler_linhas():
        if r["nome"] not in ultima:
            ordem.append(r["nome"])
        ultima[r["nome"]] = r
    with open(VARREDURA, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for nome in ordem:
            w.writerow(ultima[nome])


# --------------------------------------------------------------------------
# linha de base: Etapa III-b (mesmo metodo, mesmo device) — sem re-run
# --------------------------------------------------------------------------
def baseline_iiib():
    res = WS / "resultados" / "etapa_08"
    with open(res / "kpis_etapa_iii_b.csv", newline="", encoding="utf-8") as f:
        kp = {r["kpi"]: r for r in csv.DictReader(f)}
    with open(res / "curvas_ik.csv", newline="", encoding="utf-8") as f:
        cv = list(csv.DictReader(f))
    with open(res / "gm_matriz.csv", newline="", encoding="utf-8") as f:
        gmm = list(csv.DictReader(f))
    p00 = next(r for r in cv if float(r["vx"]) == 0.0
               and float(r["vy"]) == 0.0)
    f00 = [float(p00[f"frac{k}"]) for k in range(3)]
    op = next(r for r in cv if abs(float(r["vx"]) - 0.25) < 1e-12
              and abs(float(r["vy"]) - 0.25) < 1e-12)
    i_op = sum(float(op[f"I{k}_Acm"]) for k in range(3))
    gmax = max(abs(float(r[c])) for r in gmm for c in ("dVx_Scm", "dVy_Scm"))
    fracs = {k: [] for k in range(3)}
    for r in cv:
        for k in range(3):
            fracs[k].append(float(r[f"frac{k}"]))
    dfrac = max(max(v) - min(v) for v in fracs.values())
    return {
        "nome": "base_IIIb", "ND_cm3": "1e+15", "t_ox_nm": "50",
        "L_um": "2", "malha": "malha_etapa_iiib.msh", "status": "OK",
        "cons_max": kp["conservacao_carga_max"]["valor"],
        "beta_aj": kp["softmax_beta_1_V"]["valor"],
        "erro_max_pct": kp["softmax_desvio_max_pct"]["valor"],
        "erro_medio_pct": kp["softmax_desvio_medio_pct"]["valor"],
        "erro_00_pct": f"{max(abs(x - 1 / 3) for x in f00) * 100:.3f}",
        "f0_00": f"{f00[0]:.6f}", "f1_00": f"{f00[1]:.6f}",
        "f2_00": f"{f00[2]:.6f}",
        "I_T_op_Acm": f"{i_op:.6e}", "gm_max_Scm": f"{gmax:.6e}",
        "dfrac_max": f"{dfrac:.4f}",
    }


# --------------------------------------------------------------------------
# resumo (pai)
# --------------------------------------------------------------------------
def resumir():
    normalizar()
    rows = ler_linhas()
    base = baseline_iiib()
    todos = [base] + [r for r in rows if r["nome"] != "base_IIIb"]
    # persiste a linha de base na varredura (mesma tabela da figura/KPIs)
    with open(VARREDURA, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for r in todos:
            w.writerow(r)
    ok = [r for r in todos if r["status"] == "OK"]
    a_ok = [r for r in ok if r["nome"].startswith("a_")]

    # --- figura: erro por config + split em (0,0) ---
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.0))
    nomes = [r["nome"] for r in todos]
    erros = [float(r["erro_max_pct"]) for r in todos]
    cores = ["#c53030" if e >= G0_ALVO else "#2f855a" for e in erros]
    cores[0] = "#718096"                       # baseline = cinza
    ax = axes[0]
    ax.bar(nomes, erros, color=cores)
    ax.axhline(G0_ALVO, color="k", ls="--", lw=1.4,
               label=f"gate G0: < {G0_ALVO:g}%")
    ax.set_ylabel("erro máximo de distribuição (%)")
    ax.set_title("G0 — Fase A: varredura paramétrica (ND, t_ox, L)\n"
                 f"melhor = {min(erros[1:]) if len(erros) > 1 else float('nan'):.3f}% "
                 f"(base III-b = {erros[0]:.3f}%)")
    ax.tick_params(axis="x", rotation=30, labelsize=8)
    ax.grid(alpha=0.3, axis="y")
    ax.legend(fontsize=9)

    ax = axes[1]
    larg = 0.25
    xpos = range(len(todos))
    for k, (cor, lab) in enumerate(zip(("#2b6cb0", "#c53030", "#2f855a"),
                                       ("f0 em (0,0)", "f1 em (0,0)",
                                        "f2 em (0,0)"))):
        vals = [float(r[f"f{k}_00"]) for r in todos]
        ax.bar([x + (k - 1) * larg for x in xpos], vals, larg,
               color=cor, label=lab)
    ax.axhline(1 / 3, color="k", ls="--", lw=1.4, label="ref (1/3)")
    ax.set_xticks(list(xpos))
    ax.set_xticklabels(nomes, rotation=30, fontsize=8)
    ax.set_ylabel("fração da corrente")
    ax.set_title("Piso estrutural em (0,0): split da fonte\n"
                 "(ref sempre 1/3 para qualquer beta)")
    ax.grid(alpha=0.3, axis="y")
    ax.legend(fontsize=8)

    fig.suptitle("Pos-plano G0 — fechamento do gate de erro de distribuição",
                 fontsize=12)
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(OUT / "erro_g0.png", dpi=140)
    plt.close(fig)

    # --- KPIs ---
    def kpi(nome, valor, criterio, status):
        return {"kpi": nome, "valor": valor, "criterio": criterio,
                "status": status}

    n_cfg = len(CONFIGS)
    n_ok = len(a_ok)
    if a_ok:
        melhor = min(a_ok, key=lambda r: float(r["erro_max_pct"]))
        melhor_err = float(melhor["erro_max_pct"])
        melhor_nome = melhor["nome"]
        piso_min = min(float(r["erro_00_pct"]) for r in a_ok)
    else:
        melhor_err, melhor_nome, piso_min = float("nan"), "-", float("nan")
    cons_max = max((float(r["cons_max"]) for r in ok), default=float("nan"))
    positivos = all(r["status"] == "OK" for r in rows)
    gm_pos = all(float(r["gm_max_Scm"]) > 0 for r in ok)
    g0_fechado = a_ok and melhor_err < G0_ALVO
    fase_b = "NAO" if g0_fechado else "SIM"

    faixas_ok = all(
        1e14 <= float(r["ND_cm3"]) <= 1e17
        and 5.0 <= float(r["t_ox_nm"]) <= 50.0
        and 0.2 <= float(r["L_um"]) <= 2.0 for r in a_ok)

    kpis = [
        kpi("configs_executadas", f"{n_ok}/{n_cfg}", f"={n_cfg}",
            "PASS" if n_ok == n_cfg else "FAIL"),
        kpi("gate_g0_erro_distribuicao_lt_5pct",
            f"{melhor_err:.3f} ({melhor_nome})",
            "< 5 em alguma config (gate G0, sec. 9)",
            "PASS" if g0_fechado else "FAIL"),
        kpi("erro_distribuicao_piso_00_min_pct", f"{piso_min:.3f}",
            "< 5 (split estrutural em (0,0): fonte em 1 lado)",
            "PASS" if a_ok and piso_min < G0_ALVO else "FAIL"),
        kpi("melhor_config_vs_base_IIIb",
            f"{melhor_err:.3f} vs {float(base['erro_max_pct']):.3f}",
            "< base (reducao do erro)", "INFO"),
        kpi("fase_B_geometria_necessaria", fase_b,
            "SIM se gate G0 continuar ABERTO (fonte central simetrica)",
            "INFO"),
        kpi("conservacao_carga_max", f"{cons_max:.3e}", "< 1e-9",
            "PASS" if cons_max < 1e-9 else "FAIL"),
        kpi("sinal_Ik_positivo_e_gm_ativo",
            str(positivos and gm_pos), "True",
            "PASS" if positivos and gm_pos else "FAIL"),
        kpi("faixas_plano_respeitadas", str(faixas_ok),
            "ND 1e14..1e17, t_ox 5..50 nm, L 0,2..2 um (p. 9)",
            "PASS" if faixas_ok else "FAIL"),
    ]
    with open(OUT / "kpis_g0.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio",
                                          "status"])
        w.writeheader()
        w.writerows(kpis)

    print("KPIs G0 (resultados/etapa_17/kpis_g0.csv):")
    for r in kpis:
        print(f"  {r['kpi']:42s} [{r['status']:4s}] {r['valor']}")
    print(f"figura: {OUT / 'erro_g0.png'}")
    print(f"gate G0: {'FECHADO' if g0_fechado else 'ABERTO'}"
          + ("" if g0_fechado else " | Fase B (geometria) necessaria"))
    # exit 0 = execucao saudavel; o estado do gate e registro, nao crash
    return 0 if n_ok == n_cfg else 1


# --------------------------------------------------------------------------
# orquestrador (pai)
# --------------------------------------------------------------------------
def orquestrar():
    OUT.mkdir(parents=True, exist_ok=True)
    normalizar()
    feitas = {r["nome"] for r in ler_linhas() if r["status"] == "OK"}
    log_path = OUT / "etapa_g0_run.log"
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
