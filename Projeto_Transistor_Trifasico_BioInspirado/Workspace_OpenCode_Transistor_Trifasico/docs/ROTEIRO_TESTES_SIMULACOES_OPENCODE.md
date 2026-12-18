# Plano Mestre de Desenvolvimento, Arquitetura de Ferramentas e Roteiro de Testes para OpenCode
## Projeto: Transistor Trifásico de Núcleo Triangular Duplo Bio-Inspirado (Wankel / F₁-ATPase)

---

### 1. Visão Geral da Arquitetura Computacional (OpenCode Toolchain)
Este documento orienta o agente **OpenCode** (em conjunto com ferramentas open-source de linha de comando) na execução sistemática de testes multifísicos, validação matemática e otimização paramétrica do componente.

| Camada de Simulação | Ferramenta / Software | Papel no Projeto | Entradas / Saídas Principais |
| :--- | :--- | :--- | :--- |
| **1. Modelagem Dinâmica, Espectral & Otimização** | **Julia** (`DifferentialEquations.jl`, `FFTW.jl`, `Optim.jl`) | Resolver EDOs rígidas do sistema trifásico acoplado a cargas RL/PMSM, otimizar o fator de assimetria $\tau_s$ (80°+40°) e calcular FFT/THD e Clarke ($\alpha\beta$). | Entrada: Parâmetros elétricos e $\tau_s$.<br>Saída: Séries temporais `.csv`, espectro FFT e $\tau_s$ ótimo. |
| **2. Geometria Paramétrica e Geração de Malha** | **Gmsh** (`.geo` / API Python/Julia) | Construir a geometria 2D/3D do prisma triangular de Reuleaux com raio de arredondamento $r_v$ parametrizado e refinar a malha nos vértices. | Entrada: $R_{\text{núcleo}}, r_v, d_{\text{óxido}}$.<br>Saída: Malha estruturada `.msh` e `.unv`. |
| **3. Elementos Finitos Eletrostáticos & Térmicos** | **Elmer FEM** (`ElmerGrid`, `ElmerSolver`) + **CalculiX** (`ccx`) | Calcular a distribuição do campo elétrico $\vec{E}(x,y,z)$ nos vértices (efeito de ponta), capacitâncias parasitas e mapa de temperatura $T(x,y,z)$ na ponte dupla. | Entrada: Malha `.msh` + arquivo `.sif`.<br>Saída: Campos `.vtu` (ParaView) e $E_{\max}, T_{\max}$. |
| **4. Simulação de Circuitos e Frenagem Regenerativa** | **Ngspice** (`.cir` / `.lib`) & **OpenModelica** | Testar o subcircuito comportamental em 4 quadrantes (inversor DC$\rightarrow$AC e retificador AC$\rightarrow$DC) sob transientes de carga e falhas de fase. | Entrada: Netlist `.cir` + sinais gate.<br>Saída: Formas de onda e balanço energético. |
| **5. Emulação de Firmware Embarcado (HIL)** | **GCC / PlatformIO** (`C++`) + **Verilator** | Compilar e testar a latência de ciclo do controlador DSP (`controle_bio_assimetrico_dsp.cpp`) e validar o modelo Verilog-AMS. | Entrada: Código C++ / `.va`.<br>Saída: Relatório de ciclos de CPU e jitter. |

---

### 2. Estrutura de Diretórios do Workspace OpenCode
Ao inicializar o ambiente no terminal, o agente OpenCode deve manter a seguinte hierarquia isolada:

```text
projeto_transistor_trifasico/
├── AGENTS.md                                  # Instruções e KPIs obrigatórios do agente
├── docs/
│   └── ROTEIRO_TESTES_SIMULACOES_OPENCODE.md  # Este roteiro mestre
├── scripts_julia/
│   ├── 01_dinamica_clarke_thd.jl              # EDOs acopladas, Clarke e FFT
│   └── 02_otimizacao_assimetria_atpase.jl     # Otimização de tau_s (80°+40°)
├── fem_gmsh_elmer/
│   ├── nucleo_triangular_reuleaux.geo         # Geometria paramétrica Gmsh
│   ├── eletrostatica_vertices.sif             # Caso Elmer FEM: Campo Elétrico
│   └── termica_ponte_dupla.sif                # Caso Elmer FEM: Dissipação Térmica
├── spice_circuitos/
│   ├── transistor_trifasico_duplo.lib         # Subcircuito comportamental
│   └── bancada_4quadrantes_rl.cir             # Testbench Inversor + Regeneração
└── resultados/                                # Logs, CSVs, VTU e gráficos gerados
```

---

### 3. Roteiro Sequencial de Testes e Simulações (Protocolo de Validação)

#### Etapa 1: Validação Dinâmica e Espectral em Julia (Modelo Acoplado RL / PMSM)
- **Objetivo:** Substituir a carga puramente resistiva inicial por uma carga indutiva trifásica ($R = 10\,\Omega$, $L = 15\text{ mH}$) e verificar o comportamento da Ponte Dupla Complementar.
- **Comando de Execução:** `julia scripts_julia/01_dinamica_clarke_thd.jl`
- **Testes a Realizar:**
  1. **Teste 1.1 (Regime Permanente Senoidal):** Medir amplitude, defasagem exata ($120^\circ \pm 0,05^\circ$), THD da corrente de fase e *ripple* do módulo de Clarke $\|\vec{I}_{\alpha\beta}\|$.
  2. **Teste 1.2 (Varredura de Frequência):** Executar varredura de $10\text{ Hz}$ a $2\text{ kHz}$ para mapear a atenuação natural causada pela capacitância parasita do gate rotativo ($C_{\text{rot}}$).
