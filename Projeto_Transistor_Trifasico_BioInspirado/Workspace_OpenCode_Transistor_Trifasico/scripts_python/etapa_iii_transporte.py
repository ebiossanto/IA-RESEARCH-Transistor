"""Etapa III (plano TVT-3C/N) — Transporte de portadores no DEVSIM 2D.

Poisson + continuidade de eletrons e lacunas (deriva-difusao Scharfetter-Gummel
+ recombinação SRH) autoconsistentes no nucleo triangular de Reuleaux:
  - regiao semicondutora compartilhada (Si, ND=1e15 cm^-3, T=300 K);
  - 3 drenos independentes nos vertices (alpha_k = 0, 120, 240 graus);
  - 2 eletrodos de controle Vx (lado esquerdo) e Vy (lado inferior);
  - lado superior isolado (Neumann).

As correntes I_k(Vx,Vy) sao RESULTADO das equacoes de transporte (nao da
exponencial imposta). Entregaveis do plano:
  - curvas I_k(Vx,Vy) para k=0,1,2            -> curvas_ik.csv
  - matriz de transcondutancias G_m (3x2)      -> gm_matriz.csv
  - analise de isolamento (colunas de G_m)      -> kpis_etapa_iii.csv
  - conservacao de carga (soma dos contatos)   -> kpis_etapa_iii.csv
  - relatorio de convergencia                  -> curvas_ik.csv

Unidade de corrente: A/cm de espessura (DEVSIM 2D).
Saida: resultados/etapa_07/
"""
import csv
import math
from pathlib import Path

from devsim import (
    add_gmsh_contact, add_gmsh_region, contact_equation, create_device,
    create_gmsh_mesh, edge_from_node_model, equation, finalize_mesh,
    get_contact_current, get_contact_list, node_model, node_solution,
    reset_devsim, set_node_values, set_parameter, solve,
)
from devsim.python_packages.simple_physics import (
    CreateSiliconDriftDiffusion, CreateSiliconDriftDiffusionAtContact,
    CreateSiliconPotentialOnly, CreateSiliconPotentialOnlyContact,
    GetContactBiasName, SetSiliconParameters,
)

WS = Path(__file__).resolve().parent.parent
MSH = WS / "fem_gmsh_elmer" / "malha_etapa_iii.msh"
OUT = WS / "resultados" / "etapa_07"

DRENOS = ("d0", "d1", "d2")
CONTROLES = ("vx", "vy")
ALPHA = (0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0)  # angulos dos drenos
ND = 1e15          # cm^-3 (meio da faixa 1e14..1e17 do plano)
T = 300.0          # K
DELTA_GM = 0.05    # V (diferencas finitas do G_m)
V_GM = 0.25        # V (ponto de operacao do G_m)
RAIO_RAMP = 0.25   # V (passo maximo da rampa de continuacao)

_bias_atual = {"vx": 0.0, "vy": 0.0}


def construir():
    """Importa a malha gmsh e monta Poisson + ECE + HCE + SRH."""
    reset_devsim()
    create_gmsh_mesh(mesh="m", file=str(MSH))
    add_gmsh_region(gmsh_name="Si", mesh="m", region="si", material="Si")
    for c in DRENOS + CONTROLES:
        add_gmsh_contact(gmsh_name=c, material="metal", mesh="m",
                         name=c, region="si")
    finalize_mesh(mesh="m")
    create_device(mesh="m", device="tvt")

    dev, reg = "tvt", "si"
    node_model(device=dev, region=reg, name="NetDoping", equation=f"{ND}")
    SetSiliconParameters(device=dev, region=reg, T=T)
    node_solution(device=dev, region=reg, name="Potential")
    node_solution(device=dev, region=reg, name="Electrons")
    node_solution(device=dev, region=reg, name="Holes")
    # estado inicial neutro (evita exp(0) sobre n_i com log damp)
    node_model(device=dev, region=reg, name="n_init", equation=f"{ND}")
    node_model(device=dev, region=reg, name="p_init", equation=f"n_i^2/{ND}")
    set_node_values(device=dev, region=reg, name="Electrons", init_from="n_init")
    set_node_values(device=dev, region=reg, name="Holes", init_from="p_init")
    for nm in ("Potential", "Electrons", "Holes"):
        edge_from_node_model(device=dev, region=reg, node_model=nm)

    CreateSiliconPotentialOnly(dev, reg)
    for c in DRENOS + CONTROLES:
        CreateSiliconPotentialOnlyContact(dev, reg, c)
    CreateSiliconDriftDiffusion(dev, reg)
    for c in DRENOS + CONTROLES:
        CreateSiliconDriftDiffusionAtContact(dev, reg, c)

    for c in DRENOS + CONTROLES:
        set_parameter(device=dev, name=GetContactBiasName(c), value=0.0)
    _bias_atual.update({"vx": 0.0, "vy": 0.0})


