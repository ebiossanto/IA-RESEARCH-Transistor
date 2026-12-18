# PLANO DE EXECUÇÃO — Transistor Trifásico de Núcleo Triangular Duplo Bio-Inspirado

> Status consolidado das 5 etapas do `ROTEIRO_TESTES_SIMULACOES_OPENCODE.md`.
> Workspace: `D:\Transistor\Workspace_OpenCode_Transistor_Trifasico`
> Data: 2026-12-17

## Ferramentas

| Ferramenta | Versão | Uso |
|---|---|---|
| Julia | 1.10.2 (Optim 2.3.2, DifferentialEquations 8.1.1, FFTW 1.10) | T-01, T-02 |
| Gmsh | 4.15.2 | T-03, T-04 (malhas) |
| Elmer FEM | 26.1 (ElmerGrid/ElmerSolver) | T-03, T-04 (FEA) |
| ngspice | 47 (`E:\FEA_Tools\ngspice47\bin`) | T-05 |
| Python | 3.15 (numpy/scipy) | pós-processamento VTU |
| ccx | 2.23 | estresse termomecânico (disponível, não exigido no roteiro atual) |

## Comandos por etapa

### T-01 — Dinâmica trifásica + THD (Julia)
```powershell
julia scripts_julia/01_dinamica_clarke_thd.jl
# log → resultados/etapa_01/log_t01.txt ; KPIs → resultados/etapa_01/kpis_t01.csv
```

### T-02 — Otimização da assimetria 80°+40° (Optim.jl)
```powershell
julia scripts_julia/02_otimizacao_assimetria_atpase.jl
# varredura + ótimo → resultados/etapa_02/*.csv
```
Modelo de P_sw documentado no cabeçalho do script: 6 comutações sincronizadas
ao rotor (θ_k = 30°+60°k), E_k = ½·C_par·V_k²·S_k, ZVS no segmento de 80°
(S = ε·(ω/ω_ref)², ε = 0,02), perda dura ∝ (dv/dt)² ∝ ω² nos 40° restantes.

### T-03 — Eletrostática nos vértices arredondados (Gmsh + Elmer)
```powershell
gmsh -2 fem_gmsh_elmer/nucleo_triangular_reuleaux.geo -o fem_gmsh_elmer/malha.msh
ElmerGrid 14 2 fem_gmsh_elmer/malha.msh -autoclean        # cwd = fem_gmsh_elmer/
ElmerSolver eletrostatica_vertices.sif
python scripts_python/extrair_kpis_vtu.py ../resultados/etapa_03/eletrostatica_vertices_t0001.vtu "electric field"
```

### T-04 — Térmica 3D da ponte dupla (Gmsh + Elmer)
```powershell
gmsh -3 fem_gmsh_elmer/ponte_dupla_3d_termica.geo -o fem_gmsh_elmer/malha_3d.msh
ElmerGrid 14 2 fem_gmsh_elmer/malha_3d.msh -autoclean      # cwd = fem_gmsh_elmer/
ElmerSolver termica_ponte_dupla.sif
python scripts_python/extrair_kpis_vtu.py                  # (modo padrão lê T-03 + T-04)
```

### T-05 — Bancada 4 quadrantes (ngspice)
```powershell
ngspice -b spice_circuitos/bancada_4quadrantes_rl.cir -o resultados/etapa_05/spice_4quadrantes.log
```

## Status dos KPIs

| Etapa | KPI | Critério | Valor obtido | Status |
|---|---|---|---|---|
| T-01 | THD da corrente de fase | < 1,0 % (roteiro) / < 2,0 % (AGENTS) | **0,0822 %** | ✅ PASS |
| T-02 | Redução de P_sw vs rotação uniforme | ≥ 75 % (roteiro) / ≥ 70 % (AGENTS) | **76,47 %** (τ_s = 0,4582; δ1 = 0,0419; δ2 = −0,0079) | ✅ PASS |
| T-02 | THD no ponto ótimo | < 2,0 % | **0,6517 %** | ✅ PASS |
| T-03 | E_max nos vértices arredondados (HfO₂) | ≤ 3,5 MV/cm | **0,0024 MV/cm** (2,40×10⁵ V/m) | ✅ PASS |
| T-04 | T_max de junção | < 125 °C (roteiro) / < 150 °C (AGENTS) | **55,62 °C** (328,77 K) | ✅ PASS |
| T-05 | Reversão regenerativa ΔV_DC | > 0 | **+0,02198 V** (46,7666 → 46,7885 V) | ✅ PASS |

**Todos os KPIs obrigatórios foram atingidos.**

## Notas de implementação (lições registradas)

1. **Gmsh `Fillet{...}` só aceita volumes** — não funciona em superfícies.
   Os vértices arredondados do triângulo de Reuleaux são construídos
   manualmente com arcos `Circle(tag) = {ponto_início, centro, ponto_fim}`
   (distância de tangência d_t = r_v·√3, centro do arco = V_k·(1 − 2r_v/R)).
2. **`Delete` dentro do bloco `Extrude {…}{…}` é sintaxe inválida** (Gmsh 4.15).
   Usar `Extrude {…}{ Surface{id}; }` e `Delete{ Surface{id}; }` como comandos
   separados quando necessário.
3. **`MeshSize{ PointsOf{ Curve{…}; } }`** exige `;` dentro de `PointsOf`.
4. **`BooleanFragments` renumera entidades** — Physical Groups declarados antes
   da fragmentação são propagados corretamente para os fragmentos (volumes),
   mas superfícies de contorno devem ser selecionadas **geometricamente**
   (`Surface In BoundingBox{…}`) após a fragmentação.
5. **Elmer `Target Boundaries` usa a numeração do `mesh.names`** (1, 2, …),
   não a tag física do Gmsh (101, 102, …). Corrigido nos dois `.sif`.
6. **Solver linear direto** (`Linear System Solver = Direct`) estável para o
   caso térmico 3D; o BiCGStab+ILU0 divergiu.
7. **`Coordinate Scaling`** é obrigatório: malha em µm (T-03, 1e-6) e mm
   (T-04, 1e-3) para manter as propriedades em SI.

## Pendências opcionais (fora dos KPIs obrigatórios)

- Varredura paramétrica r_v ∈ {5, 15, 30, 50} µm com fator de concentração
  K_e = E_max/E_face ≤ 1,45 (Etapa 3 do roteiro — critério adicional).
- Estresse termomecânico com ccx nos vértices arredondados (Etapa 4).
- Instalação do ParaView para visualização 3D (opcional).
