"""Testes da Etapa IV-c — convergência de malha no canto do dreno (L02).

Fecha a pendência (d) do §4 do NEXT_STEPS: o campo E_si = 1,27 MV/cm
encontrado na IV-b no canto do dreno de L=0,2 µm é singularidade de malha
(H1) ou campo físico convergente (H2)?

Requer `python scripts_python/etapa_ivc_convergencia.py` executado antes
(gera resultados/etapa_11/*.csv).
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "resultados" / "etapa_11"
CAMPO = OUT / "convergencia_campo.csv"
KPIS = OUT / "kpis_etapa_ivc.csv"

N_NIVEIS = 4          # 4 definidos, >= 3 exigidos (f=1/8: OOM documentado)
N_MIN_OK = 3
E_HFO2_KPI = 3.5      # MV/cm


def _ler(caminho):
    assert caminho.exists(), f"{caminho.name} ausente — rode etapa_ivc_convergencia.py"
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def _ok_rows():
    rows = [r for r in _ler(CAMPO) if r["status"] == "OK"]
    rows.sort(key=lambda r: -float(r["fator"]))   # f=1 -> 1/8
    return rows


def test_cobertura_niveis():
    """4 níveis definidos, >= 3 executados com OK; erro documentado, não silencioso."""
    todas = _ler(CAMPO)
    nomes = {r["nome"] for r in todas}
    assert len(nomes) == N_NIVEIS, f"{sorted(nomes)}"
    ok = _ok_rows()
    assert len(ok) >= N_MIN_OK, f"apenas {len(ok)} níveis OK"
    erros = [r for r in todas if r["status"] == "ERRO"]
    # qualquer ERRO precisa ser o nível esperado (f=1/8) e sem dado parcial
    for r in erros:
        assert r["nome"] == "L02_f0125", r["nome"]
        assert r["E_si_max_MVcm"] == "", "ERRO não pode ter resultado"


def test_kpi_oxido_dentro_do_limite():
    """E_max no HfO2 <= 3,5 MV/cm em todos os níveis (AGENTS.md §3.1)."""
    for r in _ok_rows():
        e_ox = float(r["E_ox_max_MVcm"])
        assert e_ox > 0.0, r["nome"]
        assert e_ox <= E_HFO2_KPI, f"{r['nome']}: E_ox={e_ox:.3f} > 3,5"


def test_campo_si_cresce_com_refinamento():
    """Classificação H1: E_si_max cresce a cada refinamento (monótono)
    com razão próxima do dobro (E ~ h^-1 típico de singularidade de canto)."""
    ok = _ok_rows()
    valores = [float(r["E_si_max_MVcm"]) for r in ok]
    for a, b, nome in zip(valores, valores[1:], [r["nome"] for r in ok][1:]):
        assert b > a, f"{nome}: E caiu com refinamento ({a:.3f} -> {b:.3f})"
    # ao menos a última razão > +50% (dobro exato = +100%)
    ult = (valores[-1] - valores[-2]) / valores[-2] * 100.0
    assert ult > 50.0, f"última razão {ult:+.1f}% não indica singularidade"


def test_kpis_resumo():
    """kpis_etapa_ivc.csv: níveis PASS (>=3), óxido PASS, classificação INFO."""
    kpis = _ler(KPIS)
    assert _kpi(kpis, "niveis_executados")["status"] == "PASS"
    assert _kpi(kpis, "E_ox_max_MVcm")["status"] == "PASS"
    e_ox = float(_kpi(kpis, "E_ox_max_MVcm")["valor"])
    assert e_ox <= E_HFO2_KPI
    classif = _kpi(kpis, "classificacao_canto_dreno")
    assert classif["status"] == "INFO"
    assert classif["valor"] in ("SINGULARIDADE", "CONVERGIU", "INDETERMINADO")
    # KPI geral não pode estar FAIL
    for k in kpis:
        assert k["status"] in ("PASS", "INFO"), f"{k['kpi']}: {k['status']}"


def test_oxido_pior_caso_mais_fino():
    """Física: malha mais fina mede E_ox >= E_ox da malha grossa
    (mesmo efeito de resolução de canto; a margem do KPI é na mais fina)."""
    ok = _ok_rows()
    e_ox = [float(r["E_ox_max_MVcm"]) for r in ok]
    assert e_ox[-1] >= e_ox[0], f"{e_ox[0]:.4f} -> {e_ox[-1]:.4f}"
