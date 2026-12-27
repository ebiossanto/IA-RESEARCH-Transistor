"""Pos-plano G0 Fase B (continuacao) — BUSCA OFFLINE de fiacao.

Motivo: os dados da Fase B (resultados/etapa_18/pontos_g0b.csv, fiacao
g_k = -v_{k-1}) sao bem descritos pelo modelo ADITIVO por canal:

    I_k = a0 * ( exp(c*g_{k-1}) + exp(c*g_k) )

cada canal (sob a faixa de oxido do lado j) alimenta OS DOIS drenos
vizinhos (k = j-1, k = j). A mistura linear DEPOIS da exponenciação
(I = B·e^{c g}) impede a forma softmax pura (I ∝ e^{beta v_k}) para
qualquer fiação linear — e e isso que produz o desvio de ~15%.

Este script:
  1. ajusta (a0, c) do modelo aditivo aos 9 pontos da base (log-LS);
  2. valida o modelo (fracas previstas vs simuladas);
  3. varre a familia equivariante C3 g_k = a*v_k + b*v_{k-1}
     (matrizes que comutam com a rotacao de 120 graus) com c FIXO
     (propriedade do device, nao da fiação), refaz o ajuste de beta
     (metodo identico III-b) e guarda erro max/medio por (a,b);
  4. imprime o melhor candidato — se < 5%, vira hipotese de experimento
     DEVSIM (mesma geometria, so muda o bias dos portoes: ~90 s).

Saida: resultados/etapa_18/busca_wiring_g0b.csv (INFO, nao e kpis*).
"""
import csv
import math
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "resultados" / "etapa_18"
PONTOS = OUT / "pontos_g0b.csv"
GRADE = OUT / "busca_wiring_g0b.csv"

ALPHA = (0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0)
G0_ALVO = 5.0
GRADE_OFF = [(-1.5 + 0.05 * i) for i in range(61)]   # a, b em [-1.5, 1.5]


def v_de(vx, vy):
    return [vx * math.cos(a) + vy * math.sin(a) for a in ALPHA]


def fiacao(a, b, vx, vy):
    """g_k = a*v_k + b*v_{k-1} (equivariante C3; base = (0, -1))."""
    v = v_de(vx, vy)
    return [a * v[k] + b * v[(k + 2) % 3] for k in range(3)]


def modelo_add(g, a0, c):
    """I_k = a0*(e^{c g_{k-1}} + e^{c g_k}) — dreno k flanqueado por k-1,k."""
    e = [math.exp(c * x) for x in g]
    return [a0 * (e[(k + 2) % 3] + e[k]) for k in range(3)]


def ajustar_beta(fracs, vx_list, vy_list):
    """Metodo identico III-b: LS sobre as fracoes, beta em [-20,20]/0.05."""
    def softmax(beta, vx, vy):
        v = v_de(vx, vy)
        e = [math.exp(beta * x) for x in v]
        s = sum(e)
        return [x / s for x in e]

    def perda(beta):
        tot = 0.0
        for fr, vx, vy in zip(fracs, vx_list, vy_list):
            sm = softmax(beta, vx, vy)
            tot += sum((f - s) ** 2 for f, s in zip(fr, sm))
        return tot

    melhor, beta_opt = 1e18, 0.0
    for i in range(-400, 401):
        b = i * 0.05
        p = perda(b)
        if p < melhor:
            melhor, beta_opt = p, b
    erros = [max(abs(f - s) for f, s in
                 zip(fr, softmax(beta_opt, vx, vy)))
             for fr, vx, vy in zip(fracs, vx_list, vy_list)]
    return beta_opt, erros


