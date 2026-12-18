# NEXT_STEPS.md — Estado real e próximos passos (TVT-3C/N)

**Atualizado:** 17/12/2026 · **Auditor:** agente OpenCode (ciclo de auditoria + testes)
**Regra:** este arquivo descreve o que foi VERIFICADO e o que falta. Nenhum número
aqui é suposição; tudo foi reproduzido ou marcado como não-executado.

---

## 1. O que foi auditado e REPRODUZIDO (17/12/2026)

Re-execução integral dos KPIs arquivados, com resultados idênticos:

| Etapa | Artefato | Valor reproduzido | Status |
|---|---|---|---|
| T-01 | `scripts_julia/01_dinamica_clarke_thd.jl` | THD = 0,0822 % · pico 1,9120 A | ✓ igual ao CSV |
| T-02 | `scripts_julia/02_otimizacao_assimetria_atpase.jl` | redução P_sw = 76,47 % · THD 0,6517 % · τ_s = 0,45825 | ✓ igual ao CSV |
| T-03 | Gmsh + Elmer (eletrostática) | E_max = 2,4004e5 V/m | ✓ igual ao CSV |
| T-04 | Elmer (térmica 3D) | T_max = 328,77 K (55,62 °C) | ✓ igual ao CSV |
| T-05 | ngspice-47 (4 quadrantes) | ΔV_regen = +0,02198 V | ✓ igual ao CSV |

**Suite de testes automatizados criada:** `tests/` (pytest, 18 testes, 18 PASS)
- `test_simulador.py` — Clarke, defasagem 120°, THD, conservação, linearidade em V_dc.
- `test_kpis_arquivados.py` — critérios de AGENTS.md/roteiro sobre os CSVs.
- `test_vtu.py` — parser VTU reproduz E_max/T_max dos KPIs.
- `test_geo_gmsh.py` — malha + grupos físicos (gate 101, canais 102, domínio 201).
- Rodar: `python -m pytest tests/ -v` (na raiz do workspace).

## 2. Inconsistências encontradas (corrigidas / pendentes)

1. **CORRIGIDO** — `scripts_python/extrair_kpis_vtu.py` tinha `BASE` hardcoded no
   caminho antigo `D:\Transistor\Workspace_...` (quebrado após realinhamento).
   Agora usa caminho relativo ao script.
2. **CORRIGIDO** — `resultados/etapa_02/kpis_t02.csv` não existia (padrão rompido
   pela única etapa sem CSV de KPI). Gerado a partir de `otimizacao_assimetria.csv`
   (sem inventar valores).
3. **LIMITE CONHECIDO (T-03)** — o caso eletrostático é Laplace 2D em escala µm
   (domínio ~250 µm, sem camada HfO₂ de 50 nm). Por isso E_max = 0,0024 MV/cm:
   é 15 V / ~140 µm, não campo em óxido fino. O "PASS" contra 3,5 MV/cm é
   verdadeiro mas **não valida o efeito de ponta no óxido real**. A varredura
   r_v ∈ {5,15,30,50} µm e o fator K_e ≤ 1,45 do roteiro **não foram executados**.
4. **DOIS "THD" DIFERENTES** — 0,0000 % (simulador Python: cosseno puro, por
   construção) vs 0,0822 % (EDO Julia com carga RL). Só o segundo tem conteúdo
   dinâmico. O simulador Python também declara parâmetro `gm` que não é usado na
   equação de corrente e reporta P_diss = 9140 W (fora de qualquer KPI — número
   não confiável, não usar).
5. **GIT DESALINHADO** — a reorganização do usuário (workspace → dentro de
   `Projeto_Transistor_Trifasico_BioInspirado/`) ainda não foi commitada.
   Histórico antigo permanece; nada publicado sem autorização.

## 3. Ambiente — estado das ferramentas (17/12/2026)

- ✓ Julia 1.10.2 · Gmsh 4.15.2 · Elmer 26.1 · ngspice-47 · ccx 2.23 · pytest 9.2.0
- ✓ **DEVSIM 2.13.0 INSTALADO** (`pip install devsim`, wheel win_amd64, import OK,
  UMFPACK carregado). Não estava instalado antes deste ciclo.
- ✗ ParaView ausente (VTU pode ser lido pelo parser próprio em `scripts_python/`).

## 4. Próximos passos priorizados (alinhados ao plano de pesquisa TVT-3C/N)

1. **Etapa II do plano — eletrostática FÍSICA real:** refazer T-03 com a camada
   HfO₂ de 50 nm empilhada (2D em coordenadas (x,y) com pilha óxido/semicondutor
   ou eixo-z), varredura r_v ∈ {5,15,30,50} µm e K_e = E_max/E_face ≤ 1,45.
   Critério do plano: erro de distribuição < 5 % contra referência analítica.
2. **Etapa III — transporte com DEVSIM (agora possível):** Poisson +
   deriva-difusão 2D numa geometria com 3 drenos compartilhados; extrair
   I0(Vx,Vy), I1(Vx,Vy), I2(Vx,Vy) como RESULTADO das equações — não como
   exponencial imposta. Verificar: conservação ΣI_k, convergência numérica,
   matriz G_m = ∂I_k/∂(Vx,Vy).
3. **Referência CMOS (Etapa V):** montar célula equivalente em ngspice com
   modelos BSIM de um nó CMOS real antes de qualquer comparação de área.
4. **Testes de integração Julia/Elmer/ngspice** (re-execução completa) podem
   virar CI local; hoje a regressão cobre pós-processo e KPIs, não a re-execução
   das EDOs (que leva minutos).

## 5. Arquivos-chave para retomada

- Diretrizes do agente: `AGENTS.md` (KPIs obrigatórios).
- Roteiro T-01..T-05 (concluído): `docs/ROTEIRO_TESTES_SIMULACOES_OPENCODE.md`.
- Estado consolidado do roteiro: `docs/PLANO_EXECUCAO.md`.
- Plano de pesquisa (fonte): `D:\Transistor\plano de pesquisa.pdf` (16 págs).
- Testes: `tests/` · KPIs: `resultados/etapa_0X/kpis_t0X.csv`.
