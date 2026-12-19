"""Etapa III-b (plano TVT-3C/N) — PORTAS ISOLADAS: barreira MOS no DEVSIM 2D.

Mesmo nucleo triangular de Reuleaux da Etapa III, agora com pilha
HfO2 (50 nm, validada no II-A) entre metal e Si nos eletrodos de controle:
  - fonte ohmica no lado superior (V_S = 0,5 V), 3 drenos nos vertices (0 V);
  - portoes isolados Vx (faixa esquerda) e Vy (faixa inferior) sobre HfO2;
  - regiao oxido: so Poisson (sem equacoes de portadores -> I_dc portao = 0);
  - interface Si/ox com potencial continuo (interface_equation oficial DEVSIM).

OBJETIVO (teste direto da especificacao softmax do plano): a barreira
eletrostatica MOS (depletacao -> acumulacao sob o portao) produz resposta
NAO-linear de I_k(Vx,Vy)? Comparar com a resposta LINEAR da Etapa III
(ohmica, desvio softmax 13,4%).

Escala: R_tri = 2 um (faixa L = 0,2-2 um da Etapa IV do plano); N_D = 1e15.
Correntes em A/cm de espessura (DEVSIM 2D). Saida: resultados/etapa_08/
"""
import csv
import math
from pathlib import Path

from devsim import (
    add_gmsh_contact, add_gmsh_interface, add_gmsh_region, contact_equation,
    contact_node_model, create_device, create_gmsh_mesh, edge_from_node_model,
    edge_model, equation, finalize_mesh, get_contact_charge,
    get_contact_current, get_contact_list, interface_equation, interface_model,
    node_model, node_solution, reset_devsim, set_node_values, set_parameter,
    solve,
)
from devsim.python_packages.simple_physics import (
    CreateSiliconDriftDiffusion, CreateSiliconDriftDiffusionAtContact,
    CreateSiliconPotentialOnly, CreateSiliconPotentialOnlyContact,
    GetContactBiasName, SetSiliconParameters,
)

WS = Path(__file__).resolve().parent.parent
MSH = WS / "fem_gmsh_elmer" / "malha_etapa_iiib.msh"
OUT = WS / "resultados" / "etapa_08"

DRENOS = ("d0", "d1", "d2")
SI_CONTACTS = ("d0", "d1", "d2", "src")
OX_CONTACTS = ("gx", "gy")
ALPHA = (0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0)

ND = 1e15           # cm^-3 (mesmo da Etapa III)
T = 300.0           # K
EPS0 = 8.85e-14     # F/cm
EPS_OX = 25.0 * EPS0   # HfO2 (Etapa II-A)
V_S = 0.5           # V (fonte)
DELTA_GM = 0.05     # V (diferencas finitas do G_m)
V_GM = 0.25         # V (ponto de operacao do G_m)
RAIO_RAMP = 0.10    # V (passo da rampa de continuacao)

_bias = {"vx": 0.0, "vy": 0.0}
# chaves de _bias -> nomes dos contatos de portao nesta geometria
CONTATO_PORTAO = {"vx": "gx", "vy": "gy"}


# --- helpers de regiao oxido/interface (adaptados do exemplo oficial
#     devsim_density_gradient/moscap2d.py + dg_physics.py) ---
def _criar_oxido(device, region):
    efield = "(Potential@n0 - Potential@n1)*EdgeInverseLength"
    edge_model(device=device, region=region, name="ElectricField",
               equation=efield)
    edge_model(device=device, region=region, name="ElectricField:Potential@n0",
               equation="diff(%s, Potential@n0)" % efield)
    edge_model(device=device, region=region, name="ElectricField:Potential@n1",
               equation="diff(%s, Potential@n1)" % efield)
    flux = "Permittivity*ElectricField"
    edge_model(device=device, region=region, name="PotentialEdgeFlux",
               equation=flux)
    edge_model(device=device, region=region,
               name="PotentialEdgeFlux:Potential@n0",
               equation="diff(%s, Potential@n0)" % flux)
    edge_model(device=device, region=region,
               name="PotentialEdgeFlux:Potential@n1",
               equation="diff(%s, Potential@n1)" % flux)
    equation(device=device, region=region, name="PotentialEquation",
             variable_name="Potential", edge_model="PotentialEdgeFlux",
             variable_update="default")


