"""Testes da Etapa VI — demonstrador, consolidação e entregáveis finais.

Fecha a Etapa VI do plano (p.11): demonstrador computacional, modelo
final, relatório técnico completo, código reprodutível, artigo preliminar
e plano de fabricação (condicionado).

Requer antes:
  python scripts_python/etapa_vi_demonstrador.py    (resultados/etapa_16)
  python scripts_python/etapa_vi_consolidacao.py    (docs/ + kpis_entregaveis)
"""
import csv
import glob
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "resultados" / "etapa_16"
DOCS = BASE / "docs"
WTA = OUT / "varredura_wta.csv"
JAC = OUT / "jacobiano_crosscheck.csv"
FIG = OUT / "demonstrador.png"
KDEMO = OUT / "kpis_demonstrador_vi.csv"
KENT = OUT / "kpis_entregaveis_vi.csv"
MODELO = DOCS / "modelo_final_arquitetura.md"
RELATORIO = DOCS / "relatorio_tecnico_completo.md"
ARTIGO = DOCS / "artigo_cientifico_preliminar.md"
PLANO = DOCS / "plano_fabricacao.md"
KVB = BASE / "resultados" / "etapa_13" / "kpis_etapa_vb.csv"

N_SWEEP = 51          # pontos da varredura WTA
N_VY = 3              # Vy = 0 / 0,25 / 0,5
DET_ESPERADO = "VANTAGEM_DEMONSTRADA"


