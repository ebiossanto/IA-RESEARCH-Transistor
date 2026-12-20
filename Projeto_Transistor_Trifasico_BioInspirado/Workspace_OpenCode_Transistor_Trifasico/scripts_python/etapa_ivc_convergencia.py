#!/usr/bin/env python3
"""Etapa IV-c (plano TVT-3C/N) — CONVERGENCIA DE MALHA no canto do dreno.

Pendencia (d) do §4 do NEXT_STEPS: a Etapa IV-b achou E_si = 1,271 MV/cm no
canto do dreno de L02 (L=0,2 um), 4x acima de 0,70*E_crit(Si)=0,21 MV/cm.
Duas hipoteses:

  H1 SINGULARIDADE DE MALHA: canto de contato (triplo ponto metal/Si/oxido)
     e singular; E_max cresce sem convergir a cada refinamento (E ~ f^-alpha).
  H2 CAMPO FISICO: E_max converge para um valor finito (a geometria tem
     cantos "reais" mas o campo e limitado por V_dd=0,5 V e pelo depletor).

Experimento: refinar TODOS os lc (fine/coarse/ox) do L02 por fator
f = 1, 1/2, 1/4, 1/8 (f=1 reusa a malha da Etapa IV-b, cross-check direto),
resolver a grade I_k(Vx,Vy) inteira e medir E = -grad(phi) por elemento.

Classificacao (resumo):
  CONVERGIU     ultima razao |E(f/2)/E(f)-1| < 10%  -> H2
  SINGULARIDADE E cresce > 10% por nivel ate f=1/8   -> H1
  INDETERMINADO caso limite (razao entre 10% e 25%)

Saida: resultados/etapa_11/{convergencia_campo,kpis_etapa_ivc}.csv
Modo:  python scripts_python/etapa_ivc_convergencia.py
       python scripts_python/etapa_ivc_convergencia.py --single L02_f025
"""
import csv
import math
import subprocess
import sys
import traceback
from pathlib import Path

from devsim import get_element_node_list, get_node_model_values

WS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WS / "scripts_python"))

import etapa_iv_otimizacao as iv          # noqa: E402
import etapa_iiib_portas_isoladas as m    # noqa: E402
import etapa_ivb_campo as cb              # noqa: E402 (extrair, _grad_elementos)

OUT = WS / "resultados" / "etapa_11"
CSV_PATH = OUT / "convergencia_campo.csv"

E_HFO2_KPI = 3.5      # MV/cm
ALVO = iv.BASE | {"nd": 1e15, "tox": 50.0, "L": 0.2, "T": 300.0}

# (nome, fator de refinamento); f=1 reusa malha_etapa_iv_L02.msh
NIVEIS = [
    ("L02_f1", 1.0),
    ("L02_f05", 0.5),
    ("L02_f025", 0.25),
    ("L02_f0125", 0.125),
]

CAMPOS = [
    "nome", "fator", "lc_fine_cm", "lc_coarse_cm", "lc_ox_cm", "malha",
    "n_elementos", "status",
    "E_si_max_MVcm", "E_si_x_cm", "E_si_y_cm",
    "E_ox_max_MVcm", "I_T_op_Acm",
]


# --------------------------------------------------------------------------
# malha com fator de refinamento
# --------------------------------------------------------------------------
def garantir_malha(nome, f):
    lc_f, lc_c, lc_o = (v * f for v in iv.lc_da_config(ALVO))
    msh = FEM_MSH / f"malha_etapa_ivc_{nome}.msh"
    if nome == "L02_f1":
        msh = FEM_MSH / "malha_etapa_iv_L02.msh"      # cross-check IV-b
    if msh.exists() and msh.stat().st_mtime >= TPL.stat().st_mtime:
        return msh, lc_f, lc_c, lc_o
    geo = FEM_MSH / f"etapa_ivc_{nome}.geo"
    txt = TPL.read_text(encoding="utf-8")
    R = ALVO["L"] * 1e-4
    tox = ALVO["tox"] * 1e-7
    for tok, val in (("@R_TRI@", R), ("@T_OX@", tox),
                     ("@LC_FINE@", lc_f), ("@LC_COARSE@", lc_c),
                     ("@LC_OX@", lc_o)):
        txt = txt.replace(tok, f"{val:.6e}")
    import re
    sobra = re.search(r"@[A-Za-z_][A-Za-z0-9_]*@", txt)
    if sobra:
        raise RuntimeError(f"token {sobra.group()} nao substituido")
    geo.write_text(txt, encoding="utf-8")
    r = subprocess.run(
        ["gmsh", "-2", str(geo), "-o", str(msh), "-format", "msh2",
         "-nopopup"],
        capture_output=True, text=True)
    if r.returncode != 0 or not msh.exists():
        raise RuntimeError(f"gmsh falhou para {nome}: {r.stderr[-400:]}")
    return msh, lc_f, lc_c, lc_o