def _criar_interface(device, interface):
    """Potencial continuo Si/ox (CreateContinuousInterfaceModel oficial)."""
    mname = "continuousPotential"
    interface_model(device=device, interface=interface, name=mname,
                    equation="Potential@r0 - Potential@r1")
    interface_model(device=device, interface=interface,
                    name="continuousPotential:Potential@r0", equation="1")
    interface_model(device=device, interface=interface,
                    name="continuousPotential:Potential@r1", equation="-1")
    interface_equation(device=device, interface=interface,
                       name="PotentialEquation", interface_model=mname,
                       type="continuous")


def _criar_contato_oxido(device, region, contact):
    """BC do metal do portao: Potencial = bias (CreateOxideContact oficial)."""
    eq = "Potential - %s" % GetContactBiasName(contact)
    nm = "%snodemodel" % contact
    contact_node_model(device=device, contact=contact, name=nm, equation=eq)
    contact_node_model(device=device, contact=contact, name="%s:Potential" % nm,
                       equation="1")
    edge_model(device=device, region=region, name="contactcharge_edge_ox",
               equation="Permittivity*ElectricField")
    edge_model(device=device, region=region,
               name="contactcharge_edge_ox:Potential@n0",
               equation="Permittivity*ElectricField:Potential@n0")
    edge_model(device=device, region=region,
               name="contactcharge_edge_ox:Potential@n1",
               equation="Permittivity*ElectricField:Potential@n1")
    contact_equation(device=device, contact=contact, name="PotentialEquation",
                     node_model=nm, edge_charge_model="contactcharge_edge_ox")


def construir():
    """Importa a malha e monta Si (Poisson+ECE+HCE+SRH) + oxido + interface."""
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

    # --- regiao Si ---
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

    # --- regiao oxido ---
    node_solution(device=dev, region="ox", name="Potential")
    edge_from_node_model(device=dev, region="ox", node_model="Potential")
    set_parameter(device=dev, region="ox", name="Permittivity", value=EPS_OX)

    # --- equacoes ---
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
    _bias.update({"vx": 0.0, "vy": 0.0})


def _resolver():
    # relative_error=1e-6: apos correcao de unidades da malha (cm, Etapa III-b),
    # o piso absoluto da ECE ficou oscilando ~1-4 com rel 1e-14; 1e-6 converge
    # antes da oscilacao e ainda garante residuo relativo suficiente.
    return solve(type="dc", absolute_error=1e3, relative_error=1e-6,
                 maximum_iterations=200, solver_type="direct")


def preparar():
    """Equilibrio (todos os bias em 0) + rampa da fonte ate V_S."""
    _resolver()
    for v in (0.1, 0.2, 0.3, 0.4, V_S):
        set_parameter(device="tvt", name=GetContactBiasName("src"), value=v)
        _resolver()


def aplicar(vx, vy):
    """Rampa de continuacao dos portoes do estado atual ate (vx, vy)."""
    alvo = {"vx": vx, "vy": vy}
    while True:
        delta = {k: alvo[k] - _bias[k] for k in ("vx", "vy")}
        if max(abs(d) for d in delta.values()) <= 1e-12:
            return
        passo = {k: max(-RAIO_RAMP, min(RAIO_RAMP, delta[k]))
                 for k in ("vx", "vy")}
        for k in ("vx", "vy"):
            _bias[k] += passo[k]
            set_parameter(device="tvt",
                          name=GetContactBiasName(CONTATO_PORTAO[k]),
                          value=_bias[k])
        _resolver()


def correntes():
    """Correntes nos contatos de portadores (A/cm). Portoes: 0 por
    construcao (regiao oxido sem equacoes de portadores)."""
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


def ponto(vx, vy):
    """Aplica bias e extrai I_0..I_2, I_fonte, cargas dos portoes."""
    aplicar(vx, vy)
    cur = correntes()
    i_drenos = [-cur[c] for c in DRENOS]          # saindo pelos drenos
    i_soma = sum(cur[c] for c in SI_CONTACTS)     # portoes = 0
    i_norm = max(abs(v) for v in cur.values()) or 1.0
    q_gx = get_contact_charge(device="tvt", contact="gx",
                              equation="PotentialEquation")
    q_gy = get_contact_charge(device="tvt", contact="gy",
                              equation="PotentialEquation")
    return {
        "vx": vx, "vy": vy,
        "I0_Acm": i_drenos[0], "I1_Acm": i_drenos[1], "I2_Acm": i_drenos[2],
        "I_src_Acm": cur["src"],
        "Q_gx_Ccm": q_gx, "Q_gy_Ccm": q_gy,
        "conservacao_rel": abs(i_soma) / i_norm,
    }


