#!/usr/bin/env python3
"""Etapa VI (plano TVT-3C/N, p.10-11) — demonstrador computacional.

Atividades do plano atendidas neste script:
  - desenvolvimento de demonstrador computacional;
  - investigação de circuitos analógicos (transcondutor + distribuidor/WTA);
  - avaliação de aplicações em processamento vetorial (avaliador de
    distribuição analógico com métrica de erro vs softmax ideal).

MODELO FINAL (comportamental, nao TCAD): interpolacao bilinear de
I_k(Vx,Vy) sobre a grade 3x3 da Etapa III-b (curvas_ik.csv). Validacao:
  (a) exatidao nodal; (b) conservacao das fracoes; (c) Jacobiano numerico
  vs Gm medido no DEVSIM (gm_matriz.csv, Etapa III-b); (d) recalculo do
  desvio vs softmax (comparacao_softmax.csv).

Saidas: resultados/etapa_16/{varredura_wta.csv, jacobiano_crosscheck.csv,
demonstrador.png, kpis_demonstrador_vi.csv}
"""
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt          # noqa: E402
import numpy as np                       # noqa: E402

WS = Path(__file__).resolve().parent.parent
OUT = WS / "resultados" / "etapa_16"
CURVAS = WS / "resultados" / "etapa_08" / "curvas_ik.csv"
GM = WS / "resultados" / "etapa_08" / "gm_matriz.csv"
SOFTMAX = WS / "resultados" / "etapa_08" / "comparacao_softmax.csv"
KPI_VB = WS / "resultados" / "etapa_13" / "kpis_etapa_vb.csv"
KPI_VC = WS / "resultados" / "etapa_14" / "kpis_etapa_vc.csv"

CSV_WTA = OUT / "varredura_wta.csv"
CSV_JAC = OUT / "jacobiano_crosscheck.csv"
FIG = OUT / "demonstrador.png"
CSV_KPIS = OUT / "kpis_demonstrador_vi.csv"

XS = (0.0, 0.25, 0.5)      # grades dos portoes (V)
H_JAC = 1e-4               # V, passo do Jacobiano numerico
N_SWEEP = 51               # pontos da varredura WTA


def ler(caminho):
    assert caminho.exists(), f"rode antes: falta {caminho}"
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def kpi_num(caminho, nome):
    for r in ler(caminho):
        if r["kpi"] == nome:
            return float(r["valor"])
    raise KeyError(nome)


# ------------------------------------------------------- modelo comportamental
def carrega_grade():
    """(vx, vy) -> [I0, I1, I2] em A/cm (fonte unica: curvas_ik.csv)."""
    gr = {}
    for r in ler(CURVAS):
        gr[(float(r["vx"]), float(r["vy"]))] = [float(r[f"I{k}_Acm"])
                                                for k in range(3)]
    assert len(gr) == 9, f"grade esperada 3x3, veio {len(gr)}"
    return gr


def interpola(gr, vx, vy):
    """Bilinear I_k(Vx,Vy) dentro da grade 3x3 (clamp nas bordas)."""
    vx = min(max(vx, XS[0]), XS[-1])
    vy = min(max(vy, XS[0]), XS[-1])
    ix = 0 if vx < XS[1] else 1
    iy = 0 if vy < XS[1] else 1
    tx = (vx - XS[ix]) / 0.25
    ty = (vy - XS[iy]) / 0.25
    out = []
    for k in range(3):
        f00 = gr[(XS[ix], XS[iy])][k]
        f10 = gr[(XS[ix + 1], XS[iy])][k]
        f01 = gr[(XS[ix], XS[iy + 1])][k]
        f11 = gr[(XS[ix + 1], XS[iy + 1])][k]
        out.append((1 - tx) * (1 - ty) * f00 + tx * (1 - ty) * f10
                   + (1 - tx) * ty * f01 + tx * ty * f11)
    return out


def fracoes(I):
    s = sum(I)
    return [i / s for i in I]


