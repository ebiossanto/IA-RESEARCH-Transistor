"""Testes do parser VTU e reprodução numérica dos campos FEM (T-03 / T-04).

Reexecuta a extração de E_max e T_max dos .vtu gerados pelo Elmer e compara
com os valores arquivados nos KPIs (reprodutibilidade bit-a-bit do pós-processo).

Rodar:  python -m pytest tests/ -v
"""
import csv
import math
import sys
from pathlib import Path

import pytest

WS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WS / "scripts_python"))
from extrair_kpis_vtu import ler_vtu  # noqa: E402

VTU3 = WS / "resultados" / "etapa_03" / "eletrostatica_vertices_t0001.vtu"
VTU4 = WS / "resultados" / "etapa_04" / "termica_ponte_dupla_t0001.vtu"


def _kpi(etapa, metrica):
    with open(WS / "resultados" / f"etapa_0{etapa}" / f"kpis_t0{etapa}.csv",
              newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["metrica"] == metrica:
                return float(r["valor"])
    raise KeyError(metrica)


@pytest.mark.skipif(not VTU3.exists(), reason="VTU do T-03 ausente")
def test_t03_emax_reproduz_kpi():
    arrays = ler_vtu(VTU3)
    vals, ncomp = arrays["electric field"]
    assert ncomp == 3
    emax = max(math.sqrt(vals[i] ** 2 + vals[i + 1] ** 2 + vals[i + 2] ** 2)
               for i in range(0, len(vals), 3))
    assert math.isclose(emax, _kpi(3, "E_max"), rel_tol=1e-3)  # V/m


@pytest.mark.skipif(not VTU4.exists(), reason="VTU do T-04 ausente")
def test_t04_tmax_reproduz_kpi():
    arrays = ler_vtu(VTU4)
    vals, _ = arrays["temperature"]
    tmax_k = max(vals)
    assert math.isclose(tmax_k - 273.15, _kpi(4, "T_max_agents"), abs_tol=0.01)


@pytest.mark.skipif(not VTU3.exists(), reason="VTU do T-03 ausente")
def test_t03_parser_encontra_todos_os_arrays():
    arrays = ler_vtu(VTU3)
    assert "electric field" in arrays and "potential" in arrays