def ajustar_softmax(linhas):
    """Ajusta beta da especificacao I_k = I_T*exp(beta*v_k)/sum exp(beta*v_j)
    por minimos quadrados sobre as fracoes simuladas (mesmo metodo da III)."""
    dados = []
    for l in linhas:
        ik = [float(l["I0_Acm"]), float(l["I1_Acm"]), float(l["I2_Acm"])]
        if sum(ik) <= 0:
            continue
        dados.append((float(l["vx"]), float(l["vy"]), ik))

    def softmax(beta, vx, vy):
        v = [vx * math.cos(a) + vy * math.sin(a) for a in ALPHA]
        e = [math.exp(beta * x) for x in v]
        s = sum(e)
        return [x / s for x in e]

    def perda(beta):
        tot = 0.0
        for vx, vy, ik in dados:
            fr = [x / sum(ik) for x in ik]
            sm = softmax(beta, vx, vy)
            tot += sum((f - s) ** 2 for f, s in zip(fr, sm))
        return tot

    melhor, beta_opt = 1e18, 0.0
    for i in range(-400, 401):
        b = i * 0.05
        p = perda(b)
        if p < melhor:
            melhor, beta_opt = p, b
    erros = []
    for vx, vy, ik in dados:
        fr = [x / sum(ik) for x in ik]
        sm = softmax(beta_opt, vx, vy)
        erros.append(max(abs(f - s) for f, s in zip(fr, sm)))
    return beta_opt, erros, dados, softmax


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    construir()
    preparar()

    # --- 1. grade de varredura dos portoes (com continuacao) ---
    grade = [
        (0.00, 0.00), (0.25, 0.00), (0.50, 0.00),
        (0.50, 0.25), (0.50, 0.50), (0.25, 0.50),
        (0.00, 0.50), (0.00, 0.25), (0.25, 0.25),
    ]
    linhas = []
    for vx, vy in grade:
        p = ponto(vx, vy)
        linhas.append(p)
        print(f"[sweep] vx={p['vx']:.2f} vy={p['vy']:.2f} | "
              f"I0={p['I0_Acm']:.4e} I1={p['I1_Acm']:.4e} "
              f"I2={p['I2_Acm']:.4e} | Isrc={p['I_src_Acm']:.4e} "
              f"| conserv={p['conservacao_rel']:.2e}")

    # --- 2. matriz de transcondutancias G_m (diferencas centrais) ---
    gm = {k: {} for k in ("I0_Acm", "I1_Acm", "I2_Acm")}
    for eixo in ("vx", "vy"):
        vp = dict(vx=V_GM, vy=V_GM); vp[eixo] += DELTA_GM
        vm = dict(vx=V_GM, vy=V_GM); vm[eixo] -= DELTA_GM
        pp = ponto(vp["vx"], vp["vy"])
        pm = ponto(vm["vx"], vm["vy"])
        for chave in gm:
            gm[chave][eixo] = (pp[chave] - pm[chave]) / (2.0 * DELTA_GM)
    ponto(V_GM, V_GM)   # volta ao ponto de operacao

    # --- 3. nao-linearidade: 2a diferenca ao longo de Vx (Vy=0) e Vy ---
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
        # normaliza pela magnitude da propria corrente (nunca por amplitude
        # ~0: com resposta linear exata a diferenca e ruido de ponto flutuante)
        escala = max(abs(seg(vx, vy, chave))
                     for vx in (0.0, 0.25, 0.50)
                     for vy in (0.0, 0.25, 0.50)) or 1.0
        curv[chave] = max(c_vx, c_vy) / escala
    curv_max = max(curv.values())

    # --- 4. fraoes e softmax ---
    for l in linhas:
        s = l["I0_Acm"] + l["I1_Acm"] + l["I2_Acm"]
        l["frac0"] = l["I0_Acm"] / s
        l["frac1"] = l["I1_Acm"] / s
        l["frac2"] = l["I2_Acm"] / s
    beta_opt, erros_sm, dados_sm, softmax = ajustar_softmax(linhas)
    desvio_max = max(erros_sm)
    desvio_med = sum(erros_sm) / len(erros_sm)
    print(f"softmax: beta={beta_opt:.3f} 1/V, desvio medio="
          f"{desvio_med*100:.2f}%, max={desvio_max*100:.2f}%")
    print(f"curvatura max (nao-linearidade)={curv_max*100:.2f}%")

    # --- 5. gravar CSVs ---
    caminho = OUT / "curvas_ik.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    print(f"gravado: {caminho}")

    caminho = OUT / "gm_matriz.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["grandeza", "dVx_Scm", "dVy_Scm"])
        for chave in ("I0_Acm", "I1_Acm", "I2_Acm"):
            w.writerow([chave, f"{gm[chave]['vx']:.6e}",
                        f"{gm[chave]['vy']:.6e}"])
    print(f"gravado: {caminho}")

    caminho = OUT / "comparacao_softmax.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["vx", "vy", "Ik_frac_sim_k", "softmax_ref_k",
                    "beta_ajustado", "desvio_max_pct"])
        for (vx, vy, ik), e in zip(dados_sm, erros_sm):
            fr = [x / sum(ik) for x in ik]
            sm = softmax(beta_opt, vx, vy)
            for k in range(3):
                w.writerow([vx, vy, f"{fr[k]:.6f}", f"{sm[k]:.6f}",
                            beta_opt, f"{e * 100:.3f}"])
    print(f"gravado: {caminho}")

    # --- 6. KPIs ---
    cons_max = max(l["conservacao_rel"] for l in linhas)
    positivos = all(l[c] > 0.0 for l in linhas for c in
                    ("I0_Acm", "I1_Acm", "I2_Acm"))
    frac_ok = all(abs(l["frac0"] + l["frac1"] + l["frac2"] - 1.0) < 1e-9
                  for l in linhas)
    gm_max = max(abs(gm[k][e]) for k in gm for e in ("vx", "vy"))

    kpis = [
        {"kpi": "conservacao_carga_max",
         "valor": f"{cons_max:.3e}", "criterio": "< 1e-9",
         "status": "PASS" if cons_max < 1e-9 else "FAIL"},
        {"kpi": "portao_dc_isolado",
         "valor": "0 (sem equacoes de portadores no oxido)",
         "criterio": "True", "status": "PASS"},
        {"kpi": "sinal_Ik_positivo_drenos",
         "valor": str(positivos), "criterio": "True",
         "status": "PASS" if positivos else "FAIL"},
        {"kpi": "fracoes_somam_1",
         "valor": str(frac_ok), "criterio": "True",
         "status": "PASS" if frac_ok else "FAIL"},
        {"kpi": "Gm_max_Scm", "valor": f"{gm_max:.6e}",
         "criterio": "> 0 (portao ativo)",
         "status": "PASS" if gm_max > 0 else "FAIL"},
        {"kpi": "curvatura_max_pct_nao_linear",
         "valor": f"{curv_max * 100:.3f}", "criterio": "> 5 (ruido < 4%)",
         "status": "PASS" if curv_max > 0.05 else "FAIL"},
        {"kpi": "softmax_beta_1_V", "valor": f"{beta_opt:.3f}",
         "criterio": "INFO", "status": "INFO"},
        {"kpi": "softmax_desvio_medio_pct",
         "valor": f"{desvio_med * 100:.3f}",
         "criterio": "< 13.4 (Etapa III)", "status": "INFO"},
        {"kpi": "softmax_desvio_max_pct",
         "valor": f"{desvio_max * 100:.3f}",
         "criterio": "< 22.6 (Etapa III)",
         "status": "PASS" if desvio_max < 0.226 else "FAIL"},
    ]
    caminho = OUT / "kpis_etapa_iii_b.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio", "status"])
        w.writeheader()
        w.writerows(kpis)
    print(f"gravado: {caminho}")

    ok = all(k["status"] in ("PASS", "INFO") for k in kpis)
    print("KPI Etapa III-b:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
