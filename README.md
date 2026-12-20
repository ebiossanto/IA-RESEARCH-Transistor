# IA-RESEARCH-Transistor — Transistor Trifásico de Núcleo Triangular Duplo Bio-Inspirado

## Visão geral

**TVT-3C** (**T**ransistor **V**etorial **T**rifásico de **3** **C**anais) é um projeto de
pesquisa em microeletrônica sobre uma arquitetura de semicondutor multicanal inspirada na
**engrenagem Wankel** (bi-rotor 13B) e na **enzima F₁F₀-ATP Sintase** (estator α₃β₃,
subpassos 80°+40°). A ideia central: uma **região semiconductora compartilhada** controla
**três saídas** (drenos) por meio de **duas variáveis elétricas independentes** (V_x, V_y),
produzindo três correntes I₀, I₁, I₂(V_x, V_y) com conservação de carga.

O projeto tem duas vertentes de trabalho:

* **Roteiro T-01…T-05 (CONCLUÍDO)** — validação multifísica do núcleo triangular de
  Reuleaux: dinâmica espectral (Julia), otimização bio-assimétrica, eletrostática e térmica
  (Gmsh + Elmer FEM) e bancada de 4 quadrantes (ngspice). **Todos os KPIs PASS**, e
  **todos reproduzidos bit-a-bit em 17/12/2026**.
* **Plano de pesquisa TVT-3C/N (EM CURSO)** — 6 etapas / 12 meses para responder se o
  dispositivo funciona fisicamente: eletrostática real com óxido fino, transporte de
  cargas (Poisson + deriva-difusão via **DEVSIM**), otimização, comparação com CMOS e
  aplicações. Ver `plano de pesquisa.pdf` (16 págs) e
  `Projeto_Transistor_Trifasico_BioInspirado/Workspace_OpenCode_Transistor_Trifasico/research/NEXT_STEPS.md`.

## O que o projeto faz

1. **Dinâmica trifásica e análise espectral** — EDOs da ponte dupla complementar com
   carga RL (Julia + DifferentialEquations/FFT): THD, transformada de Clarke, ripple.
2. **Otimização bio-assimétrica (80°+40°)** — Nelder-Mead sobre τ_s, δ₁, δ₂ minimizando
   perda de chaveamento com restrição de THD.
3. **Eletrostática e térmica 2D/3D (FEM)** — geometria paramétrica do núcleo de Reuleaux
   no Gmsh (vértices arredondados por `Circle`, lição de implementação) e casos Elmer
   para campo elétrico nos vértices e mapa de temperatura da ponte dupla.
4. **Simulação de circuitos (ngspice)** — subcircuito comportamental da ponte dupla em
   4 quadrantes, incluindo frenagem regenerativa (ΔV_DC > 0).
5. **Testes automatizados** — suite pytest (18 testes) validando o modelo comportamental,
   os critérios dos KPIs, o parser VTU e os grupos físicos da malha Gmsh.

## Estrutura do repositório

```text
├── plano de pesquisa.pdf                     # Plano TVT-3C/N (fonte, 16 págs)
├── Desenvolvimento1/                         # Estudos TVT-3C v0.2/v0.3 (apenas arquivo)
└── Projeto_Transistor_Trifasico_BioInspirado/
    ├── transistor-trifasico-documento-desenvolvimento.md   # Documento vivo de desenvolvimento
    ├── codigos/                              # Simulador Python, Verilog-AMS, SPICE, DSP C++
    ├── documentacao/                         # Dossiê técnico (PDF) + plano de continuidade
    ├── figuras/                              # Renderizações 3D e comparações
    └── Workspace_OpenCode_Transistor_Trifasico/
        ├── AGENTS.md                         # KPIs obrigatórios do agente
        ├── research/NEXT_STEPS.md            # Estado real + próximos passos
        ├── docs/                             # Roteiro T-01..T-05 e plano de execução
        ├── scripts_julia/                    # T-01 (THD/Clarke) e T-02 (otimização)
        ├── fem_gmsh_elmer/                   # .geo paramétrico + casos .sif (FEM)
        ├── spice_circuitos/                  # Netlists ngspice + modelo comportamental
        ├── tests/                            # Suite pytest (18 testes)
        └── resultados/etapa_0X/              # KPIs, logs, CSVs e campos .vtu
```

## Estado dos resultados (fato verificado)

Re-execução integral em 17/12/2026 — **valores idênticos aos arquivados**:

