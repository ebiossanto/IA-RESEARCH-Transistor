"""Testes da Etapa V — célula de referência CMOS (PTM 65nm, ngspice).

Fecha o item 4 do §4 do NEXT_STEPS: célula equivalente CMOS com modelo
BSIM4 de um nó real, antes de qualquer comparação de área/energia/atraso
com o dispositivo TVT.

Requer `python scripts_python/etapa_v_cmose.py` executado antes
(gera resultados/etapa_12/*.csv).
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "resultados" / "etapa_12"
KPIS = OUT / "kpis_etapa_v.csv"
VTC = OUT / "vtc_cmose_65nm.csv"
TRN = OUT / "transiente_cmose_65nm.csv"
DECK = BASE / "spice_circuitos" / "cmose_referencia_65nm.cir"
MODELO = BASE / "spice_circuitos" / "modelos" / "ptm65.lib"

VDD = 1.1


def _ler(caminho):
    assert caminho.exists(), f"{caminho.name} ausente — rode etapa_v_cmose.py"
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def test_deck_e_modelo_presentes():
    """Deck referencia o modelo PTM 65nm (nó real, BSIM4) e existe."""
    assert DECK.exists(), "cmose_referencia_65nm.cir ausente"
    assert MODELO.exists(), "ptm65.lib ausente"
    txt = DECK.read_text(encoding="utf-8")
    assert "ptm65.lib" in txt
    modelo = MODELO.read_text(encoding="utf-8", errors="replace")
    assert "level = 54" in modelo, "BSIM4 (level 54) ausente"
    assert "nmos" in modelo and "pmos" in modelo


def test_kpis_resumo_pass():
    """kpis_etapa_v.csv: nenhum FAIL; Vm e ruidos PASS."""
    kpis = _ler(KPIS)
    for k in kpis:
        assert k["status"] in ("PASS", "INFO"), f"{k['kpi']}: {k['status']}"
    assert _kpi(kpis, "Vm_V")["status"] == "PASS"
    assert _kpi(kpis, "NML_V")["status"] == "PASS"
    assert _kpi(kpis, "NMH_V")["status"] == "PASS"
    assert _kpi(kpis, "tp_HL_FO1_ps")["status"] == "PASS"
    assert _kpi(kpis, "tp_LH_FO1_ps")["status"] == "PASS"
    assert _kpi(kpis, "E_op_fJ")["status"] == "PASS"


def test_vm_e_ruidos_fisicamente_plausiveis():
    """Vm ~ VDD/2 e ruidos positivos (inversor funcional)."""
    kpis = _ler(KPIS)
    vm = float(_kpi(kpis, "Vm_V")["valor"])
    assert 0.4 * VDD <= vm <= 0.6 * VDD, vm
    nml = float(_kpi(kpis, "NML_V")["valor"])
    nmh = float(_kpi(kpis, "NMH_V")["valor"])
    assert nml > 0.0 and nmh > 0.0
    assert nml < VDD and nmh < VDD


def test_atrasos_e_energia_plausiveis_65nm():
    """Atrasos de picos (faixa 65nm) e E_op ~ C*VDD^2/2 da carga FO1."""
    kpis = _ler(KPIS)
    tp_hl = float(_kpi(kpis, "tp_HL_FO1_ps")["valor"])
    tp_lh = float(_kpi(kpis, "tp_LH_FO1_ps")["valor"])
    for tp in (tp_hl, tp_lh):
        assert 0.0 < tp < 50.0, tp
    e_op = float(_kpi(kpis, "E_op_fJ")["valor"])
    # carga FO1 = 10 fF: C*VDD^2/2 = 6,05 fJ (ordem de grandeza)
    assert 1.0 < e_op < 30.0, e_op
    # FO4 (40 fF) deve ser mais lento que FO1
    tp_f4 = float(_kpi(kpis, "tp_HL_FO4_ps")["valor"])
    assert tp_f4 > tp_hl, f"FO4 {tp_f4} <= FO1 {tp_hl}"


def test_vtc_e_transiente_rail_to_rail():
    """VTC cobre a varredura; saída do transiente alterna rail-to-rail."""
    vtc = _ler(VTC)
    assert len(vtc) >= 100, len(vtc)
    vins = [float(r["vin_V"]) for r in vtc]
    vouts = [float(r["vout_V"]) for r in vtc]
    assert min(vins) <= 0.01 and max(vins) >= VDD - 0.01
    assert max(vouts) > 0.9 * VDD, f"alto nível {max(vouts)}"
    assert min(vouts) < 0.1 * VDD, f"baixo nível {min(vouts)}"

    trn = _ler(TRN)
    assert len(trn) >= 1000, len(trn)
    o1 = [float(r["v_out1_V"]) for r in trn]
    assert max(o1) > 0.9 * VDD and min(o1) < 0.1 * VDD
