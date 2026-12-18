"""Etapa II-A — validação da pilha metal/HfO2/Si (DEVSIM 1D) contra analítica.

Re-executa a resolução de Poisson e exige erro < 5% em:
  A1: E_ox do capacitor série (HfO2 50 nm + Si);
  A2: E_ox, psi_s e W da depleção (Si n, ND=1e17, V_gate=-1 V).

Rodar:  python -m pytest tests/ -v
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts_python"))

pytest.importorskip("devsim")

import etapa_ii_devsim_pilha as m  # noqa: E402


def _erros(num, ana):
    out = {}
    for k in ana:
        if ana[k] is None:
            continue
        out[k] = abs(num[k] - ana[k]) / abs(ana[k]) * 100.0
    return out


@pytest.fixture(scope="module")
def resultados():
    return {c: m.resolver(c) for c in ("A1", "A2")}


def test_a1_campo_oxido_erro_menor_5pct(resultados):
    """Caso A1 (rho=0): dois dieletricos em serie, E_ox exato."""
    errs = _erros(resultados["A1"], m.referencia("A1"))
    assert errs["E_ox"] < 5.0, f"E_ox A1 erro {errs['E_ox']:.4f}% >= 5%"


def test_a2_campo_oxido_erro_menor_5pct(resultados):
    """A2: campo no óxido na depleção vs. quadrática clássica."""
    errs = _erros(resultados["A2"], m.referencia("A2"))
    assert errs["E_ox"] < 5.0, f"E_ox A2 erro {errs['E_ox']:.4f}% >= 5%"


def test_a2_potencial_superficie_erro_menor_5pct(resultados):
    """A2: potencial na interface Si/óxido (sinal negativo = depleção em Si n)."""
    errs = _erros(resultados["A2"], m.referencia("A2"))
    assert resultados["A2"]["psi_s"] < 0.0, "depleção em Si n exige psi_s < 0"
    assert errs["psi_s"] < 5.0, f"psi_s erro {errs['psi_s']:.4f}% >= 5%"


def test_a2_largura_depletacao_erro_menor_5pct(resultados):
    """A2: largura de depleção W (relação clássica a partir de psi_s)."""
    errs = _erros(resultados["A2"], m.referencia("A2"))
    assert errs["W"] < 5.0, f"W erro {errs['W']:.4f}% >= 5%"


def test_csv_da_etapa_registrado():
    """O CSV de resultados da Etapa II-A existe e registra KPI PASS."""
    import csv
    caminho = Path(__file__).resolve().parent.parent / \
        "resultados" / "etapa_06" / "devsim_pilha_1d.csv"
    assert caminho.exists(), "CSV da Etapa II-A não gravado"
    with open(caminho, newline="", encoding="utf-8") as f:
        linhas = {r["caso"]: r for r in csv.DictReader(f)}
    assert set(linhas) == {"A1", "A2"}
    assert float(linhas["A1"]["erro_E_ox_pct"]) < 5.0
    assert float(linhas["A2"]["erro_E_ox_pct"]) < 5.0
    assert float(linhas["A2"]["erro_psi_s_pct"]) < 5.0
    assert float(linhas["A2"]["erro_W_pct"]) < 5.0
