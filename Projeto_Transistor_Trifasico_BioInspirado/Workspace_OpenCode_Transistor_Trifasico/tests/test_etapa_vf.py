"""Testes da Etapa V final — relatório comparativo, curvas e análise.

Fecha os entregáveis restantes da Etapa V (plano p.10): relatório
comparativo, curvas de desempenho e análise de vantagens/limitações.

Requer antes:
  python scripts_python/etapa_vf_relatorio.py   (docs/ + resultados/etapa_15)
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "resultados" / "etapa_15"
REL = BASE / "docs" / "relatorio_comparativo_etapa_v.md"
FIG_EN = OUT / "curva_energia_tau.png"
FIG_MET = OUT / "curvas_desempenho.png"
CSV_EN = OUT / "curva_energia_tau.csv"
CSV_ER = OUT / "curva_erro_distribuicao.csv"
KPIS = OUT / "kpis_etapa_vf.csv"
KPIS_VB = BASE / "resultados" / "etapa_13" / "kpis_etapa_vb.csv"
CMP = BASE / "resultados" / "etapa_13" / "comparacao_tvt_cmose.csv"

BE_NS = 0.913          # KPI break-even (V-b)
TAU_OP_PS = 35.5       # atraso conservador (V-c)
E_TVT_1NS_FJ = 7.018   # ancora V-b (tau = 1 ns)
E_CMOS_1NS_FJ = 6.437  # ancora V-b (tau = 1 ns)


def _ler(caminho):
    assert caminho.exists(), (
        f"{caminho.name} ausente — rode etapa_vf_relatorio.py")
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def _interp(x, xs, ys):
    """Interpolação linear (o grid do CSV é log, passo ~2,3%)."""
    i = next(k for k in range(1, len(xs)) if xs[k] >= x)
    x0, x1, y0, y1 = xs[i - 1], xs[i], ys[i - 1], ys[i]
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


def test_relatorio_completo_com_secoes():
    """Relatório > 3 kB com as 9 seções, incl. vantagens e limitações."""
    assert REL.exists(), REL
    txt = REL.read_text(encoding="utf-8")
    assert len(txt) > 3000
    for sec in ("## 1. Entregáveis", "## 2. Referência CMOS",
                "## 3. Dispositivo TVT", "## 4. Comparação quantitativa",
                "## 5. Curvas de desempenho", "## 6. Determinação",
                "## 7. Vantagens quantitativas",
                "## 8. Limitações e ressalvas", "## 9. Conclusão"):
        assert sec in txt, sec
    # entregáveis do plano p.10 citados
    for item in ("Circuito CMOS de referência", "Relatório comparativo",
                 "Curvas de desempenho",
                 "Análise de vantagens e limitações"):
        assert item in txt, item


def test_curvas_geradas():
    """2 PNG > 10 kB + CSV de energia (400 pts) e de erro (9 pontos)."""
    for fig in (FIG_EN, FIG_MET):
        assert fig.exists() and fig.stat().st_size > 10_000, fig
    en = _ler(CSV_EN)
    assert len(en) == 400, len(en)
    assert {"tau_s", "tau_ps", "e_tvt_fJ", "e_cmose_fJ",
            "vencedor"} == set(en[0])
    er = _ler(CSV_ER)
    assert len(er) == 9, len(er)
    assert {"vx", "vy", "desvio_max_pct",
            "criterio_9_pct"} == set(er[0])
    # nenhum ponto passa no criterio < 5% (melhor ~7.8%)
    assert {r["criterio_9_pct"] for r in er} == {"FAIL"}
    erros = [float(r["desvio_max_pct"]) for r in er]
    assert 7.0 < min(erros) < 9.0, min(erros)


def test_curva_energia_coerente_com_ancoras():
    """Cruzamento em 0,913 ns; âncoras 1 ns e τ_op com vencedores certos."""
    en = _ler(CSV_EN)
    # 1) quebra de vencedor (TVT -> CMOS) perto do KPI break-even
    flip = next(i for i in range(1, len(en))
                if en[i]["vencedor"] != en[i - 1]["vencedor"])
    be_csv = float(en[flip]["tau_s"]) * 1e9
    assert abs(be_csv - BE_NS) / BE_NS < 0.03, be_csv
    # 2) ancora tau = 1 ns reproduz a V-b (interpola: passo do grid ~2,3%)
    taus = [float(r["tau_s"]) for r in en]
    e1_t = _interp(1e-9, taus, [float(r["e_tvt_fJ"]) for r in en])
    e1_c = _interp(1e-9, taus, [float(r["e_cmose_fJ"]) for r in en])
    assert abs(e1_t - E_TVT_1NS_FJ) < 0.005, e1_t
    assert abs(e1_c - E_CMOS_1NS_FJ) < 0.005, e1_c
    r1 = min(en, key=lambda r: abs(float(r["tau_ps"]) - 1000.0))
    assert r1["vencedor"] == "CMOS"
    # 3) na tau operacional medida o TVT vence
    rop = min(en, key=lambda r: abs(float(r["tau_ps"]) - TAU_OP_PS))
    assert rop["vencedor"] == "TVT", rop


def test_kpis_etapa_vf():
    """4/4 entregáveis PASS; cross-check break-even e determinação."""
    rows = _ler(KPIS)
    ent = _kpi(rows, "entregaveis_etapa_v")
    assert ent["valor"] == "4/4" and ent["status"] == "PASS", ent
    for nome in ("curvas_geradas", "relatorio_gerado",
                 "cross_check_break_even_ns", "determinacao_coerente"):
        assert _kpi(rows, nome)["status"] == "PASS", nome
    # cross-check numerico: derivacao E(tau) reproduz o KPI da V-b
    be = float(_kpi(rows, "cross_check_break_even_ns")["valor"])
    assert abs(be - BE_NS) / BE_NS < 0.02, be
    # o FAIL funcional da distribuicao permanece explicito
    erro = _kpi(rows, "erro_distribuicao_max_pct")
    assert erro["status"] == "FAIL" and float(erro["valor"]) > 5.0


def test_determinacao_e_numeros_no_relatorio():
    """Relatório cita a determinação exata da V-b e os números medidos."""
    txt = REL.read_text(encoding="utf-8")
    det_vb = _kpi(_ler(KPIS_VB),
                  "determinacao_vantagem_tecnologica")["valor"]
    assert det_vb in txt, "determinação da V-b ausente/alterada no relatório"
    assert "VANTAGEM_DEMONSTRADA" in det_vb
    # numeros medidos presentes (formatos gerados pelo script)
    for num in ("35.50", "44.759", "111.2", "31.101", "7.849",
                "0.913", "0.510", "6.382", "1.082"):
        assert num in txt, num
    # ressalvas honestas obrigatorias
    for ressalva in ("sem carga de saída", "D = 1 µm",
                     "não-determinismo", "FAIL funcional"):
        assert ressalva in txt, ressalva


def test_comparacao_v_b_fonte_unica():
    """O relatório não contradiz o comparativo V-b (7 métricas, mesmos vencedores)."""
    cmp_rows = _ler(CMP)
    assert len(cmp_rows) == 7
    txt = REL.read_text(encoding="utf-8")
    n_tvt = sum(1 for r in cmp_rows
                if r["metrica"] in ("area_ativa_um2", "atraso_ps",
                                    "acoplamento_max_ppt",
                                    "energia_op_fJ_tau_atraso")
                and r["vencedor"] == "TVT")
    assert n_tvt == 2, n_tvt
    assert "TVT vence 2 de 4" in txt
