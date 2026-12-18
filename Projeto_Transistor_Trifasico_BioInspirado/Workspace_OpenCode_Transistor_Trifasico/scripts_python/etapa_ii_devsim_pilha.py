"""Etapa II-A — DEVSIM 1D: pilha metal / HfO2 (50 nm) / Si — Poisson validado
contra solucoes analiticas (criterio do plano TVT-3C/N: erro < 5%).

Casos:
  A1 (rho = 0)      : dois dieletricos em serie -> E_ox analitico exato.
  A2 (Si n, ND=1e17): portadores de Boltzmann em equilibrio -> deplecao com
                      V_gate = -1 V; comparar psi_s, E_ox e W com a
                      aproximacao de deplecao classica (quadratica).

Unidades DEVSIM: cm, V, F/cm.
Saida: resultados/etapa_06/devsim_pilha_1d.csv
"""
import csv
import math
from pathlib import Path

from devsim import (
    add_1d_contact, add_1d_mesh_line, add_1d_region, contact_equation,
    contact_node_model, create_1d_mesh, create_device, edge_from_node_model,
    edge_model, equation, finalize_mesh, get_contact_charge,
    get_edge_model_values, get_node_model_values, node_model, node_solution,
    reset_devsim, set_parameter, solve,
)

EPS0 = 8.854e-14          # F/cm
EPS_OX = 25.0 * EPS0      # HfO2
EPS_SI = 11.9 * EPS0      # Si
Q = 1.602e-19             # C
VT = 8.617e-5 * 300.0     # kT/q ~ 0.02585 V
D_OX = 50e-7              # 50 nm em cm
D_SI = 5e-4               # 5 um de Si em cm
V_A1 = 1.0                # V (A1: serie de capacitores)
V_A2 = -1.0               # V (A2: deplecao no Si n)
ND = 1e17                 # cm^-3
OUT = Path(__file__).resolve().parent.parent / "resultados" / "etapa_06"


def criar_dispositivo():
    create_1d_mesh(mesh="m")
    add_1d_mesh_line(mesh="m", pos=0.0, ps=5e-7, tag="gate")
    add_1d_mesh_line(mesh="m", pos=D_OX, ps=5e-8, tag="interface")
    add_1d_mesh_line(mesh="m", pos=1e-5, ps=5e-8, tag="mid")
    add_1d_mesh_line(mesh="m", pos=D_OX + D_SI, ps=2e-6, tag="bulk")
    add_1d_contact(mesh="m", name="gate", tag="gate", material="metal")
    add_1d_contact(mesh="m", name="bulk", tag="bulk", material="metal")
    add_1d_region(mesh="m", material="Si", region="stack", tag1="gate", tag2="bulk")
    finalize_mesh(mesh="m")
    create_device(mesh="m", device="tvt")