def _resolver():
    # relative_error=1e-6: com 1e-8 o Newton alcanca o floor de cancelamento
    # do termo de carga (~1e-8) e o ponto de parada OSCILA entre execucoes
    # (variacao ~1-3% em I_k). 1e-6 e atingido em plena convergencia
    # quadratica, antes do floor -> resultado deterministico.
    return solve(type="dc", absolute_error=1.0, relative_error=1e-6,
                 maximum_iterations=100, solver_type="direct")


def aplicar(vx, vy):
    """Rampa de continuacao do bias atual ate (vx, vy), passo <= 0.25 V."""
    alvo = {"vx": vx, "vy": vy}
    while True:
        delta = {k: alvo[k] - _bias_atual[k] for k in CONTROLES}
        if max(abs(d) for d in delta.values()) <= 1e-12:
            return
        passo = {k: max(-RAIO_RAMP, min(RAIO_RAMP, delta[k]))
                 for k in CONTROLES}
        for k in CONTROLES:
            _bias_atual[k] += passo[k]
            set_parameter(device="tvt", name=GetContactBiasName(k),
                          value=_bias_atual[k])
        _resolver()


def correntes():
    """Correntes por contato (A/cm de espessura).

    Convencao DEVSIM: get_contact_current > 0 = corrente ENTRA no contato.
    I_k = -I(dreno k) = corrente SAINDO pelo dreno k.
    """
    out = {}
    for c in DRENOS + CONTROLES:
        i_n = get_contact_current(device="tvt", contact=c,
                                  equation="ElectronContinuityEquation")
        i_p = get_contact_current(device="tvt", contact=c,
                                  equation="HoleContinuityEquation")
        out[c] = i_n + i_p
    return out