- **Critério de Aprovação:** $\text{THD} < 1,0\%$ em $60\text{ Hz}$ e erro de ortogonalidade Clarke $< 10^{-6}$.

#### Etapa 2: Otimização Matemática da Assimetria Bio-Inspirada ($80^\circ + 40^\circ$) em Julia
- **Objetivo:** Utilizar otimização não-linear (`Optim.jl` — método Nelder-Mead / BFGS) para encontrar o ponto de divisão temporal $\tau_s \in [0,45; 0,70]$ e os coeficientes de suavização $(\delta_1, \delta_2)$ que minimizam a função objetivo multi-critério:
  $$J(\tau_s, \delta_1, \delta_2) = w_1 \cdot \frac{P_{\text{sw}}}{P_{\text{sw, unif}}} + w_2 \cdot \text{THD}(\tau_s) + w_3 \cdot \max\left|\frac{d^2\theta}{dt^2}\right|$$
- **Comando de Execução:** `julia scripts_julia/02_otimizacao_assimetria_atpase.jl`
- **Critério de Aprovação:** Encontrar ponto ótimo de Pareto com redução de perda de chaveamento $\ge 75\%$ mantendo $\text{THD} < 2,0\%$.

#### Etapa 3: Análise Eletrostática 2D/3D nos Vértices Arredondados (Gmsh + Elmer FEM)
- **Objetivo:** Avaliar o **Efeito de Ponta** nos três vértices do núcleo triangular de Reuleaux e determinar o raio de curvatura mínimo seguro $r_v$.
- **Comandos de Execução:**
  ```bash
  gmsh -2 fem_gmsh_elmer/nucleo_triangular_reuleaux.geo -o fem_gmsh_elmer/malha.msh
  ElmerGrid 14 2 fem_gmsh_elmer/malha.msh -autoclean
  ElmerSolver fem_gmsh_elmer/eletrostatica_vertices.sif
  ```
- **Varredura Paramétrica:** Testar $r_v \in \{5\,\mu\text{m}, 15\,\mu\text{m}, 30\,\mu\text{m}, 50\,\mu\text{m}\}$ sob tensão de gate $V_g = 15\text{ V}$ e espessura de óxido $\text{HfO}_2$ de $50\text{ nm}$.
- **Critério de Aprovação:** Identificar o menor raio $r_v$ onde o fator de concentração de campo $K_e = E_{\max} / E_{\text{face}}$ seja $\le 1,45$ e $E_{\max} < 3,5\text{ MV/cm}$.

#### Etapa 4: Análise Térmica Acoplada da Ponte Triangular Dupla (Elmer FEM / CalculiX)
- **Objetivo:** Simular o aquecimento estacionário e transiente do empilhamento coaxial (*High-Side* + *Low-Side*) dissipando $P_{\text{diss}}$ calculada nas Etapas 1 e 2.
- **Condições de Contorno:** Substrato inferior acoplado a dissipador de Nitreto de Alumínio (AlN, $k = 170\text{ W/m}\cdot\text{K}$) com convecção forçada ($h = 500\text{ W/m}^2\cdot\text{K}$, $T_{\text{amb}} = 40^\circ\text{C}$).
- **Critério de Aprovação:** Temperatura máxima no núcleo central $T_{\max} < 125^\circ\text{C}$ (margem de segurança de $25^\circ\text{C}$ abaixo do limite do silício/SiC).

#### Etapa 5: Simulação de Circuitos e Frenagem Regenerativa em 4 Quadrantes (Ngspice)
- **Objetivo:** Validar a reversibilidade energética inspirada na ATP Sintase em nível de circuito elétrico completo.
- **Comando de Execução:** `ngspice -b spice_circuitos/bancada_4quadrantes_rl.cir -o resultados/spice_4quadrantes.log`
- **Cenários de Teste:**
  1. **$t \in [0; 50\text{ ms}]$ (Modo Inversor, $\delta = +30^\circ$):** Alimentar carga trifásica ativa a partir do barramento DC ($48\text{ V}$).
  2. **$t \in [50; 100\text{ ms}]$ (Transição Suave, $\delta: +30^\circ \rightarrow -30^\circ$):** Inverter o ângulo de fase sem interromper a corrente e observar a recarga do capacitor de barramento DC ($C_{\text{DC}} = 2200\,\mu\text{F}$) pela energia cinética/indutiva da carga.
  3. **$t \in [100; 150\text{ ms}]$ (Injeção de Falha — Abertura da Fase C):** Verificar se as fases A e B mantêm operação segura sem sobretensão destrutiva no núcleo.

---

### 4. Matriz de Rastreabilidade de Artefatos
| ID Teste | Script / Arquivo | Ferramenta | Métrica Alvo | Status |
| :--- | :--- | :--- | :--- | :--- |
| **T-01** | `scripts_julia/01_dinamica_clarke_thd.jl` | Julia | $\text{THD} < 1,0\%$ (carga RL) | Pronto p/ Execução |
| **T-02** | `scripts_julia/02_otimizacao_assimetria_atpase.jl` | Julia (`Optim.jl`) | Redução $P_{\text{sw}} \ge 75\%$ | Pronto p/ Execução |
| **T-03** | `fem_gmsh_elmer/nucleo_triangular_reuleaux.geo` | Gmsh + Elmer FEM | $E_{\max} < 3,5\text{ MV/cm}$ | Pronto p/ Execução |
| **T-04** | `fem_gmsh_elmer/termica_ponte_dupla.sif` | Elmer FEM | $T_{\max} < 125^\circ\text{C}$ | Template Configurado |
| **T-05** | `spice_circuitos/bancada_4quadrantes_rl.cir` | Ngspice | Reversão $\Delta V_{\text{DC}} > 0$ | Pronto p/ Execução |
