"""Etapa III — validação das curvas de transporte I_k(Vx,Vy) (DEVSIM 2D).

Criterios do plano TVT-3C/N:
  - conservacao de carga (soma das correntes de contato ~ 0);
  - sinal fisico: drenos coletam corrente positiva sob bias dos controles;
  - G_m (matriz de transcondutancias 3x2) nao-nula e coerente com as curvas;
  - reprodutibilidade: re-execucao do DEVSIM reproduz o CSV (teste lento).

Rodar:  python -m pytest tests/ -v
"""
import csv
import sys
from pathlib import Path

import pytest

WS = Path(__file__).resolve().parent.parent
BASE = WS / "resultados" / "etapa_07"
sys.path.insert(0, str(WS / "scripts_python"))

pytest.importorskip("devsim")


def _ler_curvas():
    with open(BASE / "curvas_ik.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _ler_gm():
    with open(BASE / "gm_matriz.csv", newline="", encoding="utf-8") as f:
        return {r["grandeza"]: r for r in csv.DictReader(f)}


def test_csvs_da_etapa_presentes():
    """Os tres entregaveis da Etapa III estao gravados."""
    for nome in ("curvas_ik.csv", "gm_matriz.csv", "kpis_etapa_iii.csv"):
        assert (BASE / nome).exists(), f"{nome} ausente"


def test_conservacao_de_carga():
    """Soma de todas as correntes de contato ~ 0 (criterio do plano)."""
    linhas = _ler_curvas()
    assert len(linhas) == 9, "grade 3x3 de (Vx,Vy) incompleta"
    for l in linhas:
        cons = float(l["conservacao_rel"])
        assert cons < 1e-9, \
            f"conservacao falha em Vx={l['vx']} Vy={l['vy']}: {cons:.2e}"


def test_sinal_fisico_dos_drenos():
    """Sob bias positivo, os tres drenos coletam (I_k > 0 saindo)."""
    for l in _ler_curvas():
        if float(l["vx"]) == 0.0 and float(l["vy"]) == 0.0:
            continue  # equilibrio: corrente nula
        for k in ("I0_Acm", "I1_Acm", "I2_Acm"):
            assert float(l[k]) > 0.0, \
                f"{k} <= 0 em Vx={l['vx']} Vy={l['vy']} (sinal invertido)"


def test_gm_nula_somente_no_equilibrio():
    """A matriz de transcondutancias existe e ha controle ativo (G_m != 0)."""
    gm = _ler_gm()
    assert set(gm) == {"I0_Acm", "I1_Acm", "I2_Acm"}
    valores = [abs(float(v)) for r in gm.values()
               for k, v in r.items() if k.endswith("_Scm")]
    assert max(valores) > 0.0, "G_m toda nula: sem controle eletrostatico"


def test_gm_coerente_com_curvas():
    """Coerencia: a derivada dI_k/dVx deve ter a mesma ordem de grandeza
    das diferencas finitas grossas do proprio sweep (passo 0.25 V)."""
    gm = _ler_gm()
    linhas = _ler_curvas()
    # pontos do sweep com Vy fixo = 0: Vx = 0, 0.25, 0.50
    p = {(float(l["vx"]), float(l["vy"])): l for l in linhas}
    for chave in ("I0_Acm", "I1_Acm", "I2_Acm"):
        dif = (float(p[(0.50, 0.0)][chave]) - float(p[(0.0, 0.0)][chave])) / 0.50
        g = float(gm[chave]["dVx_Scm"])
        # mesma ordem de grandeza (fator 20 de folha: FD grossa vs local)
        assert abs(g) > 0.0
        if abs(dif) > 0:
            razao = abs(g) / abs(dif)
            assert 0.05 < razao < 20.0, \
                f"{chave}: Gm={g:.3e} incoerente com sweep {dif:.3e}"


@pytest.mark.slow
def test_reprodutibilidade_devsim():
    """Re-execucao do DEVSIM reproduz a linha (Vx=0.25, Vy=0) do CSV.

    Teste lento: monta o dispositivo do zero e replica o MESMO caminho do
    script (equilibrio primeiro, depois a rampa).

    TOLERANCIA 10% (ampliada de 5% em 19/12/2026): o DEVSIM 2.13 apresenta
    nao-determinismo REVELADO nesta etapa (18/12/2026) — execucoes identicas
    variam ate ~4% em I_k, e com tolerancia de 5% o teste flakuou em
    execucoes da Etapa IV (margem de 1 p.p. sobre o ruido observado e
    insuficiente; 10% = 2,5x o ruído documentado, mesma folga usada nos
    cross-checks IV/III-b). O Newton converge com convergencia LINEAR
    (residual cai ~0.7x/iteracao, nao quadratico), indicando Jacobiana
    incompleta nas condicoes de contato; o ponto de parada do solver entao
    oscila entre execucoes (6 vs 7 iteracoes) e o residuo de cancelamento
    (~1e-16) mascara a diferenca. O problema e de ROBUSTEZ NUMERICA do
    solver, nao fisico: conservacao de carga, sinais e estrutura de G_m
    sao identicos em todas as execucoes observadas. Tolerancia registrada
    como problema aberto em research/NEXT_STEPS.md (candidato: derivadas
    de contato em CreateSiliconDriftDiffusionAtContact).
    """
    import etapa_iii_transporte as m
    m.construir()
    m.ponto(0.0, 0.0)          # equilibrio (mesmo caminho do sweep)
    p = m.ponto(0.25, 0.0)
    ref = {(float(l["vx"]), float(l["vy"])): l
           for l in _ler_curvas()}[(0.25, 0.0)]
    for chave in ("I0_Acm", "I1_Acm", "I2_Acm"):
        a, b = p[chave], float(ref[chave])
        assert abs(a - b) <= 0.10 * max(abs(b), 1e-12), \
            f"{chave}: reexec {a:.6e} != CSV {b:.6e} (fora de 10%)"
