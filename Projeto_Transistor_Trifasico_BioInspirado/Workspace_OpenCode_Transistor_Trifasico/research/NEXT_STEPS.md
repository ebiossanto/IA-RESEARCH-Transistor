# NEXT_STEPS.md — Estado real e próximos passos (TVT-3C/N)

**Atualizado:** 18/12/2026 · **Auditor:** agente OpenCode (ciclo de auditoria + testes)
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

**Suite de testes automatizados criada:** `tests/` (pytest, 27 testes, 27 PASS)
- `test_simulador.py` — Clarke, defasagem 120°, THD, conservação, linearidade em V_dc.
- `test_kpis_arquivados.py` — critérios de AGENTS.md/roteiro sobre os CSVs.
- `test_vtu.py` — parser VTU reproduz E_max/T_max dos KPIs.
- `test_geo_gmsh.py` — malha + grupos físicos (gate 101, canais 102, domínio 201).
- `test_devsim_1d.py` — Etapa II-A: pilha HfO₂/Si validada contra analítica (<5%).
- `test_varredura_rv.py` — Etapa II-B: K_e por r_v + registro do resultado negativo.
- Rodar: `python -m pytest tests/ -v` (na raiz do workspace).

## 1b. Etapa II do plano (18/12/2026) — executada

**II-A — Poisson 1D na pilha metal/HfO₂ 50 nm/Si (DEVSIM 2.13.0):**
`scripts_python/etapa_ii_devsim_pilha.py` → `resultados/etapa_06/devsim_pilha_1d.csv`

| Caso | Métrica | Numérico | Analítico | Erro |
|---|---|---|---|---|
| A1 (ρ=0, série de capacitores) | E_ox | 9,4749e2 V/cm | 9,4749e2 | **0,0003 %** |
| A2 (Si n, N_D=1e17, V_g=−1 V) | E_ox | 6,6507e4 V/cm | 6,7549e4 | **1,5433 %** |
| A2 | ψ_s | −0,6673 V | −0,6623 V | **0,7599 %** |
| A2 | W | 9,3688e−6 cm | 9,3334e−6 cm | **0,3792 %** |

KPI erro < 5 %: **PASS**. Depurações registradas: convenção de sinal do node_model
de carga (DEVSIM: node_model = −ρ), derivadas devem ser declaradas manualmente
(`Charge:Potential`), portadores só no Si via `step(x−d_ox)`, e tolerância
`relative_error=1e-7` por cancelamento catastrófico em (N_D−n) ~1e17.

**II-B — varredura r_v (Gmsh → Elmer, extração de K_e = E_max/E_face):**
`scripts_python/varredura_rv_ke.py` → `resultados/etapa_06/varredura_rv_ke.csv`
(+ `varredura_rv_ke_refino.csv`)

| r_v (µm) | E_max (V/m) | E_face (V/m) | K_e | K_e ≤ 1,45 |
|---|---|---|---|---|
| 5 | 4,1580e5 | 1,3333e5 | 3,119 | ✗ |
| 15 | 2,9169e5 | 1,2765e5 | 2,285 | ✗ |
| 30 | 2,2371e5 | 1,2859e5 | 1,740 | ✗ |
| 35 | 2,1013e5 | 1,3117e5 | 1,602 | ✗ |
| 40 | 1,9975e5 | 1,3485e5 | 1,481 | ✗ |
| 45 | 1,9110e5 | 1,4158e5 | 1,350 | ✓ |
| 50 | 1,8384e5 | 1,5230e5 | 1,207 | ✓ |

**RESULTADO NEGATIVO REGISTRADO:** o conjunto {5,15,30,50} µm **não** satisfaz
K_e ≤ 1,45 em todos os pontos — só r_v ≥ 45 µm passam; limiar interpolado
≈ 41 µm. E_max ≤ 3,5 MV/cm cumpre-se em todos (máx. 0,0042 MV/cm, pois o
domínio é µm sem óxido fino — mesma limitação dimensional do T-03; a validação
do óxido real ficou por conta do II-A 1D).

## 2. Inconsistências encontradas (corrigidas / pendentes)

1. **CORRIGIDO** — `scripts_python/extrair_kpis_vtu.py` tinha `BASE` hardcoded no
   caminho antigo `D:\Transistor\Workspace_...` (quebrado após realinhamento).
   Agora usa caminho relativo ao script.
2. **CORRIGIDO** — `resultados/etapa_02/kpis_t02.csv` não existia (padrão rompido
   pela única etapa sem CSV de KPI). Gerado a partir de `otimizacao_assimetria.csv`
   (sem inventar valores).
3. **LIMITE CONHECIDO (T-03) — endereçado pela Etapa II (18/12/2026):** o caso
   eletrostático original é Laplace 2D em escala µm (domínio ~250 µm, sem camada
   HfO₂ de 50 nm), por isso E_max = 0,0024 MV/cm = 15 V / ~140 µm. A varredura
   r_v e o K_e foram **executados na Etapa II-B** (ver §1b): K_e ≤ 1,45 exige
   r_v ≥ 45 µm (limiar ~41 µm). A validação do óxido real (erro < 5 % contra
   analítica) ficou pelo DEVSIM 1D (Etapa II-A). Ainda falta: eletrostática 2D
   **com** pilha HfO₂/Si no Elmer (hoje a pilha é só 1D no DEVSIM).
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

1. ~~**Etapa II do plano — eletrostática FÍSICA real**~~ **EXECUTADA (18/12/2026)**
   — ver §1b. Falta apenas o item 2D: pilha HfO₂/Si no Elmer (hoje 1D no DEVSIM)
   e decidir se o geometria passa a r_v ≥ 45 µm (limiar K_e) ou se a face plana
   é reposicionada.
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