| Etapa | Métrica | Critério | Resultado | Status |
|---|---|---|---|---|
| T-01 | THD da fase A (carga RL) | < 2,0 % | **0,0822 %** | PASS |
| T-02 | Redução de P_sw (80°+40°) | ≥ 75 % | **76,47 %** (THD 0,6517 %) | PASS |
| T-03 | E_max nos vértices | ≤ 3,5 MV/cm (HfO₂) | **2,4004×10⁵ V/m** | PASS* |
| T-04 | T_max da junção | < 150 °C | **55,62 °C** | PASS |
| T-05 | ΔV regenerativa | > 0 | **+0,02198 V** | PASS |

\* **Limitação conhecida:** o T-03 é Laplace 2D em escala µm **sem a camada HfO₂ de
50 nm** — o PASS não valida o efeito de ponta no óxido real (correção é a Etapa II do
plano de pesquisa). Detalhes em `research/NEXT_STEPS.md`.

## Como reproduzir

```powershell
# Suite de testes (18 testes, ~2 s)
cd Projeto_Transistor_Trifasico_BioInspirado/Workspace_OpenCode_Transistor_Trifasico
python -m pytest tests/ -v

# Roteiro completo
julia scripts_julia/01_dinamica_clarke_thd.jl          # T-01
julia scripts_julia/02_otimizacao_assimetria_atpase.jl  # T-02
gmsh -2 fem_gmsh_elmer/nucleo_triangular_reuleaux.geo -o fem_gmsh_elmer/malha.msh
ElmerGrid 14 2 fem_gmsh_elmer/malha.msh -autoclean
ElmerSolver fem_gmsh_elmer/eletrostatica_vertices.sif  # T-03
ElmerSolver fem_gmsh_elmer/termica_ponte_dupla.sif     # T-04
ngspice -b spice_circuitos/bancada_4quadrantes_rl.cir  # T-05
```

**Ferramentas:** Julia 1.10 · Gmsh 4.15 · Elmer 26.1 · ngspice-47 · DEVSIM 2.13 ·
pytest 9.2 · Python 3.15.

## Hipóteses testáveis (plano TVT-3C/N)

| ID | Hipótese | Critério de falsificação |
|---|---|---|
| H1 | A geometria C3 concentra campo abaixo do limite | K_e ≤ 1,45 e E_max < 0,7·E_ruptura |
| H2 | Três correntes controláveis com conservação | \|ΣI_k\| < 10⁻⁶·I_T |
| H3 | Acoplamento eletrostático entre drenos é utilizável | matriz G_m com postos adequados |
| H4 | Convergência numérica do modelo de transporte | erro < 5 % contra referência |
| H5 | Vantagem mensurável sobre CMOS (área) | A_TVT ≤ 0,8·A_CMOS (exploratório) |
| H6 | Contribuição original (revisão de anterioridade) | pesquisa documentada antes de claim |

**Regra epistêmica do projeto:** a expressão exponencial I_k = I_T·exp(βv_k)/Σexp(βv_j)
é **especificação funcional de referência**, não resultado presumido — os resultados de
corrente devem sair de Poisson + transporte de cargas (DEVSIM/TCAD), nunca de função
imposta. Este projeto **não pressupõe originalidade** sem pesquisa de anterioridade e
**não declara vantagem sobre CMOS** sem evidências.

## Documentos

* `plano de pesquisa.pdf` — plano TVT-3C/N completo (16 páginas).
* `Projeto_Transistor_Trifasico_BioInspirado/transistor-trifasico-documento-desenvolvimento.md`
  — documento vivo de desenvolvimento (todo número novo é registrado lá, com data).
* `Projeto_Transistor_Trifasico_BioInspirado/documentacao/Dossie_Tecnico_Transistor_Trifasico.pdf`
* `Projeto_Transistor_Trifasico_BioInspirado/Workspace_OpenCode_Transistor_Trifasico/research/NEXT_STEPS.md`
  — estado real auditado e próximos passos.

## Como citar

Se este trabalho contribuir para a sua pesquisa, cite-o usando o arquivo
[`CITATION.cff`](CITATION.cff) (o GitHub exibe o botão **"Cite this repository"**
em *About*) ou a entrada BibTeX abaixo:

```bibtex
@software{santos2026tvt3c,
  author  = {dos Santos, Euz{\'e}bio Soares},
  title   = {Transistor Trif{\'a}sico de N{\'u}cleo Triangular Duplo
             Bio-Inspirado (TVT-3C): simula{\c c}{\~o}es DEVSIM/Gmsh
             e valida{\c c}{\~a}o de KPIs},
  version = {0.4.0},
  year    = {2026},
  url     = {https://github.com/ebiossanto/IA-RESEARCH-Transistor}
}
```