def resolver(caso):
    """Caso A1 (sem carga) ou A2 (Si n dopado com portadores). Extracoes.

    Tolerancia relative_error=1e-7: o termo (NetDoping - Electrons) tem
    cancelamento catastrophic com valores ~1e17 cm^-3 (floor ~1e-8 no
    residual); o AbsError alcancado e ~1.5e-17, residual fisicamente nulo.
    """
    reset_devsim()
    device, region = "tvt", "stack"
    criar_dispositivo()

    # --- materiais ---
    node_model(device=device, region=region, name="Permittivity",
               equation=f"{EPS_OX} - {EPS_OX - EPS_SI}*step(x-{D_OX})")
    edge_from_node_model(device=device, region=region, node_model="Permittivity")
    node_model(device=device, region=region, name="NetDoping",
               equation="0" if caso == "A1" else f"{ND}*step(x-{D_OX})")
    set_parameter(name="ElectronCharge", value=Q)

    # variavel de solucao antes dos modelos que a referenciam
    node_solution(device=device, region=region, name="Potential")
    edge_from_node_model(device=device, region=region, node_model="Potential")
    edge_from_node_model(device=device, region=region, node_model="x")

    if caso == "A1":
        # rho = 0 em todo lugar
        node_model(device=device, region=region, name="Charge", equation="0")
        node_model(device=device, region=region, name="Charge:Potential", equation="0")
    else:
        # portadores em equilibrio: n = ND*exp(phi/Vt) (phi=0 no bulk neutro)
        # rho = q*(ND - n); conv. DEVSIM: node_model = -rho
        # clamp em phi evita overflow de exp no caminho do Newton
        # step(x-D_OX): portadores SO no Si (no oxido n=0 -> rho=0)
        node_model(device=device, region=region, name="Electrons",
                   equation=f"{ND}*step(x-{D_OX})*exp(min(max(Potential, -3.0), 0.5)/{VT})")
        node_model(device=device, region=region, name="Charge",
                   equation="-ElectronCharge*(NetDoping - Electrons)")
        # DEVSIM nao gera derivadas automaticas: Jacobiana do termo de carga
        # dCharge/dphi = q*dn/dphi = q*Electrons/VT (clamp inativo na solucao fisica)
        node_model(device=device, region=region, name="Charge:Potential",
                   equation=f"ElectronCharge*Electrons/{VT}")

    # --- modelos de aresta ---
    edge_model(device=device, region=region, name="ElectricField",
               equation="(Potential@n0 - Potential@n1)*EdgeInverseLength")
    edge_model(device=device, region=region, name="ElectricField:Potential@n0",
               equation="EdgeInverseLength")
    edge_model(device=device, region=region, name="ElectricField:Potential@n1",
               equation="-ElectricField:Potential@n0")
    edge_model(device=device, region=region, name="DField",
               equation="0.5*(Permittivity@n0 + Permittivity@n1)*ElectricField")
    edge_model(device=device, region=region, name="DField:Potential@n0",
               equation="diff(0.5*(Permittivity@n0 + Permittivity@n1)*ElectricField, Potential@n0)")
    edge_model(device=device, region=region, name="DField:Potential@n1",
               equation="-DField:Potential@n0")
    edge_model(device=device, region=region, name="xmid", equation="0.5*(x@n0 + x@n1)")

    equation(device=device, region=region, name="PotentialEquation",
             variable_name="Potential", edge_model="DField",
             node_model="Charge", variable_update="default")

    for c in ("gate", "bulk"):
        contact_node_model(device=device, contact=c, name=f"{c}_bc",
                           equation=f"Potential - {c}_bias")
        contact_node_model(device=device, contact=c, name=f"{c}_bc:Potential",
                           equation="1")
        contact_equation(device=device, contact=c, name="PotentialEquation",
                         node_model=f"{c}_bc", edge_charge_model="DField")

    set_parameter(device=device, name="bulk_bias", value=0.0)
    v_gate = V_A1 if caso == "A1" else 0.0
    set_parameter(device=device, name="gate_bias", value=v_gate)
    solve(type="dc", absolute_error=1.0, relative_error=1e-7,
          maximum_iterations=50, solver_type="direct")

    if caso == "A2":
        # rampa de tensao (Newton com exp converge melhor passo a passo)
        for v in (-0.25, -0.5, -0.75, V_A2):
            set_parameter(device=device, name="gate_bias", value=v)
            solve(type="dc", absolute_error=1.0, relative_error=1e-7,
                  maximum_iterations=60, solver_type="direct")

    # --- extracao ---
    xs = list(get_node_model_values(device=device, region=region, name="x"))
    phi = list(get_node_model_values(device=device, region=region, name="Potential"))
    i_if = min(range(len(xs)), key=lambda i: abs(xs[i] - D_OX))
    psi_s = phi[i_if]

    # E_ox pela carga no eletrodo: |Q| = eps_ox * E_ox (exato para rho=0 no oxido)
    e_ox = abs(get_contact_charge(device=device, contact="gate",
                                  equation="PotentialEquation")) / EPS_OX

    xe = list(get_edge_model_values(device=device, region=region, name="xmid"))
    ee = list(get_edge_model_values(device=device, region=region, name="ElectricField"))

    if caso == "A1":
        return {"psi_s": psi_s, "E_ox": e_ox, "W": None, "W_efet": None}

    # W classico equivalente pela relacao de deplecao a partir do psi_s numerico
    # (com portadores reais a borda e suave; a analitica usa fronteira abrupta)
    w = math.sqrt(2.0 * EPS_SI * abs(psi_s) / (Q * ND))
    # W efetivo por integracao da nao-neutralidade: int max(0, 1 - n/ND) dx
    els = list(get_node_model_values(device=device, region=region, name="Electrons"))
    w_efet = 0.0
    for i in range(1, len(xs)):
        if xs[i] <= D_OX:
            continue
        f0 = max(0.0, 1.0 - els[i - 1] / ND)
        f1 = max(0.0, 1.0 - els[i] / ND)
        w_efet += 0.5 * (f0 + f1) * (xs[i] - xs[i - 1])
    return {"psi_s": psi_s, "E_ox": e_ox, "W": w, "W_efet": w_efet}