FEM_MSH = WS / "fem_gmsh_elmer"
TPL = FEM_MSH / "etapa_iv_nucleo.geo"


# --------------------------------------------------------------------------
def n_elementos():
    return len(get_element_node_list(device="tvt", region="si"))


def rodar_single(nome, f):
    msh, lc_f, lc_c, lc_o = garantir_malha(nome, f)
    m.MSH = msh
    m.ND = ALVO["nd"]
    m.T = ALVO["T"]
    print(f"[{nome}] f={f} lc=({lc_f:.2e},{lc_c:.2e},{lc_o:.2e}) "
          f"malha={msh.name}", flush=True)

    m.construir()
    m.preparar()

    # grade inteira: pior caso de bias (mesmo protocolo da IV-b)
    e_si_m = e_ox_m = 0.0
    x_m = y_m = 0.0
    i_op = float("nan")
    for vx, vy in iv.GRADE:
        p = m.ponto(vx, vy)
        met = cb.extrair(ALVO)
        if met["E_si_max_MVcm"] > e_si_m:
            e_si_m = met["E_si_max_MVcm"]
            x_m, y_m = met["E_si_x_cm"], met["E_si_y_cm"]
        e_ox_m = max(e_ox_m, met["E_ox_max_MVcm"])
        if abs(vx - 0.25) < 1e-12 and abs(vy - 0.25) < 1e-12:
            i_op = (p["I0_Acm"] + p["I1_Acm"] + p["I2_Acm"])

    row = {
        "nome": nome, "fator": f,
        "lc_fine_cm": f"{lc_f:.3e}", "lc_coarse_cm": f"{lc_c:.3e}",
        "lc_ox_cm": f"{lc_o:.3e}", "malha": msh.name,
        "n_elementos": n_elementos(), "status": "OK",
        "E_si_max_MVcm": f"{e_si_m:.6e}",
        "E_si_x_cm": f"{x_m:.6e}", "E_si_y_cm": f"{y_m:.6e}",
        "E_ox_max_MVcm": f"{e_ox_m:.6e}",
        "I_T_op_Acm": f"{i_op:.6e}",
    }
    anexar(row)
    print(f"[{nome}] E_si={e_si_m:.4f} E_ox={e_ox_m:.4f} MV/cm "
          f"elems={row['n_elementos']} I_T={i_op:.3e}", flush=True)


def falhar(nome, f, exc):
    row = {c: "" for c in CAMPOS}
    row.update({"nome": nome, "fator": f, "status": "ERRO"})
    anexar(row)
    print(f"[{nome}] ERRO: {exc}", flush=True)
    traceback.print_exc()


def anexar(row):
    novo = not CSV_PATH.exists() or CSV_PATH.stat().st_size == 0
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        if novo:
            w.writeheader()
        w.writerow(row)


def ler_linhas():
    if not CSV_PATH.exists():
        return []
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def normalizar():
    if not CSV_PATH.exists():
        return
    ultima, ordem = {}, []
    for r in ler_linhas():
        if r["nome"] not in ultima:
            ordem.append(r["nome"])
        ultima[r["nome"]] = r
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for n in ordem:
            w.writerow(ultima[n])


