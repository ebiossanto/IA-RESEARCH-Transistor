"""Testes da Etapa V-c — atraso de chaveamento do TVT (DEVSIM transient).

Fecha a métrica PENDENTE da Etapa V-b (atraso) com o transiente medido.

Requer antes:
  python scripts_python/etapa_vc_atraso.py       (resultados/etapa_14)
  python scripts_python/etapa_vb_comparacao.py   (resultados/etapa_13, lê
                                                  o atraso da V-c)
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT14 = BASE / "resultados" / "etapa_14"
TRN = OUT14 / "transiente_tvt.csv"
KPIS = OUT14 / "kpis_etapa_vc.csv"
KPIS_VB = BASE / "resultados" / "etapa_13" / "kpis_etapa_vb.csv"
CMP_VB = BASE / "resultados" / "etapa_13" / "comparacao_tvt_cmose.csv"
CURVAS = BASE / "resultados" / "etapa_08" / "curvas_ik.csv"

N_RAMP, N_PLAT = 10, 300        # 5 ps rampa + 150 ps plateau, dt = 0,5 ps
TP_CMOS_PS = 44.759             # tp_HL FO1 (Etapa V)
ATRASO_MAX_PS = 500.0           # plausibilidade
TOL_GRADE_PCT = 5.0             # nao-determinismo DEVSIM ~4%


def _ler(caminho):
    assert caminho.exists(), (
        f"{caminho.name} ausente — rode etapa_vc_atraso.py e "
        f"etapa_vb_comparacao.py")
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def _atrasos_numericos(kpis):
    """Valores numericos dos 4 KPIs de atraso (d1/d2 x subida/descida)."""
    out = []
    for nome in ("atraso_subida_d1_ps", "atraso_descida_d1_ps",
                 "atraso_subida_d2_ps", "atraso_descida_d2_ps"):
        v = _kpi(kpis, nome)["valor"]
        if v not in ("n/d", "PENDENTE", ""):
            out.append(float(v))
    return out


def test_transiente_completo_duas_bordas():
    """CSV com as 2 bordas x (DC inicial t=0 + rampa 10 + plateau 300)."""
    rows = _ler(TRN)
    assert len(rows) == 2 * (1 + N_RAMP + N_PLAT), len(rows)
    assert {"borda", "t_ps", "i_d0_Acm", "i_d1_Acm", "i_d2_Acm",
            "i_src_Acm"} == set(rows[0]), set(rows[0])
    bordas = {r["borda"] for r in rows}
    assert bordas == {"subida", "descida"}, bordas
    for b in bordas:
        ts = [float(r["t_ps"]) for r in rows if r["borda"] == b]
        assert len(ts) == 1 + N_RAMP + N_PLAT, (b, len(ts))
        assert all(d > 0 for d in (b - a for a, b in zip(ts, ts[1:])))
        assert abs(ts[0]) < 1e-12 and abs(ts[-1] - 155.0) < 1e-6, \
            (b, ts[0], ts[-1])
        # correntes finitas e sanas em todos os passos
        for r in (x for x in rows if x["borda"] == b):
            for c in ("i_d0_Acm", "i_d1_Acm", "i_d2_Acm", "i_src_Acm"):
                assert abs(float(r[c])) < 1.0, (b, c, r[c])


def test_convergencia_e_fechamento():
    """Transient BDF1 convergiu nas 2 bordas e o ciclo fecha (<5%)."""
    kpis = _ler(KPIS)
    assert _kpi(kpis, "transiente_convergiu")["status"] == "PASS"
    assert _kpi(kpis, "bordas_medidas")["status"] == "PASS"
    fech = _kpi(kpis, "fechamento_borda_descida_pct")
    assert float(fech["valor"]) < 5.0, fech
    assert fech["status"] == "PASS"


def test_atrasos_plausiveis_e_conservador():
    """Todos os atrasos medidos em (0, 500) ps; conservador = max dos 4."""
    kpis = _ler(KPIS)
    tps = _atrasos_numericos(kpis)
    assert len(tps) >= 2, f"esperado >=2 canais com swing>=5%, got {tps}"
    for t in tps:
        assert 0.0 < t < ATRASO_MAX_PS, t
    cons = _kpi(kpis, "atraso_conservador_ps")
    assert cons["valor"] not in ("PENDENTE", "n/d"), cons
    assert abs(float(cons["valor"]) - max(tps)) < 0.011, (cons, max(tps))
    # d0 (swing ~2%) deve ficar de fora com 'n/d'
    assert _kpi(kpis, "atraso_subida_d1_ps")["valor"] != "n/d"


def test_comparacao_vs_cmose_coerente():
    """Status da vantagem de atraso bate com o numero medido."""
    kpis = _ler(KPIS)
    cons = float(_kpi(kpis, "atraso_conservador_ps")["valor"])
    vant = _kpi(kpis, "vantagem_atraso_vs_cmose")
    esperado = "PASS" if cons < TP_CMOS_PS else "FAIL"
    assert vant["status"] == esperado, (cons, vant)
    # valor = "TVT <x> vs CMOS <y> ps": coerencia dos dois numeros
    nums = vant["valor"].replace("ps", "").split()
    assert nums[0] == "TVT" and nums[3] == "CMOS", vant
    assert abs(float(nums[1]) - cons) < 0.05, (nums, cons)
    assert abs(float(nums[4]) - TP_CMOS_PS) < 0.05, (nums, TP_CMOS_PS)


def test_cross_check_vb_e_grade():
    """V-b usa o atraso da V-c; estado inicial bate com a grade III-b."""
    cons = float(_kpi(_ler(KPIS), "atraso_conservador_ps")["valor"])

    # 1) linha atraso_ps da comparacao V-b coerente com V-c
    cmp_rows = _ler(CMP_VB)
    at = [r for r in cmp_rows if r["metrica"] == "atraso_ps"][0]
    assert at["tvt"] != "PENDENTE", "V-b nao integrou o atraso da V-c"
    assert abs(float(at["tvt"]) - cons) < 0.011, (at["tvt"], cons)

    # 2) estados iniciais do transiente (t=0, DC exato) vs curvas_ik
    grade = {(float(r["vx"]), float(r["vy"])): r for r in _ler(CURVAS)}
    trn = _ler(TRN)
    ancoras = (("subida", (0.0, 0.25)), ("descida", (0.5, 0.25)))
    for borda, chave in ancoras:
        g = grade[chave]
        ini = [r for r in trn if r["borda"] == borda][0]
        assert float(ini["t_ps"]) == 0.0, ini
        for col_trn, col_grade in (("i_d0_Acm", "I0_Acm"),
                                   ("i_d1_Acm", "I1_Acm"),
                                   ("i_d2_Acm", "I2_Acm"),
                                   ("i_src_Acm", "I_src_Acm")):
            a = float(ini[col_trn])
            b = float(g[col_grade])
            assert abs(abs(a) - abs(b)) / abs(b) * 100.0 < TOL_GRADE_PCT, \
                (borda, col_trn, a, b)


def test_determinacao_coerente_com_vencedores():
    """Determinação da V-b: VANTAGEM iff TVT vence >=1 das 4 comparáveis."""
    cmp_rows = _ler(CMP_VB)
    contados = [r["vencedor"] for r in cmp_rows
                if r["metrica"] in ("area_ativa_um2", "atraso_ps",
                                    "acoplamento_max_ppt",
                                    "energia_op_fJ_tau_atraso")]
    n_tvt = sum(1 for v in contados if v == "TVT")
    det = _kpi(_ler(KPIS_VB),
               "determinacao_vantagem_tecnologica")["valor"]
    if n_tvt >= 1:
        assert "VANTAGEM_DEMONSTRADA" in det, det
    else:
        assert "AUSENCIA_DEMONSTRADA" in det, det
    assert f"TVT vence {n_tvt} de" in det, det
    # o FAIL funcional da distribuicao permanece explicito
    assert _kpi(_ler(KPIS_VB),
                "erro_distribuicao_max_pct")["status"] == "FAIL"
