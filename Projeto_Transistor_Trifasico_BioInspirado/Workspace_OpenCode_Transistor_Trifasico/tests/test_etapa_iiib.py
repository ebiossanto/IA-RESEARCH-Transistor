"""Etapa III-b — validacao das portas isoladas (pilhas HfO2/Si, DEVSIM 2D).

Criterios do plano TVT-3C/N:
  - conservacao de carga (soma das correntes de contato ~ 0);
  - isolamento DC dos portoes (regiao oxido sem equacoes de portadores);
  - sinal fisico: drenos coletam corrente positiva sob bias da fonte;
  - fracoes I_k/sum I_k somam 1 (estrutura I_k = I_T * fracao do plano);
  - NAO-LINEARIDADE da resposta (barreira MOS) — teste da especificacao
    softmax (Etapa III ohmica era linear, desvio 13,4%);
  - reprodutibilidade: re-execucao do DEVSIM reproduz o CSV (teste lento).

Rodar:  python -m pytest tests/ -v
"""
import csv
import sys
from pathlib import Path

import pytest

WS = Path(__file__).resolve().parent.parent
BASE = WS / "resultados" / "etapa_08"
sys.path.insert(0, str(WS / "scripts_python"))

pytest.importorskip("devsim")


def _ler_curvas():
    with open(BASE / "curvas_ik.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _ler_kpis():
    with open(BASE / "kpis_etapa_iii_b.csv", newline="",
              encoding="utf-8") as f:
        return {r["kpi"]: r for r in csv.DictReader(f)}


def test_csvs_da_etapa_presentes():
    """Os entregaveis da Etapa III-b estao gravados."""
    for nome in ("curvas_ik.csv", "gm_matriz.csv", "kpis_etapa_iii_b.csv",
                 "comparacao_softmax.csv"):
        assert (BASE / nome).exists(), f"{nome} ausente"


def test_conservacao_de_carga():
    """Soma de todas as correntes de contato ~ 0 (criterio do plano)."""
    linhas = _ler_curvas()
    assert len(linhas) == 9, "grade 3x3 de (Vx,Vy) incompleta"
    for l in linhas:
        cons = float(l["conservacao_rel"])
        assert cons < 1e-9, \
            f"conservacao falha em Vx={l['vx']} Vy={l['vy']}: {cons:.2e}"


def test_corrente_entra_pela_fonte_e_sai_pelos_drenos():
    """I_fonte = I0+I1+I2 (portoes nao conduzem DC — isolamento estrutural)."""
    for l in _ler_curvas():
        src = float(l["I_src_Acm"])
        ik = float(l["I0_Acm"]) + float(l["I1_Acm"]) + float(l["I2_Acm"])
        assert src > 0.0, "fonte deve injetar corrente"
        assert abs(src - ik) <= 1e-9 * max(src, 1e-12), \
            f"Isrc={src:.6e} != soma Ik={ik:.6e} (portao conduzindo?)"


def test_sinal_fisico_dos_drenos():
    """Os tres drenos coletam (I_k > 0 saindo) em todos os pontos."""
    for l in _ler_curvas():
        for k in ("I0_Acm", "I1_Acm", "I2_Acm"):
            assert float(l[k]) > 0.0, \
                f"{k} <= 0 em Vx={l['vx']} Vy={l['vy']}"


def test_fracoes_somam_1():
    """Estrutura do plano: I_k = I_T * fracao_k com sum fracao_k = 1."""
    for l in _ler_curvas():
        s = (float(l["frac0"]) + float(l["frac1"]) + float(l["frac2"]))
        assert abs(s - 1.0) < 1e-9, f"fracoes somam {s:.12f}"


def test_nao_linearidade_da_resposta():
    """A barreira MOS produz curvatura mensuravel em I_k(Vx) e I_k(Vy).

    Etapa III (ohmica) era linear exata (curvatura ~0). Aqui a depletacao
    sob o portao deve gerar 2a diferenca > 5% da amplitude (ruido do
    solver < 4%).
    """
    linhas = _ler_curvas()
    p = {(float(l["vx"]), float(l["vy"])): l for l in linhas}
    curvs = []
    for chave in ("I0_Acm", "I1_Acm", "I2_Acm"):
        c_vx = abs(float(p[(0.0, 0.0)][chave]) - 2 * float(p[(0.25, 0.0)][chave])
                   + float(p[(0.5, 0.0)][chave]))
        c_vy = abs(float(p[(0.0, 0.0)][chave]) - 2 * float(p[(0.0, 0.25)][chave])
                   + float(p[(0.0, 0.5)][chave]))
        escala = max(abs(float(p[(vx, vy)][chave]))
                     for vx in (0.0, 0.25, 0.5)
                     for vy in (0.0, 0.25, 0.5)) or 1.0
        curvs.append(max(c_vx, c_vy) / escala)
    curv_max = max(curvs)
    assert curv_max > 0.05, \
        f"resposta praticamente linear (curvatura {curv_max*100:.2f}%)"


@pytest.mark.xfail(
    reason="HIPÓTESE REFUTADA (19/12/2026): desvio 31,1% > 22,6% da Etapa III. "
           "Causas estruturais: (a) baseline assimétrico — fonte sempre 0,5 V, "
           "I(0,0)≠0, frações [0,487,0,490,0,022] mas softmax v=0 dá [⅓,⅓,⅓]; "
           "(b) forte inversão não é exponencial. Ver NEXT_STEPS §1d.",
    strict=False)
def test_softmax_melhor_que_etapa_iii():
    """A especificacao softmax descreve MELHOR esta resposta nao-linear
    do que a linear da Etapa III (desvio max 22,6%)."""
    kpis = _ler_kpis()
    d = float(kpis["softmax_desvio_max_pct"]["valor"])
    assert d < 22.6, f"desvio softmax {d:.2f}% nao melhorou vs Etapa III"


def test_gm_portao_ativo():
    """A matriz de transcondutancias existe e os portoes modulam correntes."""
    with open(BASE / "gm_matriz.csv", newline="", encoding="utf-8") as f:
        gm = list(csv.DictReader(f))
    assert len(gm) == 3
    vals = [abs(float(v)) for r in gm
            for k, v in r.items() if k.endswith("_Scm")]
    assert max(vals) > 0.0, "G_m toda nula: portao sem efeito"


@pytest.mark.slow
def test_reprodutibilidade_devsim():
    """Re-execucao do DEVSIM reproduz a linha (Vx=0.25, Vy=0) do CSV.

    Tolerancia 5%: mesmo nao-determinismo documentado na Etapa III
    (Newton com convergencia linear, ver NEXT_STEPS 1c).
    """
    import etapa_iiib_portas_isoladas as m
    m.construir()
    m.preparar()                # equilibrio + fonte (mesmo caminho do script)
    p = m.ponto(0.25, 0.0)
    ref = {(float(l["vx"]), float(l["vy"])): l
           for l in _ler_curvas()}[(0.25, 0.0)]
    for chave in ("I0_Acm", "I1_Acm", "I2_Acm"):
        a, b = p[chave], float(ref[chave])
        assert abs(a - b) <= 0.05 * max(abs(b), 1e-12), \
            f"{chave}: reexec {a:.6e} != CSV {b:.6e} (fora de 5%)"
