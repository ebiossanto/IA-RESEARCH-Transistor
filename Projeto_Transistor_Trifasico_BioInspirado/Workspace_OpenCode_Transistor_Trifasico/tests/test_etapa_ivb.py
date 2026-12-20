"""Testes da Etapa IV-b — KPI de rigidez dielétrica (AGENTS.md §3.1).

Cobrem o item pendente do §4.4 do NEXT_STEPS: campo E_max medido nas 13
configurações da varredura da Etapa IV, em todos os pontos da grade
I_k(Vx,Vy), com E = -grad(φ) exato por elemento triangular.

Requer `python scripts_python/etapa_ivb_campo.py` executado antes
(gera resultados/etapa_10/*.csv).
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "resultados" / "etapa_10"
CAMPO = OUT / "campo_max.csv"
KPIS = OUT / "kpis_etapa_ivb.csv"

N_CFG = 13
N_GRADE = 9
E_HFO2_KPI = 3.5       # MV/cm


def _ler(caminho):
    assert caminho.exists(), f"{caminho.name} ausente — rode etapa_ivb_campo.py"
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def test_cobertura_completa_13x9():
    """13 configurações × 9 pontos da grade, sem lacunas."""
    rows = _ler(CAMPO)
    assert len(rows) == N_CFG * N_GRADE, f"{len(rows)} linhas"
    nomes = {r["nome"] for r in rows}
    assert len(nomes) == N_CFG, f"{len(nomes)} configs"
    for nome in nomes:
        pts = [r for r in rows if r["nome"] == nome]
        assert len(pts) == N_GRADE, f"{nome}: {len(pts)} pontos"
    erros = [r["nome"] for r in rows if r["ox_kpi"] == "ERRO"]
    assert not erros, f"configs com falha: {sorted(set(erros))}"


def test_kpi_oxido_dentro_do_limite():
    """E_max no HfO2 <= 3,5 MV/cm em TODOS os pontos (AGENTS.md §3.1)."""
    rows = _ler(CAMPO)
    for r in rows:
        e_ox = float(r["E_ox_max_MVcm"])
        assert e_ox > 0.0, f"{r['nome']}: E_ox nulo"
        assert e_ox <= E_HFO2_KPI, (
            f"{r['nome']} ({r['vx']},{r['vy']}): E_ox={e_ox:.3f} MV/cm "
            f"> 3,5")
        assert r["ox_kpi"] == "PASS", r["nome"]


def test_kpis_resumo_pass():
    """kpis_etapa_ivb.csv: rigidez dieletrica PASS; campos de Si em INFO."""
    kpis = _ler(KPIS)
    assert _kpi(kpis, "configs_com_campo")["status"] == "PASS"
    assert _kpi(kpis, "pontos_por_config")["status"] == "PASS"
    assert _kpi(kpis, "E_ox_max_MVcm")["status"] == "PASS"
    assert _kpi(kpis, "pontos_ox_FAIL")["status"] == "PASS"
    e_ox = float(_kpi(kpis, "E_ox_max_MVcm")["valor"])
    assert e_ox <= E_HFO2_KPI
    # campos em Si sao INFO (sem KPI de ruptura no AGENTS para Si)
    assert _kpi(kpis, "E_si_max_MVcm")["status"] == "INFO"
    assert _kpi(kpis, "E_si_vertice_MVcm")["status"] in ("PASS", "INFO")


def test_campos_fisicamente_plausiveis():
    """E_si > 0, E_ox > 0 e E_vert <= E_si (zona contida no global)."""
    rows = _ler(CAMPO)
    for r in rows:
        e_si = float(r["E_si_max_MVcm"])
        e_vt = float(r["E_si_vert_MVcm"])
        assert e_si > 0.0, r["nome"]
        assert e_vt > 0.0, r["nome"]
        assert e_vt <= e_si * 1.0001, (
            f"{r['nome']}: E_vert={e_vt:.4f} > E_si={e_si:.4f}")


def test_tox_fino_aumenta_campo_oxido():
    """Física: mesmo bias, óxido mais fino => campo maior no óxido
    (comparação tox5 vs base no pior ponto da grade)."""
    rows = _ler(CAMPO)

    def e_ox_max(nome):
        return max(float(r["E_ox_max_MVcm"]) for r in rows
                   if r["nome"] == nome)

    assert e_ox_max("tox5") > e_ox_max("base"), (
        f"tox5={e_ox_max('tox5'):.4f} <= base={e_ox_max('base'):.4f}")