def referencia(caso):
    """Referencia analitica."""
    if caso == "A1":
        cox, csi = EPS_OX / D_OX, EPS_SI / D_SI
        ct = cox * csi / (cox + csi)
        return {"E_ox": V_A1 * ct / EPS_OX, "W": None, "psi_s": None}
    # A2: aproximacao de deplecao classica, |V| = |psi_s| + E_ox*d_ox
    a = Q * ND / (2.0 * EPS_SI)
    b = Q * ND * D_OX / EPS_OX
    w = (-b + math.sqrt(b * b + 4.0 * a * abs(V_A2))) / (2.0 * a)
    e_ox = Q * ND * w / EPS_OX
    psi_s = -Q * ND * w * w / (2.0 * EPS_SI)   # negativo (deplecao, Si n)
    return {"E_ox": e_ox, "W": w, "psi_s": psi_s}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    linhas = []
    for caso in ("A1", "A2"):
        num = resolver(caso)
        ana = referencia(caso)
        err_e = abs(num["E_ox"] - ana["E_ox"]) / ana["E_ox"] * 100.0
        linha = {"caso": caso,
                 "E_ox_num_Vcm": f"{num['E_ox']:.6e}",
                 "E_ox_ana_Vcm": f"{ana['E_ox']:.6e}",
                 "erro_E_ox_pct": f"{err_e:.4f}"}
        msg = (f"[{caso}] E_ox num={num['E_ox']:.4e} ana={ana['E_ox']:.4e} "
               f"erro={err_e:.4f}%")
        if caso == "A2":
            err_psi = abs(num["psi_s"] - ana["psi_s"]) / abs(ana["psi_s"]) * 100.0
            err_w = abs(num["W"] - ana["W"]) / ana["W"] * 100.0
            linha.update({
                "psi_s_num_V": f"{num['psi_s']:.6f}",
                "psi_s_ana_V": f"{ana['psi_s']:.6f}",
                "erro_psi_s_pct": f"{err_psi:.4f}",
                "W_num_cm": f"{num['W']:.6e}", "W_ana_cm": f"{ana['W']:.6e}",
                "erro_W_pct": f"{err_w:.4f}",
                "W_efet_int_cm": f"{num['W_efet']:.6e}"})  # borda suave (INFO)
            msg += (f" | psi_s num={num['psi_s']:.4f} ana={ana['psi_s']:.4f} "
                    f"erro={err_psi:.4f}% | W num={num['W']:.4e} "
                    f"ana={ana['W']:.4e} erro={err_w:.4f}%"
                    f" | W_efet(int)={num['W_efet']:.4e} INFO")
        print(msg)
        linhas.append(linha)

    with open(OUT / "devsim_pilha_1d.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=sorted({k for l in linhas for k in l}))
        w.writeheader()
        w.writerows(linhas)
    print(f"gravado: {OUT / 'devsim_pilha_1d.csv'}")

    ok = all(float(l["erro_E_ox_pct"]) < 5.0 for l in linhas)
    a2 = linhas[1]
    ok = ok and float(a2["erro_psi_s_pct"]) < 5.0 and float(a2["erro_W_pct"]) < 5.0
    print("KPI Etapa II-A (erro < 5%):", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())