def main():
    if not PONTOS.exists():
        print(f"ausente: {PONTOS} — rode etapa_g0b_geometria.py")
        return 1
    with open(PONTOS, newline="", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))

    # --- 1. fit (a0, c) na fiacao base (a=0, b=-1) ---
    ys, pred_args = [], []
    for l in linhas:
        g = [float(l[f"g{j}_V"]) for j in range(3)]
        ik = [float(l[f"I{k}_Acm"]) for k in range(3)]
        ys.append(ik)
        pred_args.append(g)
    yv = np.array(ys)

    def res(theta):
        a0, c = math.exp(theta[0]), theta[1]
        mod = np.array([modelo_add(g, a0, c) for g in pred_args])
        return (np.log(mod) - np.log(yv)).ravel()

    fit = least_squares(res, x0=[math.log(1e-3), 4.75])
    a0, c = math.exp(fit.x[0]), fit.x[1]
    print(f"fit aditivo: a0={a0:.4e} A/cm, c={c:.4f} 1/V "
          f"(residuo log rms={np.sqrt(np.mean(fit.fun**2)):.4f})")

    # --- 2. validacao do modelo na fiação base ---
    worst = 0.0
    for l, g in zip(linhas, pred_args):
        ik = modelo_add(g, a0, c)
        fr = [x / sum(ik) for x in ik]
        obs = [float(l[f"frac{k}"]) for k in range(3)]
        worst = max(worst, max(abs(x - y) for x, y in zip(fr, obs)) * 100)
    print(f"modelo vs simulado (base): max |df| = {worst:.3f} pp")
    todos_obs = [float(l[f"frac{k}"]) for l in linhas for k in range(3)]
    print(f"modulacao observada (base, DEVSIM): "
          f"{max(todos_obs) - min(todos_obs):.3f}")

    # --- 3. varredura (a, b) com c FIXO ---
    vx_l = [float(l["vx"]) for l in linhas]
    vy_l = [float(l["vy"]) for l in linhas]
    res_linhas = []
    for a in GRADE_OFF:
        for b in GRADE_OFF:
            fracs = []
            for vx, vy in zip(vx_l, vy_l):
                g = fiacao(a, b, vx, vy)
                ik = modelo_add(g, a0, c)
                fracs.append([x / sum(ik) for x in ik])
            beta, erros = ajustar_beta(fracs, vx_l, vy_l)
            todos = [f for fr in fracs for f in fr]
            res_linhas.append({
                "a": f"{a:.2f}", "b": f"{b:.2f}",
                "beta_1_V": f"{beta:.2f}",
                "erro_max_pct": f"{max(erros) * 100:.3f}",
                "erro_med_pct": f"{sum(erros) / len(erros) * 100:.3f}",
                "modulacao": f"{max(todos) - min(todos):.3f}",
                "fiação": ("atual (0,-1)" if abs(a) < 1e-9 and abs(b + 1) < 1e-9
                           else ""),
            })
    res_linhas.sort(key=lambda r: float(r["erro_max_pct"]))
    with open(GRADE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(res_linhas[0]))
        w.writeheader()
        w.writerows(res_linhas)
    print(f"gravado: {GRADE} ({len(res_linhas)} candidatos)")

    # --- 4. ranking ---
    # "controlavel" (sec. 9, sucesso fisico): profundidade de modulacao
    # max(frac)-min(frac) na grade. Device morto = 0; base ~0.62.
    MOD_MIN = 0.30
    for r in res_linhas[:10]:
        marca = f"  <- {r['fiação']}" if r["fiação"] else ""
        print(f"  a={r['a']:>5} b={r['b']:>5} | beta={r['beta_1_V']:>6} | "
              f"max={r['erro_max_pct']:>7}% med={r['erro_med_pct']:>6}% | "
              f"mod={r['modulacao']:>5}{marca}")
    bons = [r for r in res_linhas if float(r["modulacao"]) >= MOD_MIN]
    bons.sort(key=lambda r: float(r["erro_max_pct"]))
    print(f"candidatos com modulacao >= {MOD_MIN}: {len(bons)}/{len(res_linhas)}")
    for r in bons[:10]:
        marca = f"  <- {r['fiação']}" if r["fiação"] else ""
        print(f"  a={r['a']:>5} b={r['b']:>5} | beta={r['beta_1_V']:>6} | "
              f"max={r['erro_max_pct']:>7}% med={r['erro_med_pct']:>6}% | "
              f"mod={r['modulacao']:>5}{marca}")
    melhor = bons[0] if bons else res_linhas[0]
    if float(melhor["erro_max_pct"]) < G0_ALVO:
        print(f"AVISO: candidato (a,b)=({melhor['a']},{melhor['b']}) < "
              f"{G0_ALVO:g}% -> hipotese para experimento DEVSIM")
    else:
        print(f"melhor offline {melhor['erro_max_pct']}% >= {G0_ALVO:g}% "
              f"— limite estrutural do modelo aditivo nesta familia")
    return 0


if __name__ == "__main__":
    sys.exit(main())