def ponto(vx, vy):
    """Aplica bias e extrai I_0..I_2 + conservacao."""
    aplicar(vx, vy)
    cur = correntes()
    i_drenos = [-cur[c] for c in DRENOS]          # saindo pelos drenos
    i_soma = sum(cur.values())                    # deve ser ~0 (conservacao)
    i_norm = max(abs(v) for v in cur.values()) or 1.0
    return {
        "vx": vx, "vy": vy,
        "I0_Acm": i_drenos[0], "I1_Acm": i_drenos[1], "I2_Acm": i_drenos[2],
        "I_vx_Acm": cur["vx"], "I_vy_Acm": cur["vy"],
        "conservacao_rel": abs(i_soma) / i_norm,
    }


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    construir()

    # --- 1. grade de varredura (com continuacao) ---
    grade = [
        (0.00, 0.00), (0.25, 0.00), (0.50, 0.00),
        (0.50, 0.25), (0.50, 0.50),
        (0.25, 0.50), (0.25, 0.25),
        (0.00, 0.25), (0.00, 0.50),
    ]
    linhas = []
    for vx, vy in grade:
        p = ponto(vx, vy)
        linhas.append(p)
        print(f"[sweep] vx={p['vx']:.2f} vy={p['vy']:.2f} | "
              f"I0={p['I0_Acm']:.4e} I1={p['I1_Acm']:.4e} "
              f"I2={p['I2_Acm']:.4e} | conserv={p['conservacao_rel']:.2e}")

    # --- 2. matriz de transcondutancias G_m (diferencas centrais) ---
    # I_k saindo pelos drenos; derivadas em relacao a Vx e Vy
    base = ponto(V_GM, V_GM)
    gm = {k: {} for k in ("I0_Acm", "I1_Acm", "I2_Acm")}
    for eixo in CONTROLES:
        vp = dict(vx=V_GM, vy=V_GM); vp[eixo] += DELTA_GM
        vm = dict(vx=V_GM, vy=V_GM); vm[eixo] -= DELTA_GM
        pp = ponto(vp["vx"], vp["vy"])
        pm = ponto(vm["vx"], vm["vy"])
        for chave in gm:
            gm[chave][eixo] = (pp[chave] - pm[chave]) / (2.0 * DELTA_GM)
    # volta ao ponto de operacao para registro limpo
    ponto(V_GM, V_GM)

    # --- 3. gravar curvas_ik.csv ---
    caminho_curvas = OUT / "curvas_ik.csv"
    with open(caminho_curvas, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)
    print(f"gravado: {caminho_curvas}")

    # --- 4. gravar gm_matriz.csv ---
    caminho_gm = OUT / "gm_matriz.csv"
    with open(caminho_gm, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["grandeza", "dVx_Scm", "dVy_Scm"])
        for chave in ("I0_Acm", "I1_Acm", "I2_Acm"):
            w.writerow([chave, f"{gm[chave]['vx']:.6e}",
                        f"{gm[chave]['vy']:.6e}"])
    print(f"gravado: {caminho_gm}")

    # --- 5. KPIs ---
    cons_max = max(l["conservacao_rel"] for l in linhas)
    # sinal fisico: com V>0 nos controles, drenos coletam (I_k > 0 saindo)
    positivos = all(l[c] > 0.0 for l in linhas[1:] for c in
                    ("I0_Acm", "I1_Acm", "I2_Acm"))
    # G_m nao-nulo: algum controle afeta alguma corrente
    gm_max = max(abs(gm[k][e]) for k in gm for e in CONTROLES)
    # isolamento: razao entre as colunas (quanto Vy afeta vs Vx)
    gm_vx = [abs(gm[k]["vx"]) for k in gm]
    gm_vy = [abs(gm[k]["vy"]) for k in gm]

    kpis = [
        {"kpi": "conservacao_carga_max",
         "valor": f"{cons_max:.3e}", "criterio": "< 1e-9",
         "status": "PASS" if cons_max < 1e-9 else "FAIL"},
        {"kpi": "sinal_Ik_positivo_drenos",
         "valor": str(positivos), "criterio": "True",
         "status": "PASS" if positivos else "FAIL"},
        {"kpi": "Gm_max_Scm", "valor": f"{gm_max:.6e}",
         "criterio": "> 0 (controle ativo)",
         "status": "PASS" if gm_max > 0 else "FAIL"},
        {"kpi": "soma_abs_Gm_col_Vx", "valor": f"{sum(gm_vx):.6e}",
         "criterio": "INFO", "status": "INFO"},
        {"kpi": "soma_abs_Gm_col_Vy", "valor": f"{sum(gm_vy):.6e}",
         "criterio": "INFO", "status": "INFO"},
        {"kpi": "ponto_operacao_Gm", "valor": f"Vx={V_GM},Vy={V_GM}",
         "criterio": "INFO", "status": "INFO"},
    ]
    caminho_kpi = OUT / "kpis_etapa_iii.csv"
    with open(caminho_kpi, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio", "status"])
        w.writeheader()
        w.writerows(kpis)
    print(f"gravado: {caminho_kpi}")

    ok = all(k["status"] in ("PASS", "INFO") for k in kpis)
    print("KPI Etapa III (curvas fisicamente consistentes):",
          "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
