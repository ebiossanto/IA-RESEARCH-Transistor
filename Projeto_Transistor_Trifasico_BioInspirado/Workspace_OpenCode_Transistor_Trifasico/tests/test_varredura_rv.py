"""Etapa II-B — validação dos CSVs da varredura de r_v (Gmsh/Elmer FEM).

NÃO re-executa a cadeia de malha/solver (cara); valida o ESTADO REAL
gravado: K_e = E_max/E_face por r_v e o limiar do critério K_e <= 1.45.

Rodar:  python -m pytest tests/ -v
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "resultados" / "etapa_06"


def _ler(nome):
    with open(BASE / nome, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_csv_varredura_principal_existe():
    """A varredura r_v ∈ {5,15,30,50} µm foi executada e gravada."""
    linhas = _ler("varredura_rv_ke.csv")
    assert [float(r["r_v_um"]) for r in linhas] == [5.0, 15.0, 30.0, 50.0]


def test_campos_fisicamente_consistentes():
    """E_max ≥ E_face > 0 em todos os pontos (K_e ≥ 1 por construção)."""
    for nome in ("varredura_rv_ke.csv", "varredura_rv_ke_refino.csv"):
        for r in _ler(nome):
            e_max = float(r["E_max_Vm"])
            e_face = float(r["E_face_Vm"])
            ke = float(r["K_e"])
            assert e_face > 0.0, f"{nome}: E_face <= 0"
            assert e_max > 0.0, f"{nome}: E_max <= 0"
            assert abs(ke - e_max / e_face) < 1e-3, \
                f"{nome}: K_e incoerente com E_max/E_face"


def test_campo_maximo_abaixo_da_ruptura_hfo2():
    """Critério AGENTS.md §3.1: E_max ≤ 3,5 MV/cm (HfO2) em todos os r_v."""
    for nome in ("varredura_rv_ke.csv", "varredura_rv_ke_refino.csv"):
        for r in _ler(nome):
            assert float(r["E_max_MVcm"]) <= 3.5, \
                f"{nome}: r_v={r['r_v_um']} excede ruptura HfO2"


def test_limiar_rv_para_ke_145():
    """O resultado NEGATIVO fica registrado: r_v=5,15,30 µm NÃO atingem
    K_e ≤ 1,45; apenas r_v ≥ 45 µm passam (limiar ~41 µm, ver refino)."""
    principal = {float(r["r_v_um"]): r for r in _ler("varredura_rv_ke.csv")}
    for rv in (5.0, 15.0, 30.0):
        assert float(principal[rv]["K_e"]) > 1.45, \
            f"r_v={rv} passa inesperadamente — revisar extração"
    assert float(principal[50.0]["K_e"]) <= 1.45, \
        "r_v=50 µm deveria atingir K_e ≤ 1,45"
    refino = {float(r["r_v_um"]): r for r in _ler("varredura_rv_ke_refino.csv")}
    assert float(refino[40.0]["K_e"]) > 1.45
    assert float(refino[45.0]["K_e"]) <= 1.45
