"""Análise comparativa: I_k simulada vs especificação funcional (softmax).

Plano TVT-3C/N, seção 6: I_k = I_T*exp(beta*v_k)/sum_j exp(beta*v_j) com
v_k = Vx*cos(alpha_k) + Vy*sin(alpha_k) é ESPECIFICAÇÃO FUNCIONAL (não
resultado presumido). Este script ajusta beta por mínimos quadrados sobre
as curvas reais da Etapa III e mede o desvio.

Resultado (18/12/2026): beta = -0.9 1/V, desvio médio 13.4%, máximo 22.6%
-> a resposta com eletrodos ôhmicos é LINEAR (rede resistiva), não
exponencial; a especificação softmax não a descreve.

Saida: resultados/etapa_07/comparacao_softmax.csv
"""
import csv
import math
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "resultados" / "etapa_07"
ALPHA = [0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0]


def main():
    linhas = list(csv.DictReader(
        open(BASE / "curvas_ik.csv", newline="", encoding="utf-8")))
    dados = []
    for l in linhas:
        vx, vy = float(l["vx"]), float(l["vy"])
        if vx == 0.0 and vy == 0.0:
            continue
        ik = [float(l["I0_Acm"]), float(l["I1_Acm"]), float(l["I2_Acm"])]
        dados.append((vx, vy, ik))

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

    # busca 1D de beta
    melhor, beta_opt = 1e18, 0.0
    for i in range(-400, 401):
        b = i * 0.05
        p = perda(b)
        if p < melhor:
            melhor, beta_opt = p, b
    print(f"melhor beta = {beta_opt:.3f} (1/V), "
          f"erro quadrado total = {melhor:.6f}")

    erros = []
    for vx, vy, ik in dados:
        fr = [x / sum(ik) for x in ik]
        sm = softmax(beta_opt, vx, vy)
        erros.append(max(abs(f - s) for f, s in zip(fr, sm)))
    print(f"desvio max entre fracao simulada e softmax: "
          f"{max(erros) * 100:.2f}% (media {sum(erros) / len(erros) * 100:.2f}%)")

    with open(BASE / "comparacao_softmax.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["vx", "vy", "Ik_frac_sim_k", "softmax_ref_k",
                    "beta_ajustado", "desvio_max_pct"])
        for (vx, vy, ik), e in zip(dados, erros):
            fr = [x / sum(ik) for x in ik]
            sm = softmax(beta_opt, vx, vy)
            for k in range(3):
                w.writerow([vx, vy, f"{fr[k]:.6f}", f"{sm[k]:.6f}",
                            beta_opt, f"{e * 100:.3f}"])
    print(f"gravado: {BASE / 'comparacao_softmax.csv'}")


if __name__ == "__main__":
    main()
