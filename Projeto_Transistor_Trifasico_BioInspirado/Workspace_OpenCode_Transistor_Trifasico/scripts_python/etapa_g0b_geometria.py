"""Pos-plano G0 Fase B — GEOMETRIA: fonte central simetrica + 3 portoes.

Hipotese (NEXT_STEPS 1m): o piso de ~31% do gate G0 e ESTRUTURAL — na
geometria III-b a fonte ocupa UM lado do triangulo e o dreno oposto (d2)
fica estrelado em (0,0), onde o ref softmax e (1/3,1/3,1/3) para qualquer
beta. Fase B redesenha o device:

  - fonte ohmica CENTRAL (disco r = 0,15*R_tri) -> simetria C3 exata;
  - 3 faixas de HfO2, UMA POR LADO, portoes g0, g1, g2;
  - fiação dos portoes g_j = -v_{j-1} com v_k = Vx*cos(alpha_k) +
    Vy*sin(alpha_k) (spec plano sec. 6; -v_{j-1} inverte o deslocamento
    de indice do flanqueamento dreno-k = portoes k-1,k, medido na Fase B);
  - drenos d0, d1, d2 inalterados (arcos dos vertices).

Em Vx=Vy=0 todos os portoes em 0 -> simetria C3 -> f = (1/3,1/3,1/3)
(piso estrutural eliminado POR CONSTRUCAO). A pergunta do gate G0: a
resposta I_k(Vx,Vy) segue o softmax (beta ajustado por minimos quadrados,
mesmo metodo da III-b) com erro < 5% em TODOS os 9 pontos da grade?

Malha: escala IDENTICA a III-b (lc_fine=4e-6, lc_coarse=2e-5,
lc_ox=lc_fine=4e-6; nd=1e15, tox=50 nm, L=2 um) -> qualquer diferenca de
erro vs III-b vem da GEOMETRIA, nao da malha. Regra G0 de lc_ox
(documentado na Fase A, etapa_g0_distribuicao.py).

Reusa do deck III-b (etapa_iiib_portas_isoladas): helpers de oxido/
interface/contato de portao, _resolver e ajustar_softmax (metodo identico).

Saida: resultados/etapa_18/{pontos_g0b.csv, kpis_g0b.csv, g0b_erro.png}
"""
import argparse
import csv
import math
import subprocess
import sys
import traceback
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                      # noqa: E402

from devsim import (                                 # noqa: E402
    add_gmsh_contact, add_gmsh_interface, add_gmsh_region, contact_equation,
    contact_node_model, create_device, create_gmsh_mesh, edge_from_node_model,
    edge_model, equation, finalize_mesh, get_contact_charge,
    get_contact_current, interface_equation, interface_model, node_model,
    node_solution, reset_devsim, set_node_values, set_parameter, solve,
)
from devsim.python_packages.simple_physics import (  # noqa: E402
    CreateSiliconDriftDiffusion, CreateSiliconDriftDiffusionAtContact,
    CreateSiliconPotentialOnly, CreateSiliconPotentialOnlyContact,
    GetContactBiasName, SetSiliconParameters,
)

# helpers reusados do deck III-b (sem efeito colateral na importacao)
from etapa_iiib_portas_isoladas import (             # noqa: E402
    _criar_oxido, _criar_interface, _criar_contato_oxido,
    ajustar_softmax,
)


def _resolver():
    """dc com piso absoluto folgado (local; NAO reutiliza o da III-b).

    Na Fase B os bias negativos dos portoes fazem o AbsError da ECE
    estacionar em ~1e5-1e6 com rel 1e-10; com absolute_error=1e3 (III-b)
    a solucao oscila ate estourar 200 iteracoes -> Convergence failure
    (medido em (0.5,0.25)). absolute_error=1e7 deixa o criterio
    RELATIVO (1e-6, mesmo padrao da III-b) governar a convergencia."""
    return solve(type="dc", absolute_error=1e7, relative_error=1e-6,
                 maximum_iterations=200, solver_type="direct")

WS = Path(__file__).resolve().parent.parent
FEM = WS / "fem_gmsh_elmer"
GEO_TPL = FEM / "etapa_g0b_geo.geo"
GEO = FEM / "g0b.geo"
MSH = FEM / "malha_g0b.msh"
OUT = WS / "resultados" / "etapa_18"
SUF = ""             # sufixo de variante ("" na base) — ver usar_variante()

