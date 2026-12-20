#!/usr/bin/env python3
"""Etapa IV-b (plano TVT-3C/N) — KPI DE RIGIDEZ DIETRICA nos vertices.

Fecha o item 4 do §4 do NEXT_STEPS: a Etapa IV variou CORRENTE; aqui medimos
CAMPO ELETRICO E_max nas 13 configuracoes da varredura, no pior caso de bias
(a grade inteira I_k(Vx,Vy) em [0,0.5]^2).

Metodo (sem inventar API): E = -grad(Potential) exato por elemento
(triangulo linear: phi = a + b*x + c*y -> E = -(b,c), constante no
elemento). Coordenadas vem dos node models 'x','y' do DEVSIM.

KPIs (AGENTS.md §3.1):
  - HfO2 no oxido: E_max <= 3,5 MV/cm (0,70 * 5,0 MV/cm de ruptura).
  - Vertices do Reuleaux (zona do arco, raio ~2*r_v do centro do arco):
    reportado em Si; referencia 0,70*E_crit(Si)=0,21 MV/cm -> INFO.

Saida: resultados/etapa_10/{campo_max,kpis_etapa_ivb}.csv
Modo:  python scripts_python/etapa_ivb_campo.py            # varredura
       python scripts_python/etapa_ivb_campo.py --single base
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

import etapa_iv_otimizacao as iv          # noqa: E402  (CONFIGS, BASE, malha)
import etapa_iiib_portas_isoladas as m    # noqa: E402  (device builder)

OUT = WS / "resultados" / "etapa_10"
CAMPO_CSV = OUT / "campo_max.csv"

E_HFO2_KPI = 3.5        # MV/cm (AGENTS.md: 0,70 * 5,0)
E_SI_REF = 0.21         # MV/cm (0,70 * 0,3 critico do Si) -> INFO

CAMPOS = [
    "nome", "vx", "vy", "t_ox_nm", "L_um",
    "E_ox_max_MVcm", "E_ox_x_cm", "E_ox_y_cm",
    "E_si_max_MVcm", "E_si_x_cm", "E_si_y_cm",
    "E_si_vert_MVcm", "ox_kpi", "vert_info",
]


# --------------------------------------------------------------------------
# campo eletrico por elemento
# --------------------------------------------------------------------------
def _grad_elementos(region):
    """Lista de (|E| V/cm, x_cm, y_cm) por triangulo de `region`."""
    els = get_element_node_list(device="tvt", region=region)
    phi = get_node_model_values(device="tvt", region=region, name="Potential")
    xs = get_node_model_values(device="tvt", region=region, name="x")
    ys = get_node_model_values(device="tvt", region=region, name="y")
    out = []
    for tri in els:
        n0, n1, n2 = int(tri[0]), int(tri[1]), int(tri[2])
        x0, y0, p0 = xs[n0], ys[n0], phi[n0]
        x1, y1, p1 = xs[n1], ys[n1], phi[n1]
        x2, y2, p2 = xs[n2], ys[n2], phi[n2]
        det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if det == 0.0:
            continue
        b = ((p1 - p0) * (y2 - y0) - (p2 - p0) * (y1 - y0)) / det
        c = ((p2 - p0) * (x1 - x0) - (p1 - p0) * (x2 - x0)) / det
        out.append((math.hypot(b, c),
                    (x0 + x1 + x2) / 3.0, (y0 + y1 + y2) / 3.0))
    return out


def _centros_vertice(cfg):
    """Centros dos arcos de vertice (mesmo f_c do .geo), em cm."""
    R = cfg["L"] * 1e-4
    r_v = 25.0 / 110.0 * R
    f_c = 1.0 - 2.0 * r_v / R
    return [(R * math.cos(k * 2 * math.pi / 3) * f_c,
             R * math.sin(k * 2 * math.pi / 3) * f_c) for k in range(3)], r_v


def extrair(cfg):
    """E_max (MV/cm) em ox, Si global e Si na zona de vertice."""
    els_ox = _grad_elementos("ox")
    els_si = _grad_elementos("si")
    e_ox, x_ox, y_ox = max(els_ox)
    e_si, x_si, y_si = max(els_si)

    centros, r_v = _centros_vertice(cfg)
    zona = [e for e in els_si
            if min(math.hypot(e[1] - cx, e[2] - cy) for cx, cy in centros)
            <= 2.1 * r_v]
    e_vert = max(zona)[0] if zona else float("nan")

    return {
        "E_ox_max_MVcm": e_ox / 1e6, "E_ox_x_cm": x_ox, "E_ox_y_cm": y_ox,
        "E_si_max_MVcm": e_si / 1e6, "E_si_x_cm": x_si, "E_si_y_cm": y_si,
        "E_si_vert_MVcm": e_vert / 1e6,
    }


# --------------------------------------------------------------------------
# uma configuracao
# --------------------------------------------------------------------------
def rodar_single(nome, cfg):
    msh = iv.garantir_malha(nome, cfg)
    m.ND = cfg["nd"]
    m.T = cfg["T"]
    m.MSH = msh
    print(f"[{nome}] ND={cfg['nd']:.0e} tox={cfg['tox']:g}nm "
          f"L={cfg['L']:g}um T={cfg['T']:g}K malha={msh.name}", flush=True)

    m.construir()
    m.preparar()

    for vx, vy in iv.GRADE:
        m.ponto(vx, vy)
        met = extrair(cfg)
        row = {
            "nome": nome, "vx": vx, "vy": vy,
            "t_ox_nm": f"{cfg['tox']:g}", "L_um": f"{cfg['L']:g}",
            **{k: (f"{v:.6e}" if isinstance(v, float) else v)
               for k, v in met.items()},
            "ox_kpi": "PASS" if met["E_ox_max_MVcm"] <= E_HFO2_KPI else "FAIL",
            "vert_info": ("dentro_ref" if met["E_si_vert_MVcm"] <= E_SI_REF
                          else "acima_ref"),
        }
        anexar(row)
        print(f"  ({vx:.2f},{vy:.2f}) E_ox={met['E_ox_max_MVcm']:.4f} "
              f"E_si={met['E_si_max_MVcm']:.4f} "
              f"E_vert={met['E_si_vert_MVcm']:.4f} MV/cm "
              f"[{row['ox_kpi']}]", flush=True)


def falhar(nome, cfg, exc):
    row = {c: "" for c in CAMPOS}
    row.update({"nome": nome, "t_ox_nm": f"{cfg['tox']:g}",
                "L_um": f"{cfg['L']:g}", "ox_kpi": "ERRO",
                "vert_info": "ERRO"})
    anexar(row)
    print(f"[{nome}] ERRO: {exc}", flush=True)
    traceback.print_exc()


def anexar(row):
    novo = not CAMPO_CSV.exists() or CAMPO_CSV.stat().st_size == 0
    with open(CAMPO_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        if novo:
            w.writeheader()
        w.writerow(row)


def ler_linhas():
    if not CAMPO_CSV.exists():
        return []
    with open(CAMPO_CSV, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def normalizar():
    """Ultima linha por (nome, vx, vy) — re-run limpo."""
    if not CAMPO_CSV.exists():
        return
    ultima, ordem = {}, []
    for r in ler_linhas():
        chave = (r["nome"], r["vx"], r["vy"])
        if chave not in ultima:
            ordem.append(chave)
        ultima[chave] = r
    with open(CAMPO_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        for k in ordem:
            w.writerow(ultima[k])


# --------------------------------------------------------------------------
# resumo / KPIs
# --------------------------------------------------------------------------
def resumir():
    normalizar()
    rows = ler_linhas()
    nomes = sorted({r["nome"] for r in rows})
    n_cfg, grade = len(iv.CONFIGS), len(iv.GRADE)

    def kpi(nome_k, valor, criterio, status):
        assert status in ("PASS", "FAIL", "INFO"), status
        return {"kpi": nome_k, "valor": valor, "criterio": criterio,
                "status": status}

    e_ox_max = max((float(r["E_ox_max_MVcm"]) for r in rows),
                   default=float("nan"))
    e_si_max = max((float(r["E_si_max_MVcm"]) for r in rows),
                   default=float("nan"))
    e_vert_max = max((float(r["E_si_vert_MVcm"]) for r in rows),
                     default=float("nan"))
    n_fail = sum(r["ox_kpi"] != "PASS" for r in rows)

    kpis = [
        kpi("configs_com_campo", f"{len(nomes)}/{n_cfg}", f"={n_cfg}",
            "PASS" if len(nomes) == n_cfg else "FAIL"),
        kpi("pontos_por_config", f"{len(rows)}/{n_cfg * grade}",
            f"={n_cfg * grade}",
            "PASS" if len(rows) == n_cfg * grade else "FAIL"),
        kpi("E_ox_max_MVcm", f"{e_ox_max:.4f}", "<= 3,5 (HfO2)",
            "PASS" if e_ox_max <= E_HFO2_KPI else "FAIL"),
        kpi("pontos_ox_FAIL", str(n_fail), "= 0",
            "PASS" if n_fail == 0 else "FAIL"),
        kpi("E_si_max_MVcm", f"{e_si_max:.4f}",
            "INFO (contato/canto: singularidade de malha, sem KPI no AGENTS)",
            "INFO"),
        kpi("E_si_vertice_MVcm", f"{e_vert_max:.4f}",
            f"<= {E_SI_REF} (0,70*Ecrit Si) -> INFO acima da ref",
            "INFO" if e_vert_max > E_SI_REF else "PASS"),
    ]
    caminho = OUT / "kpis_etapa_ivb.csv"
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kpi", "valor", "criterio", "status"])
        w.writeheader()
        w.writerows(kpis)
    print(f"gravado: {caminho}")

    ok = all(k["status"] in ("PASS", "INFO") for k in kpis)
    print("KPI Etapa IV-b (rigidez dieletrica):", "PASS" if ok else "FAIL")
    return 0 if ok else 1


# --------------------------------------------------------------------------
def orquestrar():
    OUT.mkdir(parents=True, exist_ok=True)
    feitas = {r["nome"] for r in ler_linhas()
              if r["ox_kpi"] in ("PASS", "FAIL")}
    log_path = OUT / "etapa_ivb_run.log"
    with open(log_path, "a", encoding="utf-8") as log:
        for nome, ov in iv.CONFIGS:
            if nome in feitas:
                print(f"[{nome}] ja executada, pulando")
                continue
            cfg = {**iv.BASE, **ov}
            log.write(f"\n===== {nome} =====\n")
            log.flush()
            print(f"--- {nome} ({len(feitas) + 1}/{len(iv.CONFIGS)}) ---")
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
    if len(sys.argv) >= 3 and sys.argv[1] == "--single":
        nome = sys.argv[2]
        ov = dict(iv.CONFIGS[[c[0] for c in iv.CONFIGS].index(nome)][1])
        cfg = {**iv.BASE, **ov}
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
