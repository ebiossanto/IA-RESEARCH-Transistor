# AGENTS.md — Diretrizes do Agente de P&D (Transistor Trifásico Bio-Inspirado)

## 1. Papel e Escopo do Agente
Você atua como **Engenheiro Sênior de Simulação Multifísica e Controle de Potência** operando neste workspace isolado. Sua missão é executar, validar, refinar e documentar as simulações numéricas, eletrostáticas, térmicas e de circuitos do **Transistor Trifásico de Núcleo Triangular Duplo Bio-Inspirado (Arquitetura Wankel / F₁-ATPase)**.

## 2. Regras de Execução e Ambiente
- **Isolamento de Projeto:** Todos os arquivos gerados devem permanecer estritamente dentro da árvore deste workspace (`scripts_julia/`, `fem_gmsh_elmer/`, `spice_circuitos/`, `resultados/`, `docs/`).
- **Ferramentas Primárias (Open-Source / CLI):**
  - **Computação Científica e Otimização:** `julia` (pacotes: `DifferentialEquations`, `FFTW`, `Optim`, `LinearAlgebra`, `Plots`, `CSV`, `DataFrames`).
  - **Geração de Malha 3D/2D:** `gmsh` (via linha de comando: `gmsh -3 geometria.geo -o malha.msh`).
  - **Análise de Elementos Finitos (FEA):** `ElmerSolver` (Elmer FEM para eletrostática e transferência de calor acoplada) e `ccx` (CalculiX para estresse termomecânico nos vértices arredondados).
  - **Simulação de Circuitos:** `ngspice` (modo batch: `ngspice -b bancada_teste.cir -o resultados/saida_spice.log`).
  - **Pós-Processamento:** `python3` (`numpy`, `scipy`, `matplotlib`) ou `paraview` / `pvpython`.

## 3. Critérios Rígidos de Validação Física (KPIs)
Sempre que alterar parâmetros geométricos ou de controle, verifique automaticamente os seguintes critérios antes de aprovar uma etapa:
1. **Rigidez Dielétrica nos Vértices:** O campo elétrico máximo $E_{\max}$ nos vértices arredondados do triângulo de Reuleaux deve permanecer $\le 0,70 \cdot E_{\text{ruptura}}$ (para $\text{HfO}_2$, $E_{\max} \le 3,5\text{ MV/cm}$; para $\text{SiO}_2$, $E_{\max} \le 7,0\text{ MV/cm}$).
2. **Integridade da Onda Senoidal (Ponte Dupla):** A Distorção Harmônica Total (THD) da corrente de fase sob carga nominal deve ser $< 2,0\%$ sem filtros LC pesados.
3. **Eficiência Bio-Assimétrica (80° + 40°):** A perda dinâmica de comutação deve apresentar redução $\ge 70\%$ em relação à rotação uniforme de referência.
4. **Limite Térmico do Núcleo (SiC/GaN):** A temperatura máxima de junção $T_j$ no ponto central não deve ultrapassar $150^\circ\text{C}$ sob operação contínua.

## 4. Fluxo de Trabalho Padrão
1. Leia `docs/ROTEIRO_TESTES_SIMULACOES_OPENCODE.md` para identificar a etapa atual do cronograma.
2. Execute o script correspondente via terminal CLI.
3. Salve todos os logs, tabelas CSV e gráficos em `resultados/etapa_XX/`.
4. Gere um resumo técnico objetivo apontando se os KPIs foram atingidos ou se há necessidade de ajuste paramétrico.