DRENOS = ("d0", "d1", "d2")
SI_CONTACTS = ("d0", "d1", "d2", "src")
OX_CONTACTS = ("g0", "g1", "g2")
ALPHA = (0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0)

ND = 1e15            # cm^-3 (idem III-b)
T = 300.0            # K
EPS0 = 8.85e-14      # F/cm
EPS_OX = 25.0 * EPS0  # HfO2
V_S = 0.5            # V (fonte central) — sobrescrevido por variante
R_SRC_FRAC = 0.15    # r_src = 0,15 * R_tri — sobrescrito por variante
DELTA_CM = 0.0       # V (offset comum nos 3 portoes) — variante
W_A, W_B = 0.0, -1.0  # fiacao: g_j = W_A*v_j + W_B*v_{j-1} (base = (0,-1))
TOX = 5.0e-6         # cm (50 nm, HfO2) — sobrescrito por variante
RAIO_RAMP = 0.025    # V (passo da rampa em Vx/Vy; 0,05 convergiu mal em bias negativo)
V_GM = 0.25          # ponto de operacao do G_m
DELTA_GM = 0.05      # V (diferencas finitas)

# malha identica a III-b (parametros base identicos) — isolar a geometria
LC_FINE, LC_COARSE, LC_OX = 4e-6, 2e-5, 4e-6
G0_ALVO = 5.0        # % (gate G0 / sec. 9 do plano)
BASE_ERRO = 31.101   # % III-b (cross-check do metodo identico)

_bias = {"vx": 0.0, "vy": 0.0, "g0": 0.0, "g1": 0.0, "g2": 0.0}

# variantes exploratorias da Fase B (base = 15,726% > 5%):
#   python scripts_python/etapa_g0b_geometria.py --variante tox5
# Cada variante usa geo/msh/CSVs proprios (sufixo _<tag>) para nao
# sobrescrever a base.
VARIANTES = {
    "base":   {},                          # parametros da III-b (tox=50nm)
    "tox5":   {"tox": 5.0e-7},             # HfO2 5 nm -> acoplamento mais forte
    "rsrc10": {"r_src_frac": 0.10},        # fonte central menor
    "rsrc25": {"r_src_frac": 0.25},        # fonte central maior
    "cm01":   {"delta_cm": 0.10},          # offset comum nos 3 portoes
    "vs03":   {"v_s": 0.30},               # fonte central a 0,3 V
}


def usar_variante(tag):
    """Aplica a variante ANTES de garantir_malha()/construir()."""
    global TOX, GEO, MSH, SUF, R_SRC_FRAC, V_S, DELTA_CM
    if tag not in VARIANTES:
        raise SystemExit(f"variante desconhecida: {tag}; "
                         f"opcoes: {sorted(VARIANTES)}")
    cfg = VARIANTES[tag]
    TOX = cfg.get("tox", 5.0e-6)
    R_SRC_FRAC = cfg.get("r_src_frac", 0.15)
    V_S = cfg.get("v_s", 0.5)
    DELTA_CM = cfg.get("delta_cm", 0.0)
    SUF = "" if tag == "base" else f"_{tag}"
    GEO = FEM / f"g0b{SUF}.geo"
    MSH = FEM / f"malha_g0b{SUF}.msh"
    print(f"[g0b] variante={tag} tox={TOX:.1e}cm r_src={R_SRC_FRAC:g}*R "
          f"V_S={V_S:g}V dcm={DELTA_CM:g}V", flush=True)


def usar_fiacao(a, b):
    """g_j = a*v_j + b*v_{j-1}; sufixo proprio nos arquivos de saida."""
    global W_A, W_B, SUF
    W_A, W_B = a, b
    if (a, b) != (0.0, -1.0):
        def _s(x):
            return f"{x:g}".replace("-", "m").replace(".", "p")
        SUF += f"_w{_s(a)}_{_s(b)}"
    print(f"[g0b] fiacao: g_j = {W_A:g}*v_j + {W_B:g}*v_j-1", flush=True)