def _ler(caminho):
    assert caminho.exists(), (
        f"{caminho.name} ausente — rode etapa_vi_demonstrador.py e "
        f"etapa_vi_consolidacao.py")
    with open(caminho, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _kpi(rows, nome):
    for r in rows:
        if r["kpi"] == nome:
            return r
    raise KeyError(nome)


def _txt(caminho):
    assert caminho.exists(), caminho
    return caminho.read_text(encoding="utf-8")


def test_demonstrador_dados_e_figura():
    """Varredura 3×51, Jacobiano 6 linhas e figura > 10 kB."""
    wta = _ler(WTA)
    assert len(wta) == N_VY * N_SWEEP, len(wta)
    assert {"vy", "vx", "i0_Acm", "i1_Acm", "i2_Acm",
            "frac0", "frac1", "frac2"} == set(wta[0])
    for r in wta:                      # frações saneadas (CSV %.6f)
        s = sum(float(r[f"frac{k}"]) for k in range(3))
        assert abs(s - 1.0) < 1e-5, r
    jac = _ler(JAC)
    assert len(jac) == 6, len(jac)     # 3 canais × 2 derivadas
    for r in jac:
        assert abs(float(r["desvio_pct"])) < 15.0, r
    assert FIG.exists() and FIG.stat().st_size > 10_000, FIG


def test_demonstrador_kpis():
    """Validação do modelo (nodal/fracoes/Jacobiano/desvio) e FAIL esperado."""
    k = _ler(KDEMO)
    assert _kpi(k, "modelo_nodal_max_abs_Acm")["status"] == "PASS"
    assert _kpi(k, "fracoes_consistentes_max_abs")["status"] == "PASS"
    jac = _kpi(k, "jacobiano_vs_gm_max_pct")
    assert jac["status"] == "PASS" and float(jac["valor"]) < 15.0
    desvio = _kpi(k, "desvio_softmax_recalculado_pct")
    assert desvio["status"] == "PASS"
    assert abs(float(desvio["valor"]) - 31.101) < 0.01   # cross-check III-b
    # requisito funcional do plano §9 continua FAIL (registrado, nao oculto)
    erro = _kpi(k, "erro_distribuicao_max_pct")
    assert erro["status"] == "FAIL" and float(erro["valor"]) > 5.0
    # aplicacao: WTA com troca de canal e energia/latencia por avaliacao
    assert float(_kpi(k, "energia_por_avaliacao_fJ")["valor"]) > 0
    assert float(_kpi(k, "latencia_por_avaliacao_ps")["valor"]) > 0
    assert "frac0" in _kpi(k, "wta_canal_dominante")["valor"] or \
        "trocam" in _kpi(k, "wta_canal_dominante")["valor"]


def test_modelo_final_coerente():
    """Modelo final: seções, parâmetros batem com os KPIs e ressalvas."""
    txt = _txt(MODELO)
    for sec in ("## 1. Princípio", "## 2. Geometria", "## 3. Equações",
                "## 4. Modelo comportamental", "## 5. Regime",
                "## 6. Identidade", "## 7. Determinação"):
        assert sec in txt, sec
    assert "não TCAD" in txt and "bilinear" in txt
    # numeros finais vindos dos KPIs
    for num in ("1.082", "35.50", "44.759", "31.101", "6.748", "0.913"):
        assert num in txt, num
    assert DET_ESPERADO in txt
    assert "ASSUMIÇÃO" in txt        # D = 1 um explicita


def test_relatorio_tecnico_completo():
    """Relatório: mapa I..VI, falhas explicitas e secao de reproducao."""
    txt = _txt(RELATORIO)
    for et in ("| I |", "| II |", "| III |", "| III-b |", "| IV |",
               "| IV-b |", "| IV-c |", "| V |", "| V-b |", "| V-c |",
               "| V-f |", "| VI |"):
        assert et in txt, et
    # falhas registradas: distribuicao/softmax aparecem na secao 4
    assert "## 4. Falhas registradas" in txt
    assert "softmax_desvio_max_pct" in txt
    assert "erro_distribuicao_max_pct" in txt
    # codigo reprodutivel: comandos reais
    assert "## 6. Como reproduzir" in txt
    for cmd in ("etapa_vc_atraso.py", "etapa_vb_comparacao.py",
                "etapa_vi_consolidacao.py", "pytest"):
        assert cmd in txt, cmd
    assert DET_ESPERADO in txt


def test_artigo_preliminar_honesto():
    """Artigo: seções básicas, números medidos e aviso de nao-originalidade."""
    txt = _txt(ARTIGO)
    for sec in ("## Resumo", "## 1. Introdução", "## 2. Método",
                "## 3. Resultados", "## 4. Discussão", "## 5. Conclusão",
                "## Referências"):
        assert sec in txt, sec
    # honestidade obrigatoria (requisito do usuario/plano)
    assert "não se afirma originalidade" in txt
    assert "revisão de literatura" in txt
    assert "PRELIMINAR" in txt
    # numeros medidos no texto
    for num in ("35.50", "44.759", "31.101", "0.510", "6.382"):
        assert num in txt, num
    assert DET_ESPERADO in txt


def test_plano_fabricacao_condicionado():
    """Plano de fabricação: veredito CONDICIONADO com gates G0-G3."""
    txt = _txt(PLANO)
    assert "CONDICIONADO" in txt
    assert DET_ESPERADO in txt
    for gate in ("**G0**", "**G1**", "**G2**", "**G3**"):
        assert gate in txt, gate
    # gates: G0 FECHADO pela Fase B (3.380 < 5); G1-G3 ABERTOS
    assert txt.count("ABERTO") >= 3
    assert "**FECHADO**" in txt
    for num in ("31.101", "111.2", "35.50", "44.759", "3.380"):
        assert num in txt, num
    assert "revisão de literatura pendente" in txt


def test_entregaveis_e_falhas_globais():
    """5/5 entregáveis VI + determinação coerente + toda FAIL = distribuição."""
    ent = _ler(KENT)
    assert _kpi(ent, "entregaveis_etapa_vi")["valor"] == "5/5"
    for nome in ("entregaveis_etapa_vi", "docs_gerados",
                 "codigo_reprodutivel", "determinacao_coerente"):
        assert _kpi(ent, nome)["status"] == "PASS", nome
    assert _kpi(ent, "verdicto_fabricacao")["valor"] == "CONDICIONADO"
    # determinacao identica a V-b nos 4 documentos
    det_vb = _kpi(_ler(KVB), "determinacao_vantagem_tecnologica")["valor"]
    assert DET_ESPERADO in det_vb
    for doc in (MODELO, RELATORIO, ARTIGO, PLANO):
        t = _txt(doc)
        assert DET_ESPERADO in t, doc.name
    # honestidade global: TODO KPI FAIL do projeto pertence a uma categoria
    # conhecida e explicita — distribuicao/softmax (requisito funcional) ou
    # atraso (gate G1, Etapa G1: inverte com carga real — 27/12/2026)
    focks = []
    for caminho in glob.glob(str(BASE / "resultados" / "*" / "kpis*.csv")):
        for r in _ler(Path(caminho)):
            if r.get("status") == "FAIL":
                focks.append((Path(caminho).name,
                              r.get("kpi") or r.get("metrica")))
    assert focks, "esperado ao menos o FAIL funcional da distribuicao"
    for fonte, nome in focks:
        assert ("distribuicao" in nome or "softmax" in nome
                or "atraso" in nome), (fonte, nome)
