#!/usr/bin/env python3
"""Probe G1 (exploratorio, nao e entregavel): DC sweep do bias do dreno d1.

Objetivo: achar o equilibrio do NO DE SAIDA com carga (I_d1 = 0) em cada
estado de porta, para dimensionar C_load e o plateau do transient do G1.

Circuito alvo do G1: dreno d1 = no flutuante com C_load (FO1 = 10 fF do
bench CMOS, C1 out1 0 10f), sem pull externo: o proprio dispositivo define
o equilibrio (I_d1 = 0). Fonte real = src a V_S = 0,5 V atraves do canal.
Profundidade D = 1 um (suposicao vigente, plano G2) -> C_2D = 10 fF / 1e-4 cm.
"""
import sys
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WS / "scripts_python"))

from devsim import set_parameter, solve          # noqa: E402
from devsim.python_packages.simple_physics import GetContactBiasName  # noqa: E402
import etapa_iiib_portas_isoladas as m           # noqa: E402

SOLVE = dict(absolute_error=1e3, relative_error=1e-6,
             maximum_iterations=200, maximum_divergence=50, solver_type="direct")
D_UM = 1.0e-4            # profundidade (cm) — suposicao D = 1 um
C_F1_F = 10e-15          # carga FO1 do bench CMOS
C_2D = C_F1_F / D_UM     # F/cm


def i_out(contacto):
    """Corrente SAINDO do device pelo contato (convencao do CSV etapa_14)."""
    from devsim import get_contact_current
    i_n = get_contact_current(device="tvt", contact=contacto,
                              equation="ElectronContinuityEquation")
    i_p = get_contact_current(device="tvt", contact=contacto,
                              equation="HoleContinuityEquation")
    return -(i_n + i_p)


def main():
    m.construir()
    m.preparar()

    print(f"[probe] C_2D = {C_2D:.3e} F/cm (C FO1 = 10 fF, D = 1 um)")
    alvo = sys.argv[1] if len(sys.argv) > 1 else "d2"
    for vx in (0.0, 0.5):
        m.aplicar(vx, 0.25)
        # varre o bias do dreno alvo de 0 ate 0,5 V (demais drenos em 0)
        v_eq = None
        prev_v, prev_i = 0.0, None
        print(f"[probe] --- {alvo}: vx = {vx} V (vy = 0,25) ---")
        for k in range(11):
            v = 0.05 * k
            set_parameter(device="tvt", name=GetContactBiasName(alvo), value=v)
            solve(type="dc", **SOLVE)
            i = i_out(alvo)
            dv_ps = i / C_2D * 1e-12      # dV/dt em V/ps nesse ponto
            print(f"[probe]   V_{alvo}={v:.3f} V  I_out={i:+.4e} A/cm  "
                  f"dV/dt={dv_ps:+.4e} V/ps")
            if prev_i is not None and prev_i * i <= 0.0 and i != prev_i:
                f = prev_i / (prev_i - i)
                v_eq = prev_v + f * (v - prev_v)
            prev_v, prev_i = v, i
        print(f"[probe] vx={vx}: V_eq (I_{alvo}=0) ~ {v_eq}")
        # restaura o dreno em 0 V para o proximo estado
        set_parameter(device="tvt", name=GetContactBiasName(alvo), value=0.0)
        solve(type="dc", **SOLVE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
