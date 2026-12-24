"""Testes da Etapa V-b — comparação quantitativa TVT vs CMOS.

Fecha a Etapa V do plano (p.10): 5 métricas (área, energia/operação,
atraso, erro de distribuição, acoplamento) + determinação quantitativa de
vantagem tecnológica (§9).

Requer antes:
  python scripts_python/etapa_v_cmose.py      (resultados/etapa_12)
  python scripts_python/etapa_vb_comparacao.py (resultados/etapa_13)
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT13 = BASE / "resultados" / "etapa_13"
OUT12 = BASE / "resultados" / "etapa_12"
CMP = OUT13 / "comparacao_tvt_cmose.csv"
KPIS = OUT13 / "kpis_etapa_vb.csv"
KPI_V = OUT12 / "kpis_etapa_v.csv"

RATIO_MIN, RATIO_MAX = 100.0, 125.0     # 111x esperado (Reuleaux/W*L)
E_DISTR_MAX = 35.0                       # 31,1% registrado (refutacao)


def _ler(caminho):
    assert caminho.exists(), (
        f"{caminho.name} ausente — rode os scripts da Etapa V/V-b")
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def test_comparacao_7_metricas_completas():
    """As 5 métricas do plano + break-even + energia na tau operacional."""
    rows = _ler(CMP)
    assert len(rows) == 7, len(rows)
    nomes = {r["metrica"] for r in rows}
    assert nomes == {
        "area_ativa_um2", "energia_op_fJ_tau1ns", "energia_op_fJ_tau_atraso",
        "atraso_ps", "erro_distribuicao_max_pct", "acoplamento_max_ppt",
        "break_even_energia_ns"}, nomes
    for r in rows:
        assert r["tvt"] and r["cmose"], r["metrica"]
        assert r["fonte"] and r["nota"], r["metrica"]
        assert r["vencedor"] in ("TVT", "CMOS", "—"), r["metrica"]


def test_area_ratio_plausivel():
    """TVT (Reuleaux 2um) ~111x a area ativa do inversor PTM 65nm."""
    rows = _ler(KPIS)
    ratio = float(_kpi(rows, "area_ratio_TVT_sobre_CMOS")["valor"])
    assert RATIO_MIN <= ratio <= RATIO_MAX, ratio
    cmp_area = [r for r in _ler(CMP)
                if r["metrica"] == "area_ativa_um2"][0]
    a_tvt, a_cm = float(cmp_area["tvt"]), float(cmp_area["cmose"])
    assert abs(a_tvt / a_cm - ratio) < 0.5, "ratio incoerente com a tabela"


def test_energia_break_even_plausivel():
    """Break-even na ordem de 1 ns (TVT conduz, CMOS só vaza)."""
    rows = _ler(KPIS)
    be = float(_kpi(rows, "energia_break_even_ns")["valor"])
    assert 0.3 < be < 5.0, be
    cmp_e = [r for r in _ler(CMP)
             if r["metrica"] == "energia_op_fJ_tau1ns"][0]
    # em tau = 1 ns, quem ganha deve ser coerente com o break-even
    venc = cmp_e["vencedor"]
    if be < 1.0:
        assert venc == "CMOS", f"BE={be} ns < 1 ns, esperado CMOS"
    else:
        assert venc == "TVT", f"BE={be} ns > 1 ns, esperado TVT"


def test_erro_distribuicao_registra_falha_honesta():
    """Critério funcional do plano (<5%) NÃO atendido: FAIL registrado
    com o valor da Etapa III-b (resultado negativo, não maquiado)."""
    rows = _ler(KPIS)
    k = _kpi(rows, "erro_distribuicao_max_pct")
    assert k["status"] == "FAIL", k
    assert float(k["valor"]) > 5.0, k["valor"]
    assert float(k["valor"]) <= E_DISTR_MAX, k["valor"]
    # coerência com a fonte (etapa_08)
    src = _ler(BASE / "resultados" / "etapa_08" / "comparacao_softmax.csv")
    orig = max(float(r["desvio_max_pct"]) for r in src)
    assert abs(orig - float(k["valor"])) < 1e-6, (orig, k["valor"])


def test_determinacao_e_valores_cmose_coerentes():
    """Determinação quantitativa presente; valores CMOS batem com a Etapa V."""
    rows = _ler(KPIS)
    det = _kpi(rows, "determinacao_vantagem_tecnologica")
    assert det["status"] == "INFO"
    assert "AUSENCIA" in det["valor"] or "VANTAGEM" in det["valor"]
    # atraso: PENDENTE sem Etapa V-c; numerico (e coerente) com ela
    atraso_kpi = _kpi(rows, "atraso_TVT_ps")["valor"]
    vc = BASE / "resultados" / "etapa_14" / "kpis_etapa_vc.csv"
    if vc.exists():
        orig = {r["kpi"]: r for r in _ler(vc)}["atraso_conservador_ps"]
        assert atraso_kpi != "PENDENTE", "V-c existe mas V-b nao o leu"
        if orig["valor"] not in ("PENDENTE", "n/d"):
            assert abs(float(atraso_kpi) - float(orig["valor"])) < 0.011
    else:
        assert atraso_kpi == "PENDENTE", atraso_kpi
    assert _kpi(rows, "metricas_comparadas")["status"] == "PASS"

    kv = {r["kpi"]: r for r in _ler(KPI_V)}
    cmp_e = [r for r in _ler(CMP)
             if r["metrica"] == "energia_op_fJ_tau1ns"][0]
    # CMOS @1ns = E_op + Pst*1ns (coerência com etapa_12)
    esperado = (float(kv["E_op_fJ"]["valor"])
                + float(kv["P_static_W"]["valor"]) * 1e-9 * 1e15)
    # CSV arredondado a 3 casas -> folga de 5e-4
    assert abs(float(cmp_e["cmose"]) - esperado) < 5e-4, esperado
    cmp_a = [r for r in _ler(CMP) if r["metrica"] == "atraso_ps"][0]
    assert abs(float(cmp_a["cmose"])
               - float(kv["tp_HL_FO1_ps"]["valor"])) < 5e-4