# --------------------------------------------------------------------------
# malha
# --------------------------------------------------------------------------
def garantir_malha():
    """Gera g0b.geo (tokens) + malha_g0b.msh se ausentes/desatualizados."""
    if (MSH.exists() and GEO_TPL.exists()
            and MSH.stat().st_mtime >= GEO_TPL.stat().st_mtime
            and GEO.exists() and GEO.stat().st_mtime >= GEO_TPL.stat().st_mtime):
        return
    R = 2.0e-4                       # L = 2 um (parametros base da III-b)
    lc_ox = LC_OX if TOX >= LC_OX else TOX / 2.0   # tox fino -> lc ox adaptado
    txt = GEO_TPL.read_text(encoding="utf-8")
    for tok, val in {
            "@R_TRI@": R, "@T_OX@": TOX, "@R_SRC@": R_SRC_FRAC * R,
            "@LC_FINE@": LC_FINE, "@LC_COARSE@": LC_COARSE,
            "@LC_OX@": lc_ox}.items():
        txt = txt.replace(tok, f"{val:.6e}")
    GEO.write_text(txt, encoding="utf-8")
    r = subprocess.run(["gmsh", "-2", str(GEO), "-o", str(MSH),
                        "-format", "msh2"],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if r.returncode != 0 or not MSH.exists():
        raise RuntimeError(f"gmsh falhou: {(r.stderr or r.stdout)[-600:]}")


# --------------------------------------------------------------------------
# deck DEVSIM (mesma construct da III-b, 3 portoes)
# --------------------------------------------------------------------------
def construir():
    reset_devsim()
    create_gmsh_mesh(mesh="m", file=str(MSH))
    add_gmsh_region(gmsh_name="Si", mesh="m", region="si", material="Si")
    add_gmsh_region(gmsh_name="Ox", mesh="m", region="ox", material="Ox")
    for c in SI_CONTACTS:
        add_gmsh_contact(gmsh_name=c, material="metal", mesh="m", name=c,
                         region="si")
    for c in OX_CONTACTS:
        add_gmsh_contact(gmsh_name=c, material="metal", mesh="m", name=c,
                         region="ox")
    add_gmsh_interface(gmsh_name="if_ox", mesh="m", name="si_ox",
                       region0="si", region1="ox")
    finalize_mesh(mesh="m")
    create_device(mesh="m", device="tvt")
    dev = "tvt"

    node_model(device=dev, region="si", name="NetDoping", equation="%s" % ND)
    SetSiliconParameters(device=dev, region="si", T=T)
    for nm in ("Potential", "Electrons", "Holes"):
        node_solution(device=dev, region="si", name=nm)
    node_model(device=dev, region="si", name="n_init", equation="%s" % ND)
    node_model(device=dev, region="si", name="p_init",
               equation="n_i^2/%s" % ND)
    set_node_values(device=dev, region="si", name="Electrons",
                    init_from="n_init")
    set_node_values(device=dev, region="si", name="Holes", init_from="p_init")
    for nm in ("Potential", "Electrons", "Holes"):
        edge_from_node_model(device=dev, region="si", node_model=nm)

    node_solution(device=dev, region="ox", name="Potential")
    edge_from_node_model(device=dev, region="ox", node_model="Potential")
    set_parameter(device=dev, region="ox", name="Permittivity", value=EPS_OX)

    _criar_oxido(dev, "ox")
    CreateSiliconPotentialOnly(dev, "si")
    _criar_interface(dev, "si_ox")
    for c in SI_CONTACTS:
        CreateSiliconPotentialOnlyContact(dev, "si", c)
    for c in OX_CONTACTS:
        _criar_contato_oxido(dev, "ox", c)
    CreateSiliconDriftDiffusion(dev, "si")
    for c in SI_CONTACTS:
        CreateSiliconDriftDiffusionAtContact(dev, "si", c)

    for c in SI_CONTACTS + OX_CONTACTS:
        set_parameter(device=dev, name=GetContactBiasName(c), value=0.0)
    _bias.update({"vx": 0.0, "vy": 0.0, "g0": 0.0, "g1": 0.0, "g2": 0.0})


def preparar():
    """Equilibrio + rampa da fonte central ate V_S."""
    _resolver()
    for v in (0.1, 0.2, 0.3, 0.4, V_S):
        set_parameter(device="tvt", name=GetContactBiasName("src"), value=v)
        _resolver()


def _set_portoes():
    """Fiação dos portoes: g_j = -v_{j-1} (mod 3), v_k = Vx*cos(a_k)+
    Vy*sin(a_k) (spec plano sec. 6).

    Motivo (medido na Fase B): o dreno k e flanqueado pelos portoes dos
    lados k-1 e k -> seu drive efetivo e s_k = g_{k-1} + g_k. Para que
    s_k = v_k (resposta na forma do softmax), o sistema
    {g2+g0=v0, g0+g1=v1, g1+g2=v2} com soma(g)=0 tem solucao unica
    g_j = -v_{j-1}. O sinal/indice e fixo pelo emparelhamento dos
    flanqueamentos; o escala c e absorvida por beta no ajuste (o fit em
    beta em [-20,20] e simetrico em sinal). DELTA_CM (variante) entra
    igual nos 3 portoes -> s_k vira 2*DELTA_CM + v_k (ponto de operacao
    comum deslocado, forma funcional intacta). W_A/W_B (busca de fiacao,
    etapa_g0c) generalizam: g_j = W_A*v_j + W_B*v_{j-1}."""
    for j, c in enumerate(OX_CONTACTS):
        jm = (j + 2) % 3                      # j-1 (mod 3)
        vj = (_bias["vx"] * math.cos(ALPHA[j])
              + _bias["vy"] * math.sin(ALPHA[j]))
        vjm = (_bias["vx"] * math.cos(ALPHA[jm])
               + _bias["vy"] * math.sin(ALPHA[jm]))
        gk = DELTA_CM + W_A * vj + W_B * vjm
        set_parameter(device="tvt", name=GetContactBiasName(c), value=gk)
        _bias[c] = gk


def aplicar(vx, vy):
    """Rampa de continuacao em (Vx, Vy) com os 3 portoes acoplados."""
    while True:
        dvx = vx - _bias["vx"]
        dvy = vy - _bias["vy"]
        if abs(dvx) <= 1e-12 and abs(dvy) <= 1e-12:
            return
        sx = max(-RAIO_RAMP, min(RAIO_RAMP, dvx))
        sy = max(-RAIO_RAMP, min(RAIO_RAMP, dvy))
        _bias["vx"] += sx
        _bias["vy"] += sy
        _set_portoes()
        _resolver()


def ponto(vx, vy):
    aplicar(vx, vy)
    cur = correntes()
    i_drenos = [-cur[c] for c in DRENOS]
    i_soma = sum(cur[c] for c in SI_CONTACTS)
    i_norm = max(abs(v) for v in cur.values()) or 1.0
    q = {c: get_contact_charge(device="tvt", contact=c,
                               equation="PotentialEquation")
         for c in OX_CONTACTS}
    return {
        "vx": vx, "vy": vy,
        "g0_V": _bias["g0"], "g1_V": _bias["g1"], "g2_V": _bias["g2"],
        "I0_Acm": i_drenos[0], "I1_Acm": i_drenos[1], "I2_Acm": i_drenos[2],
        "I_src_Acm": cur["src"],
        "Q_g0_Ccm": q["g0"], "Q_g1_Ccm": q["g1"], "Q_g2_Ccm": q["g2"],
        "conservacao_rel": abs(i_soma) / i_norm,
    }


def correntes():
    out = {}
    for c in SI_CONTACTS:
        i_n = get_contact_current(device="tvt", contact=c,
                                  equation="ElectronContinuityEquation")
        i_p = get_contact_current(device="tvt", contact=c,
                                  equation="HoleContinuityEquation")
        out[c] = i_n + i_p
    for c in OX_CONTACTS:
        out[c] = 0.0
    return out


# --------------------------------------------------------------------------
# analise
# --------------------------------------------------------------------------
def main(tag="base", a=0.0, b=-1.0):
    usar_variante(tag)
    usar_fiacao(a, b)
    OUT.mkdir(parents=True, exist_ok=True)
    garantir_malha()
    construir()
    preparar()

    # grade 3x3 (ordem cobra de continuacao, idem III-b)
    grade = [
        (0.00, 0.00), (0.25, 0.00), (0.50, 0.00),
        (0.50, 0.25), (0.50, 0.50), (0.25, 0.50),
        (0.00, 0.50), (0.00, 0.25), (0.25, 0.25),
    ]
    linhas = []
    for vx, vy in grade:
        p = ponto(vx, vy)
        linhas.append(p)
        print(f"[g0b] vx={p['vx']:.2f} vy={p['vy']:.2f} | "
              f"I0={p['I0_Acm']:.4e} I1={p['I1_Acm']:.4e} "
              f"I2={p['I2_Acm']:.4e} | g=({p['g0_V']:.3f},"
              f"{p['g1_V']:.3f},{p['g2_V']:.3f}) | "
              f"cons={p['conservacao_rel']:.2e}", flush=True)

    # matriz G_m (diferencas centrais em V_GM) — evidencia de gate ativo
    gm = {k: {} for k in ("I0_Acm", "I1_Acm", "I2_Acm")}
    for eixo in ("vx", "vy"):
        vp = dict(vx=V_GM, vy=V_GM); vp[eixo] += DELTA_GM
        vm = dict(vx=V_GM, vy=V_GM); vm[eixo] -= DELTA_GM
        pp = ponto(vp["vx"], vp["vy"])
        pm = ponto(vm["vx"], vm["vy"])
        for chave in gm:
            gm[chave][eixo] = (pp[chave] - pm[chave]) / (2.0 * DELTA_GM)
    ponto(V_GM, V_GM)

    # fracoes + softmax (metodo identico III-b)
    for l in linhas:
        s = l["I0_Acm"] + l["I1_Acm"] + l["I2_Acm"]
        l["frac0"] = l["I0_Acm"] / s
        l["frac1"] = l["I1_Acm"] / s
        l["frac2"] = l["I2_Acm"] / s
    beta_opt, erros_sm, dados_sm, softmax = ajustar_softmax(linhas)
    desvio_max = max(erros_sm)
    desvio_med = sum(erros_sm) / len(erros_sm)
    p00 = linhas[0]                       # grade[0] = (0,0)
    erro_00 = max(abs(p00[f"frac{k}"] - 1 / 3) for k in range(3)) * 100
    print(f"softmax: beta={beta_opt:.3f} 1/V, medio={desvio_med*100:.3f}%, "
          f"max={desvio_max*100:.3f}% | piso(0,0)={erro_00:.3f}%", flush=True)

    # pontos detalhados (fracoes + refs + erro por ponto)
    for l, (vx, vy, ik), e in zip(linhas, dados_sm, erros_sm):
        sm = softmax(beta_opt, vx, vy)
        for k in range(3):
            l[f"ref{k}"] = sm[k]
        l["erro_pct"] = e * 100.0
    caminho = OUT / f"pontos_g0b{SUF}.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    print(f"gravado: {caminho}")

    # figura: erro por ponto + simulado vs ref
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.0))
    ax = axes[0]
    rot = [f"({l['vx']:.2f},{l['vy']:.2f})" for l in linhas]
    errs = [l["erro_pct"] for l in linhas]
    cores = ["#2f855a" if e < G0_ALVO else "#c53030" for e in errs]
    ax.bar(rot, errs, color=cores)
    ax.axhline(G0_ALVO, color="k", ls="--", lw=1.4,
               label=f"gate G0: < {G0_ALVO:g}%")
    ax.set_ylabel("erro max de distribuicao (%)")
    ax.set_title("G0 Fase B — geometria fonte-central: erro por ponto\n"
                 f"max={desvio_max*100:.3f}% (base III-b = {BASE_ERRO}%)")
    ax.tick_params(axis="x", rotation=30, labelsize=8)
    ax.grid(alpha=0.3, axis="y")
    ax.legend(fontsize=9)

    ax = axes[1]
    sim, ref = [], []
    for l in linhas:
        for k in range(3):
            sim.append(l[f"frac{k}"])
            ref.append(l[f"ref{k}"])
    ax.scatter(ref, sim, c=["#2b6cb0" if abs(a - b) * 100 < G0_ALVO
                            else "#c53030" for a, b in zip(sim, ref)],
               s=42, zorder=3)
    lim = [min(sim + ref) - 0.03, max(sim + ref) + 0.03]
    ax.plot(lim, lim, "k--", lw=1.2, label="y = x")
    ax.fill_between(lim, [x - G0_ALVO / 100 for x in lim],
                    [x + G0_ALVO / 100 for x in lim],
                    color="#2f855a", alpha=0.12,
                    label=f"faixa +/- {G0_ALVO:g}%")
    ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("fracao de referencia")
    ax.set_ylabel("fracao simulada")
    ax.set_title("simulado vs softmax (27 pontos: 9 x 3 canais)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=9)

    fig.suptitle("Pos-plano G0 Fase B — fonte central simetrica + 3 portoes",
                 fontsize=12)
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(OUT / f"g0b_erro{SUF}.png", dpi=140)
    plt.close(fig)
    print(f"gravado: {OUT / f'g0b_erro{SUF}.png'}")

    # --- KPIs ---
    cons_max = max(l["conservacao_rel"] for l in linhas)
    positivos = all(l[c] > 0.0 for l in linhas
                    for c in ("I0_Acm", "I1_Acm", "I2_Acm"))
    frac_ok = all(abs(l["frac0"] + l["frac1"] + l["frac2"] - 1.0) < 1e-9
                  for l in linhas)
    gm_max = max(abs(gm[k][e]) for k in gm for e in ("vx", "vy"))
    gate_ok = desvio_max * 100 < G0_ALVO
    piso_ok = erro_00 < G0_ALVO

    def kpi(nome, valor, criterio, status):
        return {"kpi": nome, "valor": valor, "criterio": criterio,
                "status": status}

    kpis = [
        kpi("gate_g0_erro_distribuicao_lt_5pct",
            f"{desvio_max * 100:.3f}", "< 5 em TODOS os 9 pontos "
            "(gate G0 sec. 9, Fase B geometria)",
            "PASS" if gate_ok else "FAIL"),
        kpi("erro_distribuicao_piso_00_pct", f"{erro_00:.3f}",
            "< 5 (simetria C3 em (0,0): ref = 1/3)",
            "PASS" if piso_ok else "FAIL"),
        kpi("softmax_desvio_medio_pct", f"{desvio_med * 100:.3f}",
            "INFO (metodo identico III-b)", "INFO"),
        kpi("softmax_beta_1_V", f"{beta_opt:.3f}",
            "INFO (beta ajustado por LS, spec sec. 6)", "INFO"),
        kpi("erro_distribuicao_base_IIIb_pct", f"{BASE_ERRO}",
            "INFO (cross-check: mesmo metodo, geometria antiga)", "INFO"),
        kpi("conservacao_carga_max", f"{cons_max:.3e}", "< 1e-9",
            "PASS" if cons_max < 1e-9 else "FAIL"),
        kpi("sinal_Ik_positivo_drenos", str(positivos), "True",
            "PASS" if positivos else "FAIL"),
        kpi("fracoes_somam_1", str(frac_ok), "True",
            "PASS" if frac_ok else "FAIL"),
        kpi("Gm_max_Scm", f"{gm_max:.6e}", "> 0 (portao ativo)",
            "PASS" if gm_max > 0 else "FAIL"),
        kpi("geometria_fonte_central_C3", f"r_src={R_SRC_FRAC:g}*R_tri, "
            "3 faixas (uma por lado)", "True", "PASS"),
        kpi("fiacao_gj_linear", f"g_j = {W_A:g}*v_j + {W_B:g}*v_j-1",
            "INFO (ganho absorvido por beta; spec sec. 6)", "INFO"),
    ]
    caminho = OUT / f"kpis_g0b{SUF}.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio",
                                          "status"])
        w.writeheader()
        w.writerows(kpis)
    print(f"gravado: {caminho}")
    for r in kpis:
        print(f"  {r['kpi']:44s} [{r['status']:4s}] {r['valor']}")
    print(f"gate G0 (Fase B): {'FECHADO' if gate_ok else 'ABERTO'}")
    # exit 0 = execucao saudavel (9/9 pontos); estado do gate e KPI
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="G0 Fase B (fonte central)")
    ap.add_argument("--variante", default="base", choices=sorted(VARIANTES))
    ap.add_argument("--a", type=float, default=0.0,
                    help="fiacao: g_j = a*v_j + b*v_j-1")
    ap.add_argument("--b", type=float, default=-1.0,
                    help="fiacao: g_j = a*v_j + b*v_j-1 (base=-1)")
    _args = ap.parse_args()
    try:
        raise SystemExit(main(_args.variante, _args.a, _args.b))
    except SystemExit:
        raise
    except Exception:                                 # noqa: BLE001
        traceback.print_exc()
        raise SystemExit(1)