# --------------------------------------------------------------------- main
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    gr = carrega_grade()

    # (a) exatidao nodal: interpolacao reproduz os 9 pontos medidos
    err_nodal = max(abs(interpola(gr, vx, vy)[k] - gr[(vx, vy)][k])
                    for vx in XS for vy in XS for k in range(3))

    # (b) fracoes recomputadas = colunas frac* do curvas_ik
    err_frac = 0.0
    for r in ler(CURVAS):
        I = [float(r[f"I{k}_Acm"]) for k in range(3)]
        fr = fracoes(I)
        for k in range(3):
            err_frac = max(err_frac, abs(fr[k] - float(r[f"frac{k}"])))

    # (c) Jacobiano numerico no ponto de operacao (0.25; 0.25) vs DEVSIM
    vx0, vy0 = 0.25, 0.25
    jac = {}
    for k in range(3):
        ip = interpola(gr, vx0 + H_JAC, vy0)
        im = interpola(gr, vx0 - H_JAC, vy0)
        jac[("dVx", k)] = (ip[k] - im[k]) / (2 * H_JAC)
        ip = interpola(gr, vx0, vy0 + H_JAC)
        im = interpola(gr, vx0, vy0 - H_JAC)
        jac[("dVy", k)] = (ip[k] - im[k]) / (2 * H_JAC)
    gm_dev = {}
    for r in ler(GM):
        k = int(r["grandeza"].replace("I", "").replace("_Acm", ""))
        gm_dev[("dVx", k)] = float(r["dVx_Scm"])
        gm_dev[("dVy", k)] = float(r["dVy_Scm"])
    with open(CSV_JAC, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["grandeza", "derivada", "numerico_Scm", "devsim_Scm",
                    "desvio_pct"])
        max_jac_pct = 0.0
        for k in range(3):
            for d in ("dVx", "dVy"):
                num, dev = jac[(d, k)], gm_dev[(d, k)]
                pct = abs(num - dev) / abs(dev) * 100.0
                max_jac_pct = max(max_jac_pct, pct)
                w.writerow([f"I{k}", d, f"{num:.6e}", f"{dev:.6e}",
                            f"{pct:.3f}"])

    # (d) recalculo do desvio vs softmax a partir das colunas do proprio CSV
    grupos = {}
    for r in ler(SOFTMAX):
        grupos.setdefault((r["vx"], r["vy"]), []).append(r)
    err_desvio = 0.0
    desvios = {}
    for chave, linhas in grupos.items():
        calc = 100.0 * max(abs(float(r["Ik_frac_sim_k"]) -
                               float(r["softmax_ref_k"])) for r in linhas)
        est = float(linhas[0]["desvio_max_pct"])
        desvios[chave] = calc
        err_desvio = max(err_desvio, abs(calc - est))

    # --- varredura WTA suave (aplicacao analogica / processamento vetorial) ---
    linhas_wta = []
    for vy in XS:
        for i in range(N_SWEEP):
            vx = 0.5 * i / (N_SWEEP - 1)
            I = interpola(gr, vx, vy)
            fr = fracoes(I)
            linhas_wta.append((vy, vx, I, fr))
    with open(CSV_WTA, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["vy", "vx", "i0_Acm", "i1_Acm", "i2_Acm",
                    "frac0", "frac1", "frac2"])
        for vy, vx, I, fr in linhas_wta:
            w.writerow([f"{vy:.2f}", f"{vx:.4f}"]
                       + [f"{v:.6e}" for v in I]
                       + [f"{v:.6f}" for v in fr])

    sweep025 = [t for t in linhas_wta if t[0] == 0.25]
    fracs0 = [t[3][0] for t in sweep025]
    swing_frac0 = (max(fracs0) - min(fracs0)) * 100.0
    dominantes = {int(np.argmax(t[3])) for t in sweep025}
    dom_txt = ("frac0 em toda a varredura" if dominantes == {0}
               else f"canais dominantes trocam: {sorted(dominantes)}")

    # --- KPIs ---
    # energia/latencia por avaliacao: valores ja medidos (V-b + V-c)
    cmp_rows = ler(WS / "resultados" / "etapa_13" /
                   "comparacao_tvt_cmose.csv")
    e_av = float([r for r in cmp_rows
                  if r["metrica"] == "energia_op_fJ_tau_atraso"][0]["tvt"])
    lat_av = kpi_num(KPI_VC, "atraso_conservador_ps")
    desvio_max = max(desvios.values())

    def kpi(nome, valor, criterio, status):
        return {"kpi": nome, "valor": valor, "criterio": criterio,
                "status": status}

    linhas = [
        kpi("modelo_nodal_max_abs_Acm", f"{err_nodal:.3e}",
            "< 1e-12 (interpolação reproduz os 9 pontos medidos)",
            "PASS" if err_nodal < 1e-12 else "FAIL"),
        kpi("fracoes_consistentes_max_abs", f"{err_frac:.3e}",
            "< 1e-9 (I_k/somam vs colunas frac* de curvas_ik)",
            "PASS" if err_frac < 1e-9 else "FAIL"),
        kpi("jacobiano_vs_gm_max_pct", f"{max_jac_pct:.3f}",
            "< 15 (bilinear 3x3 vs derivada pontual DEVSIM; ruído ~4%)",
            "PASS" if max_jac_pct < 15.0 else "FAIL"),
        kpi("desvio_softmax_recalculado_pct", f"{desvio_max:.3f}",
            "= 31.101 (Etapa III-b, ±0.01) — cross-check",
            "PASS" if abs(desvio_max - 31.101) < 0.01 else "FAIL"),
        kpi("erro_distribuicao_max_pct", f"{desvio_max:.3f}",
            "< 5 (plano §9, sucesso funcional)",
            "FAIL" if desvio_max >= 5.0 else "PASS"),
        kpi("wta_swing_frac0_ppt", f"{swing_frac0:.3f}",
            "INFO: varredura Vx 0..0,5 V @ Vy=0,25 (ganho analógico)",
            "INFO"),
        kpi("wta_canal_dominante", dom_txt,
            "INFO: estabilidade da seleção na faixa medida", "INFO"),
        kpi("energia_por_avaliacao_fJ", f"{e_av:.3f}",
            "INFO: E na τ operacional (Etapa V-b, com carga pendente)",
            "INFO"),
        kpi("latencia_por_avaliacao_ps", f"{lat_av:.2f}",
            "INFO: atraso conservador (Etapa V-c, sem carga de saída)",
            "INFO"),
    ]
    with open(CSV_KPIS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio",
                                          "status"])
        w.writeheader()
        w.writerows(linhas)

    # --- figura: 3 painéis ---
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.6))
    cores = ["#2b6cb0", "#c53030", "#2f855a"]

    ax = axes[0]
    vxs = [t[1] for t in sweep025]
    for k in range(3):
        ax.plot([v * 1e3 for v in vxs], [t[3][k] for t in sweep025],
                color=cores[k], lw=2, label=f"frac{k} (canal {k})")
    ax.set_xlabel("Vx (mV)  [Vy = 250 mV fixo]")
    ax.set_ylabel("fração da corrente I_k / ΣI")
    ax.set_title(f"Distribuidor analógico (WTA suave)\n"
                 f"swing frac0 = {swing_frac0:.1f} p.p. em 0,5 V")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[1]
    larg = 0.2
    xpos = np.arange(3)
    d_num_vx = [jac[("dVx", k)] for k in range(3)]
    d_dev_vx = [gm_dev[("dVx", k)] for k in range(3)]
    d_num_vy = [jac[("dVy", k)] for k in range(3)]
    d_dev_vy = [gm_dev[("dVy", k)] for k in range(3)]
    ax.bar(xpos - 1.5 * larg, d_num_vx, larg, label="dI/dVx num.",
           color="#2b6cb0")
    ax.bar(xpos - 0.5 * larg, d_dev_vx, larg, label="dI/dVx DEVSIM",
           color="#90cdf4")
    ax.bar(xpos + 0.5 * larg, d_num_vy, larg, label="dI/dVy num.",
           color="#c53030")
    ax.bar(xpos + 1.5 * larg, d_dev_vy, larg, label="dI/dVy DEVSIM",
           color="#feb2b2")
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xticks(xpos, ["I0", "I1", "I2"])
    ax.set_ylabel("transcondutância (S/cm)")
    ax.set_title(f"Jacobiano vs DEVSIM (0,25; 0,25)\n"
                 f"desvio máx. = {max_jac_pct:.1f}%")
    ax.grid(alpha=0.3, axis="y")
    ax.legend(fontsize=7)

    ax = axes[2]
    chaves_ord = sorted(desvios, key=lambda c: (float(c[1]), float(c[0])))
    rotulos = [f"({c[0]};{c[1]})" for c in chaves_ord]
    vals = [desvios[c] for c in chaves_ord]
    ax.bar(rotulos, vals, color=["#c53030" if v >= 5 else "#2f855a"
                                 for v in vals])
    ax.axhline(5.0, color="k", ls="--", lw=1.2,
               label="critério §9: < 5%")
    ax.set_ylabel("desvio máximo vs softmax (%)")
    ax.set_title(f"Avaliação como primitiva softmax\n"
                 f"erro máx. = {desvio_max:.1f}% (média "
                 f"{np.mean(list(vals)):.1f}%)")
    ax.tick_params(axis="x", rotation=45, labelsize=7)
    ax.grid(alpha=0.3, axis="y")
    ax.legend(fontsize=8)

    fig.suptitle("Etapa VI — demonstrador computacional do TVT "
                 "(modelo comportamental bilinear sobre a grade III-b)",
                 fontsize=12)
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    fig.savefig(FIG, dpi=140)
    plt.close(fig)

    print("[vi] Demonstrador:")
    for r in linhas:
        print(f"[vi]   {r['kpi']:34s} [{r['status']:4s}] {r['valor']}")
    print(f"[vi] figuras/dados: {FIG.name}, {CSV_WTA.name}, {CSV_JAC.name}")
    falhas = sum(1 for r in linhas if r["status"] == "FAIL"
                 and r["kpi"] != "erro_distribuicao_max_pct")
    print(f"[vi] Demonstrador: {'PASS' if falhas == 0 else 'FAIL'} "
          f"({falhas} falhas; erro distribuição é FAIL esperado do TVT)")
    return 0 if falhas == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
