"""Testes da Etapa G1 — atraso do TVT COM carga de saída (gate G1, §9).

Fecha (negativamente) o gate G1: com C_load = 10 fF (FO1 do bench
CMOS) no dreno d2, o tp do TVT inverte contra a referência CMOS —
resultado registrado, não ocultado.

Requer antes:
  python scripts_python/etapa_g1_atraso_carga.py    (resultados/etapa_19)
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "resultados" / "etapa_19"
KPIS = OUT / "kpis_g1_carga.csv"
TRN = OUT / "transiente_tvt_carga.csv"
TP_CMOS_PS = 44.759


def _ler(caminho):
    assert caminho.exists(), (
        f"{caminho.name} ausente — rode etapa_g1_atraso_carga.py")
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def test_transient_carga_dados():
    """CSV: 2 bordas completas, colunas do no de saida, V_eq coerente."""
    rows = _ler(TRN)
    assert rows, "transiente vazio"
    assert set(rows[0]) == {"borda", "t_ps", "v_out_V", "i_out_Acm"}
    assert {r["borda"] for r in rows} == {"subida", "descida"}
    sub = [float(r["v_out_V"]) for r in rows if r["borda"] == "subida"]
    dn = [float(r["v_out_V"]) for r in rows if r["borda"] == "descida"]
    # no inicia em V_eq(vx=0) ~ 0,40 V e termina ~ 0,28 V (e vice-versa)
    assert 0.38 < sub[0] < 0.42, sub[0]
    assert 0.26 < dn[0] < 0.30, dn[0]
    # bordas percorrem a direcao esperada do NO:
    # subida do portao (Vx 0->0,5) DESCARREGA o no; descida o RECARREGA
    # (ambas param ~1 ns apos o t50: percorrem ~60-70 mV do swing)
    assert min(sub) < sub[0] - 0.05, "subida nao descarregou o no"
    assert max(dn) > dn[0] + 0.05, "descida nao recarregou o no"


def test_kpis_gate_g1():
    """Carga FO1 identica ao bench, transient convergido e gate avaliado."""
    k = _ler(KPIS)
    assert _kpi(k, "carga_saida_fF")["valor"] == "10"
    assert _kpi(k, "transiente_convergiu")["status"] == "PASS"
    # equilibrios do no (I_d2 = 0): coerentes com o probe DC
    v_i = float(_kpi(k, "V_eq_inicial_V")["valor"])
    v_f = float(_kpi(k, "V_eq_final_V")["valor"])
    assert 0.38 < v_i < 0.42 and 0.26 < v_f < 0.30, (v_i, v_f)
    swing = float(_kpi(k, "swing_saida_mV")["valor"])
    assert 90.0 < swing < 150.0, swing
    # ambos os sentidos medidos (tp_LH > tp_HL: carga mais lenta que descarga)
    tp_hl = float(_kpi(k, "tp_HL_com_carga_ps")["valor"])
    tp_lh = float(_kpi(k, "tp_LH_com_carga_ps")["valor"])
    assert 1000.0 < tp_hl < 20000.0, tp_hl
    assert tp_lh > tp_hl, (tp_hl, tp_lh)


def test_resultado_negativo_registrado():
    """G1 FAIL e visivel: conservador >> CMOS, nada escondido."""
    k = _ler(KPIS)
    gate = _kpi(k, "atraso_com_carga_conservador_ps")
    assert gate["status"] == "FAIL", gate
    conserv = float(gate["valor"])
    assert conserv > TP_CMOS_PS, conserv
    vant = _kpi(k, "vantagem_atraso_com_carga_vs_cmose")
    assert vant["status"] == "FAIL" and "vs CMOS" in vant["valor"]
    # fechamento do no e INFO (tau ~ 30 ns >> janela de 60 ns), nao FAIL
    fech = _kpi(k, "fechamento_borda_descida_pct")
    assert fech["status"] == "INFO" and float(fech["valor"]) > 5.0
    # swing minimo dos dois sentidos acima do piso de 5 %
    for nome in ("swing_HL_pct", "swing_LH_pct"):
        assert float(_kpi(k, nome)["valor"]) >= 5.0, nome


def test_gate_g1_coerente_com_plano():
    """plano_fabricacao.md regenerado reflete G1 ABERTO com o valor medido."""
    plano = BASE / "docs" / "plano_fabricacao.md"
    txt = plano.read_text(encoding="utf-8")
    k = _ler(KPIS)
    conserv = _kpi(k, "atraso_com_carga_conservador_ps")["valor"]
    assert "**G1**" in txt
    assert "ABERTO" in txt, "G1 deveria estar ABERTO (FAIL do gate)"
    assert conserv in txt, f"valor {conserv} do gate ausente no plano"
    assert str(TP_CMOS_PS) in txt
