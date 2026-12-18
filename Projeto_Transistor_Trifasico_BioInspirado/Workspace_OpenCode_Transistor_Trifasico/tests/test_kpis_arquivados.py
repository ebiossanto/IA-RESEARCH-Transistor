"""Validação dos KPIs arquivados contra os critérios de AGENTS.md e do roteiro.

Estes testes NÃO re-executam as simulações (ver test_reproducao.py para
integração); eles garantem que o ESTADO REAL registrado nos CSVs continua
conforme os critérios declarados.

Rodar:  python -m pytest tests/ -v
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "resultados"


def _ler_csv(relativo):
    with open(BASE / relativo, newline="", encoding="utf-8") as f:
        return {r["metrica"]: r for r in csv.DictReader(f)}


def test_t01_thd_abaixo_do_criterio():
    r = _ler_csv("etapa_01/kpis_t01.csv")
    assert float(r["THD_fase_A"]["valor"]) < 2.0  # AGENTS.md (<2%)


def test_t02_reducao_psw_e_thd():
    with open(BASE / "etapa_02/otimizacao_assimetria.csv", newline="") as f:
        row = next(csv.DictReader(f))
    assert float(row["reducao_pct"]) >= 75.0  # roteiro T-02
    assert float(row["thd_pct"]) < 2.0
    assert row["kpi_reducao"] == "PASS" and row["kpi_thd"] == "PASS"


def test_t03_campo_maximo_abaixo_da_limite_hfo2():
    r = _ler_csv("etapa_03/kpis_t03.csv")
    # ATENÇÃO: este valor é de geometria 2D em escala µm (sem óxido de 50 nm).
    # Ver NEXT_STEPS.md — limitação conhecida do T-03.
    assert float(r["E_max"]["valor"]) <= 3.5  # MV/cm


def test_t04_temperatura_maxima():
    r = _ler_csv("etapa_04/kpis_t04.csv")
    assert float(r["T_max_agents"]["valor"]) < 150.0  # °C (AGENTS.md)


def test_t05_regeneracao_positiva():
    r = _ler_csv("etapa_05/kpis_t05.csv")
    assert float(r["delta_V_regen"]["valor"]) > 0.0


def test_todos_os_kpis_estao_presentes():
    """Cobertura: as 5 etapas do roteiro têm CSV de KPI registrados."""
    for etapa in range(1, 6):
        assert (BASE / f"etapa_0{etapa}" / f"kpis_t0{etapa}.csv").exists()