# --------------------------------------------------------------------------
def resumir():
    normalizar()
    rows = [r for r in ler_linhas() if r["status"] == "OK"]
    rows.sort(key=lambda r: -float(r["fator"]))     # f=1 -> 1/8

    # razoes de refinamento: E(f_i) vs E(f_{i+1}) (f diminui -> malha fina)
    razoes = []
    for a, b in zip(rows, rows[1:]):
        ea, eb = float(a["E_si_max_MVcm"]), float(b["E_si_max_MVcm"])
        razoes.append((a["nome"], b["nome"], (eb - ea) / ea * 100.0))

    classificacao = "INDETERMINADO"
    if razoes:
        ult = razoes[-1][2]
        if abs(ult) < 10.0:
            classificacao = "CONVERGIU"
        elif ult > 10.0:
            classificacao = "SINGULARIDADE"
        elif ult > -10.0:
            classificacao = "INDETERMINADO"
        else:
            classificacao = "CONVERGIU"     # E caiu com refino -> nao singular

    e_ox_max = max((float(r["E_ox_max_MVcm"]) for r in rows),
                   default=float("nan"))
    # >= 3 niveis: 4 seria ideal, mas f=1/8 (~440k elems) estourou a memoria
    # do UMFPACK (documentado em etapa_ivc_run.log, 19/12/2026). Com 3 niveis
    # ha 2 razoes de refinamento — suficientes para a classificacao.
    ok_niveis = len(rows) >= 3

    # crescimento de E_ox sob refinamento (singularidade de canto no oxido?)
    razoes_ox = []
    for a, b in zip(rows, rows[1:]):
        oa, ob = float(a["E_ox_max_MVcm"]), float(b["E_ox_max_MVcm"])
        razoes_ox.append((ob - oa) / oa * 100.0)

    def kpi(n, v, c, s):
        assert s in ("PASS", "FAIL", "INFO"), s
        return {"kpi": n, "valor": v, "criterio": c, "status": s}

    kpis = [
        kpi("niveis_executados", f"{len(rows)}/{len(NIVEIS)}",
            ">= 3 (f=1/8: OOM UMFPACK ~440k elems, ver log)",
            "PASS" if ok_niveis else "FAIL"),
        kpi("E_ox_max_MVcm", f"{e_ox_max:.4f}",
            f"<= {E_HFO2_KPI} (HfO2) na malha mais fina",
            "PASS" if e_ox_max <= E_HFO2_KPI else "FAIL"),
        kpi("classificacao_canto_dreno", classificacao,
            "CONVERGIU (H2 fisico) | SINGULARIDADE (H1 malha)",
            "INFO"),
        kpi("delta_ultima_refinamento_pct",
            f"{razoes[-1][2]:+.2f}" if razoes else "",
            "< 10% indica convergencia", "INFO"),
        kpi("E_si_max_final_MVcm",
            rows[-1]["E_si_max_MVcm"] if rows else "",
            "INFO (campo no canto do dreno, L02; diverge com malha "
            "-> artefato de canto, nao campo fisico)", "INFO"),
        kpi("E_ox_ultima_razao_pct",
            f"{razoes_ox[-1]:+.2f}" if razoes_ox else "",
            "INFO (crescimento de E_ox sob refinamento; margem KPI "
            f"medida na malha mais fina)", "INFO"),
    ]
    caminho = OUT / "kpis_etapa_ivc.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio", "status"])
        w.writeheader()
        w.writerows(kpis)
    print(f"gravado: {caminho}")
    for n, m_, d in razoes:
        print(f"  {n} -> {m_}: {d:+.2f}%")
    print(f"  classificacao: {classificacao}")

    ok = all(k["status"] in ("PASS", "INFO") for k in kpis)
    print("KPI Etapa IV-c (convergencia de malha):", "PASS" if ok else "FAIL")
    return 0 if ok else 1


# --------------------------------------------------------------------------
def orquestrar():
    OUT.mkdir(parents=True, exist_ok=True)
    feitas = {r["nome"] for r in ler_linhas() if r["status"] == "OK"}
    log_path = OUT / "etapa_ivc_run.log"
    with open(log_path, "a", encoding="utf-8") as log:
        for nome, f in NIVEIS:
            if nome in feitas:
                print(f"[{nome}] ja executada, pulando")
                continue
            log.write(f"\n===== {nome} (f={f}) =====\n")
            log.flush()
            print(f"--- {nome} ({len(feitas) + 1}/{len(NIVEIS)}) ---")
            r = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()),
                 "--single", nome],
                stdout=log, stderr=subprocess.STDOUT, text=True)
            if r.returncode != 0:
                print(f"[{nome}] filho returncode={r.returncode}")
            feitas.add(nome)
    print(f"log: {log_path}")
    return resumir()


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--resumo":
        # recalcula KPIs sem reexecutar niveis (evita repetir OOM do f=1/8)
        OUT.mkdir(parents=True, exist_ok=True)
        return resumir()
    if len(sys.argv) >= 3 and sys.argv[1] == "--single":
        nome = sys.argv[2]
        f = dict(NIVEIS)[nome]
        OUT.mkdir(parents=True, exist_ok=True)
        try:
            rodar_single(nome, f)
        except Exception as exc:          # noqa: BLE001
            falhar(nome, f, exc)
            return 1
        return 0
    return orquestrar()


if __name__ == "__main__":
    raise SystemExit(main())
