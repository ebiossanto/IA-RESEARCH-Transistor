"""Testes da pos-plano G0 Fase B — geometria fonte-central + 3 portoes.

Valida resultados/etapa_18: grade 3x3, coerencia do gate G0 (FECHADO na
config final: erro 3,380% < 5%), eliminacao do piso estrutural em (0,0)
e a fiação dos portoes g_j = -0,3*v_j-1 (drive do dreno k =
g_{k-1} + g_k = 0,3*v_k; ganho absorvido por beta, spec sec. 6).

Requer antes:
  python scripts_python/etapa_g0b_geometria.py            (base)
  python scripts_python/etapa_g0b_geometria.py --variante <tag>  (opcional)
"""
import csv
import math
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "resultados" / "etapa_18"
PONTOS = OUT / "pontos_g0b.csv"
KPIS = OUT / "kpis_g0b.csv"
FIG = OUT / "g0b_erro.png"

N_PONTOS = 9
G0_ALVO = 5.0          # % (gate G0 / sec. 9 do plano)
BASE_ERRO = 31.101     # III-b (piso estrutural da geometria antiga)
FIO_A, FIO_B = 0.0, -0.3   # fiacao final: g_j = A*v_j + B*v_j-1 (ganho 0,3)
ALPHA = (0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0)


def _ler(caminho):
    assert caminho.exists(), (
        f"{caminho.name} ausente — rode etapa_g0b_geometria.py")
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def test_grade_3x3_completa_e_saudavel():
    """9 pontos na ordem de continuacao; I_k > 0; conservacao < 1e-9."""
    rows = _ler(PONTOS)
    assert len(rows) == N_PONTOS, len(rows)
    esperado = [(0.00, 0.00), (0.25, 0.00), (0.50, 0.00),
                (0.50, 0.25), (0.50, 0.50), (0.25, 0.50),
                (0.00, 0.50), (0.00, 0.25), (0.25, 0.25)]
    for r, (vx, vy) in zip(rows, esperado):
        assert abs(float(r["vx"]) - vx) < 1e-9, r
        assert abs(float(r["vy"]) - vy) < 1e-9, r
        assert all(float(r[f"I{k}_Acm"]) > 0.0 for k in range(3)), r
        assert float(r["conservacao_rel"]) < 1e-9, r


def test_fracoes_e_erro_recalculados():
    """fracoes somam 1; refs somam 1; erro_pct = max|frac - ref|."""
    for r in _ler(PONTOS):
        fr = [float(r[f"frac{k}"]) for k in range(3)]
        rf = [float(r[f"ref{k}"]) for k in range(3)]
        assert abs(sum(fr) - 1.0) < 1e-5, r
        assert abs(sum(rf) - 1.0) < 1e-4, r
        recalculo = max(abs(a - b) for a, b in zip(fr, rf)) * 100.0
        assert abs(recalculo - float(r["erro_pct"])) < 0.05, r


def test_kpis_gate_g0_coerentes():
    """G0 FECHADO na config final (PASS <=> max erro < 5%); honestidade."""
    k = _ler(KPIS)
    linhas = _ler(PONTOS)
    erros = [float(r["erro_pct"]) for r in linhas]
    max_erro = max(erros)

    gate = _kpi(k, "gate_g0_erro_distribuicao_lt_5pct")
    valor = float(gate["valor"])
    assert abs(valor - max_erro) < 0.01, (valor, max_erro)
    assert valor < G0_ALVO, valor            # Fase B fecha G0
    assert gate["status"] == "PASS", gate

    piso = _kpi(k, "erro_distribuicao_piso_00_pct")
    e00 = max(abs(float(linhas[0][f"frac{k}"]) - 1 / 3)
              for k in range(3)) * 100
    assert abs(float(piso["valor"]) - e00) < 0.01, piso
    assert piso["status"] == ("PASS" if e00 < G0_ALVO else "FAIL"), piso

    # honestidade: todo FAIL desta etapa e sobre distribuicao/softmax
    for r in k:
        if r["status"] == "FAIL":
            assert "distribuicao" in r["kpi"] or "softmax" in r["kpi"], r


def test_piso_c3_eliminado():
    """Fase B elimina o piso estrutural: (0,0) < 5% (base III-b = 31,1%)."""
    linhas = _ler(PONTOS)
    fr = [float(linhas[0][f"frac{k}"]) for k in range(3)]
    erro_00 = max(abs(x - 1 / 3) for x in fr) * 100
    assert erro_00 < G0_ALVO, (erro_00, BASE_ERRO)
    # simetria C3 por construcao: as 3 fracoes quase iguais
    assert max(fr) - min(fr) < 0.05, fr


def test_fiacao_g_linear_consistente():
    """g_j = A*v_j + B*v_j-1 (final: A=0, B=-0,3) e s_k = g_{k-1}+g_k."""
    for r in _ler(PONTOS):
        vx, vy = float(r["vx"]), float(r["vy"])
        v = [vx * math.cos(a) + vy * math.sin(a) for a in ALPHA]
        g = [float(r[f"g{j}_V"]) for j in range(3)]
        for j in range(3):
            esp = FIO_A * v[j] + FIO_B * v[(j + 2) % 3]
            assert abs(g[j] - esp) < 1e-9, (r["vx"], r["vy"], j, g[j], esp)
        for k in range(3):
            s_k = g[(k + 2) % 3] + g[k]        # dreno k flanqueado por k-1,k
            # s_k = -A*v_{k+1} - B*v_k (usa soma(v)=0); com A=0: 0,3*v_k
            esp_s = -FIO_A * v[(k + 1) % 3] - FIO_B * v[k]
            assert abs(s_k - esp_s) < 1e-9, (r["vx"], r["vy"], k, s_k, esp_s)
    # KPI de proveniência coerente com a fiação medida
    fi = _kpi(_ler(KPIS), "fiacao_gj_linear")
    assert f"{FIO_B:g}" in fi["valor"], fi


def test_figura_gerada():
    """Figura de erro por ponto > 10 kB."""
    assert FIG.exists() and FIG.stat().st_size > 10_000, FIG
