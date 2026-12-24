"""Testes da Etapa pos-plano G0 — gate de erro de distribuicao < 5%.

Valida a varredura parametrica (resultados/etapa_17) e a coerencia do
gate G0 com o metodo identico da Etapa III-b.

Requer antes:
  python scripts_python/etapa_g0_distribuicao.py    (resultados/etapa_17)
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "resultados" / "etapa_17"
VAR = OUT / "varredura_g0.csv"
PONTOS = OUT / "pontos_g0.csv"
KPIS = OUT / "kpis_g0.csv"
FIG = OUT / "erro_g0.png"

N_CONFIGS = 6          # a_nd1e14, a_tox5, a_L05 + 3 combinacoes
N_PONTOS = 9           # grade 3x3
G0_ALVO = 5.0          # % (gate G0 / sec. 9 do plano)
BASE_ERRO = 31.101     # III-b (cross-check do metodo identico)


def _ler(caminho):
    assert caminho.exists(), (
        f"{caminho.name} ausente — rode etapa_g0_distribuicao.py")
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def test_varredura_completa_e_saudavel():
    """6 configs Fase A + linha de base III-b; todas OK, dentro do plano."""
    rows = _ler(VAR)
    a = [r for r in rows if r["nome"].startswith("a_")]
    assert len(a) == N_CONFIGS, [r["nome"] for r in a]
    assert any(r["nome"] == "base_IIIb" for r in rows)
    for r in a:
        assert r["status"] == "OK", (r["nome"], r["status"])
        assert float(r["cons_max"]) < 1e-9, r
        assert float(r["gm_max_Scm"]) > 0.0, r
        # faixas do plano (p. 9)
        assert 1e14 <= float(r["ND_cm3"]) <= 1e17, r
        assert 5.0 <= float(r["t_ox_nm"]) <= 50.0, r
        assert 0.2 <= float(r["L_um"]) <= 2.0, r
        # fracao em (0,0) saneada
        s = sum(float(r[f"f{k}_00"]) for k in range(3))
        assert abs(s - 1.0) < 1e-5, r


def test_baseline_identico_iiib():
    """Linha de base reproduz o KPI da Etapa III-b (mesmo metodo)."""
    rows = _ler(VAR)
    base = next(r for r in rows if r["nome"] == "base_IIIb")
    assert abs(float(base["erro_max_pct"]) - BASE_ERRO) < 0.01, base
    # piso em (0,0): max|f - 1/3| calculado das proprias fracoes
    f = [float(base[f"f{k}_00"]) for k in range(3)]
    assert abs(float(base["erro_00_pct"])
               - max(abs(x - 1 / 3) for x in f) * 100) < 0.01


def test_pontos_detalhados_consistentes():
    """9 pontos por config; fracoes somam 1; erro_pct = max|frac-ref|."""
    rows = _ler(PONTOS)
    configs = {r["config"] for r in rows}
    assert len(configs) == N_CONFIGS, configs
    for r in rows:
        fr = [float(r[f"frac{k}"]) for k in range(3)]
        rf = [float(r[f"ref{k}"]) for k in range(3)]
        assert abs(sum(fr) - 1.0) < 1e-5, r
        assert abs(sum(rf) - 1.0) < 1e-4, r
        recalculo = max(abs(a - b) for a, b in zip(fr, rf)) * 100.0
        assert abs(recalculo - float(r["erro_pct"])) < 0.05, r
    por_cfg = {}
    for r in rows:
        por_cfg.setdefault(r["config"], []).append(r)
    for cfg, linhas in por_cfg.items():
        assert len(linhas) == N_PONTOS, (cfg, len(linhas))


def test_kpis_gate_g0_coerentes():
    """Estado do gate G0 (PASS<=>erro<5) e fase B coerentes com os dados."""
    k = _ler(KPIS)
    var = _ler(VAR)
    a = [r for r in var if r["nome"].startswith("a_")
         and r["status"] == "OK"]
    assert a, "sem configs OK na varredura"
    melhor = min(float(r["erro_max_pct"]) for r in a)

    gate = _kpi(k, "gate_g0_erro_distribuicao_lt_5pct")
    valor = float(gate["valor"].split()[0])
    assert abs(valor - melhor) < 0.01, (valor, melhor)
    esperado = "PASS" if valor < G0_ALVO else "FAIL"
    assert gate["status"] == esperado, (gate["status"], esperado)

    fase = _kpi(k, "fase_B_geometria_necessaria")
    assert fase["valor"] == ("NAO" if valor < G0_ALVO else "SIM")

    piso = _kpi(k, "erro_distribuicao_piso_00_min_pct")
    pmin = min(float(r["erro_00_pct"]) for r in a)
    assert abs(float(piso["valor"]) - pmin) < 0.01
    assert piso["status"] == ("PASS" if pmin < G0_ALVO else "FAIL")

    assert _kpi(k, "configs_executadas")["valor"] == f"{N_CONFIGS}/{N_CONFIGS}"
    # honestidade: todo FAIL novo desta etapa e sobre distribuicao
    for r in k:
        if r["status"] == "FAIL":
            assert "distribuicao" in r["kpi"] or "softmax" in r["kpi"], r


def test_figura_gerada():
    """Figura de erro por config > 10 kB."""
    assert FIG.exists() and FIG.stat().st_size > 10_000, FIG
