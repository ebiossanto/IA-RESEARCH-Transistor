"""Testes da Etapa IV do plano TVT-3C/N — otimização geométrica e paramétrica.

Cobrem os entregáveis do plano (pág. 9): varredura completa nas faixas
investigadas, mapas de sensibilidade, KPIs e o critério de conclusão
("pelo menos uma configuração fisicamente consistente com controle de
corrente adequado").

Requer `python scripts_python/etapa_iv_otimizacao.py` executado antes
(gera resultados/etapa_09/*.csv).
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "resultados" / "etapa_09"
VARREDURA = OUT / "varredura_parametros.csv"
SENS = OUT / "sensibilidade.csv"
KPIS = OUT / "kpis_etapa_iv.csv"

N_CFG = 13


def _ler(caminho):
    assert caminho.exists(), f"{caminho.name} ausente — rode etapa_iv_otimizacao.py"
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def test_varredura_completa_todas_configuracoes():
    """13 configurações executadas, uma por parâmetro nas faixas do plano."""
    rows = _ler(VARREDURA)
    assert len(rows) == N_CFG, f"{len(rows)} configs, esperado {N_CFG}"
    nomes = {r["nome"] for r in rows}
    esperados = {"nd1e14", "base", "nd1e16", "nd1e17",
                 "tox5", "tox10", "tox25",
                 "L02", "L05", "L10",
                 "T250", "T350", "T400"}
    assert nomes == esperados, f"faltam: {esperados - nomes}"
    erros = [r["nome"] for r in rows if r["status"] != "OK"]
    assert not erros, f"configs com falha: {erros}"


def test_faixas_do_plano_cobertas():
    """Cada parâmetro varrido cobre a faixa do plano (pág. 9)."""
    rows = _ler(VARREDURA)
    nd = [float(r["ND_cm3"]) for r in rows]
    ox = [float(r["t_ox_nm"]) for r in rows]
    lv = [float(r["L_um"]) for r in rows]
    tv = [float(r["T_K"]) for r in rows]
    assert min(nd) <= 1e14 and max(nd) >= 1e17, f"faixa ND {min(nd)}..{max(nd)}"
    assert min(ox) <= 5.0 and max(ox) >= 50.0, f"faixa ox {min(ox)}..{max(ox)}"
    assert min(lv) <= 0.2 and max(lv) >= 2.0, f"faixa L {min(lv)}..{max(lv)}"
    assert min(tv) <= 250.0 and max(tv) >= 400.0, f"faixa T {min(tv)}..{max(tv)}"


def test_conservacao_e_sinal_fisico():
    """Todas as configurações: conservação de carga e I_k > 0."""
    rows = _ler(VARREDURA)
    for r in rows:
        cons = float(r["cons_max"])
        assert cons < 1e-9, f"{r['nome']}: conservação {cons:.2e}"
        assert r["status"] == "OK", f"{r['nome']}: status {r['status']}"
        gm = max(abs(float(r[k])) for k in
                 ("gm_I0_vx", "gm_I0_vy", "gm_I1_vx",
                  "gm_I1_vy", "gm_I2_vx", "gm_I2_vy"))
        assert gm > 0.0, f"{r['nome']}: G_m nulo (portão sem efeito)"


def test_criterio_do_plano_controle_adequado():
    """Critério de conclusão da Etapa IV: >= 1 configuração fisicamente
    consistente com controle de corrente adequado (dfrac >= 5 p.p.)."""
    kpis = _ler(KPIS)
    k = _kpi(kpis, "configs_controle_adequado")
    assert int(k["valor"]) >= 1, (
        f"nenhuma configuração com controle adequado ({k['valor']})")
    assert k["status"] == "PASS"


def test_kpis_de_convergencia_e_robustez():
    """Robustez = 100% das configs convergentes; faixas PASS."""
    kpis = _ler(KPIS)
    assert _kpi(kpis, "robustez_pct")["status"] == "PASS"
    assert _kpi(kpis, "configs_executadas")["status"] == "PASS"
    for nome in ("faixa_dopagem_cm3", "faixa_oxido_nm",
                 "faixa_comprimento_um", "faixa_temperatura_K"):
        assert _kpi(kpis, nome)["status"] == "PASS", nome


def test_mapa_de_sensibilidade_gerado():
    """Entregável: tabela de sensibilidade com os 4 parâmetros do plano."""
    sens = _ler(SENS)
    params = {r["parametro"] for r in sens}
    assert params == {"ND_cm3", "t_ox_nm", "L_um", "T_K"}, params
    for r in sens:
        assert int(r["n_configs"]) >= 4, f"{r['parametro']}: {r['n_configs']}"
        assert float(r["gm_max_pmin"]) > 0.0


def test_config_base_reproduz_etapa_iiib():
    """Cross-check: base (ND=1e15, 50 nm, 2 um, 300 K) reproduz a Etapa III-b
    (malha idêntica reusada; tolerância 10% > não-determinismo ~4%)."""
    rows = {r["nome"]: r for r in _ler(VARREDURA)}
    base = rows["base"]

    # I_T de operação vs soma das I_k em (0.25, 0.25) da Etapa III-b
    with open(BASE / "resultados" / "etapa_08" / "curvas_ik.csv",
              newline="", encoding="utf-8") as f:
        for l in csv.DictReader(f):
            if abs(float(l["vx"]) - 0.25) < 1e-12 \
                    and abs(float(l["vy"]) - 0.25) < 1e-12:
                i3b = (float(l["I0_Acm"]) + float(l["I1_Acm"])
                       + float(l["I2_Acm"]))
                break
        else:
            raise AssertionError("(0.25,0.25) não encontrado na Etapa III-b")
    i4 = float(base["I_T_op_Acm"])
    assert abs(i4 - i3b) <= 0.10 * i3b, f"I_T IV={i4:.4e} vs III-b={i3b:.4e}"

    # G_m máximo vs KPI da Etapa III-b
    with open(BASE / "resultados" / "etapa_08" / "kpis_etapa_iii_b.csv",
              newline="", encoding="utf-8") as f:
        gm3b = float(_kpi(list(csv.DictReader(f)), "Gm_max_Scm")["valor"])
    gm4 = float(base["gm_max_Scm"])
    assert abs(gm4 - gm3b) <= 0.10 * gm3b, f"gm IV={gm4:.4e} vs III-b={gm3b:.4e}"
