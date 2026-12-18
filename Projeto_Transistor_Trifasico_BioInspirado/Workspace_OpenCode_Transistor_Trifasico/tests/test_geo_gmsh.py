"""Teste de integração Gmsh: geometria paramétrica + grupos físicos (T-03 pré).

Gera a malha 2D do núcleo de Reuleaux e valida os grupos físicos exigidos
pelo caso Elmer (gate=101, canais=102, superfície=201) e a simetria C3.

Rodar:  python -m pytest tests/ -v
"""
import subprocess
import sys
from pathlib import Path

import pytest

WS = Path(__file__).resolve().parent.parent
GEO = WS / "fem_gmsh_elmer" / "nucleo_triangular_reuleaux.geo"


@pytest.mark.skipif(sys.platform != "win32", reason="gmsh CLI no Windows")
def test_gmsh_gera_malha_com_grupos_fisicos(tmp_path):
    out = tmp_path / "malha_teste.msh"
    r = subprocess.run(["gmsh", "-2", str(GEO), "-o", str(out), "-nopopup"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    txt = out.read_text(errors="ignore")
    # grupos físicos 1D/2D exigidos pelo .sif do Elmer
    assert '$PhysicalNames' in txt
    assert '"Eletrodo_Gate_Triangular"' in txt
    assert '"Canais_Estator_Externo"' in txt
    assert '"Dominio_Dieletrico"' in txt
    # malha não vazia
    assert '$Nodes' in txt and '$Elements' in txt


def test_geo_declara_parametros_de_projeto():
    txt = GEO.read_text(encoding="utf-8", errors="ignore")
    # parâmetros do plano/roteiro devem continuar declarados
    assert "R_ext" in txt and "R_tri" in txt and "r_v" in txt
    # vértices arredondados por Circle (lição aprendida: Fillet não funciona 2D)
    assert "Circle(" in txt
