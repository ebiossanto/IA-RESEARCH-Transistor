# Transistor Trifásico de Núcleo Triangular Duplo Bio-Inspirado — Documento de Desenvolvimento

**Projeto:** Transistor trifásico de núcleo triangular duplo (arquitetura Wankel / F₁-ATPase)
**Repositório:** https://github.com/ebiossanto/IA-RESEARCH-Transistor — commit `c731220` (17/12/2026)
**Documento criado em:** 17/12/2026 · **Natureza:** documento vivo de desenvolvimento, não veredito final
**Base:** leitura integral da análise de 17/12/2026 (`analise-ia-research-transistor.md`) e do repositório (concepção, modelos Python/Verilog-AMS/SPICE/C++, roteiro T-01..T-05, KPIs e logs). Nenhum código do repositório foi executado para este documento; os cálculos analíticos novos estão identificados como tal.
**Regra de uso:** este é o documento único de trabalho da ideia. Toda decisão, número novo ou mudança de hipótese deve ser registrada aqui, com data, antes de virar afirmação em qualquer outro lugar. Nada deste documento deve ser publicado ou enviado ao GitHub sem aprovação de Euzébio.

**Convenções epistêmicas usadas em todo o documento:**
- **[FATO]** — verificado nos arquivos do repositório ou por cálculo reproduzível a partir deles.
- **[LEITURA]** — interpretação fundamentada dos fatos; pode estar errada e deve ser testável.
- **[CONJECTURA]** — hipótese ainda sem suporte; não pode ser citada como resultado.
- **[DECISÃO]** — escolha pendente ou tomada por Euzébio, registrada com data.

---

## 1. A ideia em uma página

**Proposta.** Substituir a ponte inversora trifásica convencional (6 chaves + PWM + filtros) por um único componente de estado sólido: dois núcleos triangulares coaxiais (prisma equilátero de vértices arredondados, simetria rotacional C₃), defasados de 180° entre si — núcleo superior (*high-side*) e núcleo inferior (*low-side*). As três faces de cada núcleo acoplam aos canais das fases A, B e C. Um vetor de controle girante (V_x, V_y) — o "rotor" — modula a condutância de cada face segundo

$$G_{H,k}(\theta) = G_0 + \Delta G \cos(\theta - \alpha_k), \qquad G_{L,k}(\theta) = G_0 - \Delta G \cos(\theta - \alpha_k)$$

gerando diretamente três senoides defasadas de 120°, sem PWM. A rotação do vetor não é uniforme: dentro de cada setor de 120°, o ângulo avança em subpassos assimétricos **80° + 40°**, inspirados nos subpassos da F₁-ATPase, com a hipótese de que o segmento de 80° comuta suavemente (ZVS) e o de 40° concentra a transição. Invertendo o ângulo de carga δ, o mesmo componente operaria como retificador regenerativo (4 quadrantes), como a ATP sintase reverte entre síntese e hidrólise. A analogia mecânica é o motor Wankel birotor: três faces, *apex seals* ↔ *dead-time*/alívio dielétrico, dois rotores a 180° para balanceamento.

**Pela lente "sistemas sob restrição" (estrutura oculta inferível):**
- **Restrição:** simetria C₃ imposta pela geometria (três faces a 120°) + complementaridade high/low (o que um núcleo abre, o outro fecha: G_H,k + G_L,k = 2G₀) + perfil angular φ(u) monótono por setor.
- **Observável:** correntes e tensões de fase, módulo do vetor de Clarke |I_αβ|, THD, campo máximo E_max nos vértices, temperatura máxima T_max, variação ΔV do barramento DC, e — a partir deste documento — **eficiência total η** como observável principal.
- **Estrutura oculta buscada:** que a restrição geométrica C₃ + o perfil 80°+40° produzam, por si, senoides puras, comutação suave e reversibilidade — ordem trifásica e eficiência emergindo da forma, sem 6 gates, sem PWM, sem filtros LC pesados.
- **O que conta como fechamento:** demonstrar um mecanismo físico que realize G(θ) com perdas competitivas, ou demonstrar que o perfil 80°+40° como *lei de controle* sobre chaves reais produz vantagem mensurável. Mostrar que, *assumindo* G(θ) = G₀ ± ΔG·cos, a saída é senoidal **não** fecha nada: é a hipótese, não o resultado.

**Avaliações atuais (17/12/2026, da análise):** originalidade **7/10** (síntese C₃ + ponte dupla complementar + 80°+40° + reversibilidade é combinação incomum; elementos individuais são conhecidos e não há busca de anterioridade); relevância **4/10** (problema real e grande, mas já resolvido a 97–99% por PWM+SiC; nicho onde linearidade vale o preço ainda não declarado); importância no estado atual **3/10** (programa de pesquisa bem organizado; resultado ainda não — a métrica decisiva, eficiência, está ausente). Estas notas são do estado, não da ideia: enfrentado o gargalo de condução (§7.1), importância e relevância podem subir muito; não enfrentado, a ideia permanece metáfora bem simulada.

---

## 2. Definições — variáveis, parâmetros, operadores e símbolos

Toda fórmula deste documento usa somente os símbolos definidos aqui. Quando um arquivo do repositório usa outro nome para a mesma grandeza, o nome do arquivo é citado entre parênteses.

### 2.1 Geometria e controle

| Símbolo | Definição | Unidade / faixa atual |
|---|---|---|
| C₃ | Grupo de simetria rotacional de ordem 3 (rotações de 120°) do prisma triangular | — |
| k ∈ {0,1,2} | Índice da fase (A, B, C) | — |
| α_k = 2πk/3 | Ângulo da face k (0°, 120°, 240°) | rad |
| θ(t) | Ângulo instantâneo do vetor de controle girante ("rotor") | rad |
| V_x, V_y | Componentes ortogonais do vetor de controle aplicado ao gate (`gate_x`, `gate_y` no Verilog-AMS) | V |
| A_g = √(V_x²+V_y²) | Amplitude do vetor de controle (`ag`), saturada em V_th,max | V; V_th,max = 5 V |
| δ | Ângulo de carga: δ > 0 inversor (DC→AC), δ < 0 regenerativo (AC→DC) (`delta_fase`, `delta_carga_rad`) | rad |
| u ∈ [0,1) | Posição normalizada dentro do setor de 120°: u = (θ mod 2π/3)/(2π/3) | — |
| φ(u) | Perfil angular normalizado do setor: θ = (setor + φ(u))·(2π/3); φ(0)=0, φ(1)=1 | — |
| τ_s | Fração temporal do setor alocada ao subpasso de 80° (`split_t` no Python/C++; otimizado no T-02) | —; 0,55 inicial, 0,4582 ótimo |
| δ₁, δ₂ | Coeficientes de suavização senoidal do perfil φ nos subpassos de 80° e 40° (T-02) | —; 0,0419 e −0,0079 no ótimo |
| r_v | Raio de arredondamento dos vértices do triângulo de Reuleaux | µm; varredura prevista {5,15,30,50} |
| R_núcleo | Raio circunscrito do núcleo triangular | 110 µm (T-03) / ~2,2 mm (T-04) — **inconsistente, ver §8.4** |
| d_óxido | Espessura do dielétrico de gate (HfO₂ ou SiO₂) | 50 nm previsto no roteiro; **não modelado no T-03** |

### 2.2 Elétrica do modelo comportamental

| Símbolo | Definição | Unidade / valor atual |
|---|---|---|
| V_dc | Tensão do barramento DC (entre vdc_p e vdc_n; trilhos ±V_dc/2) | 48 V |
| G₀ | Condutância quiescente de polarização de cada canal (o termo que nunca desliga) | 1 S |
| ΔG | Amplitude de modulação da condutância (`dG`) | 0,95 S |
| m = ΔG/G₀ | Índice de modulação de condutância | 0,95 |
| G_H,k, G_L,k | Condutâncias dos canais high-side e low-side da fase k | S; G_H,k+G_L,k = 2G₀ |
| g_m | Transcondutância radial por face (Verilog-AMS: ΔG = g_m·A_g) | 0,2 S/V (`.va`); 0,4 S/V (Python, não usado) |
| C_rot | Capacitância parasita do núcleo girante (gate) | 15 pF |
| R_ds,on | Resistência de condução usada no Python para "potência dissipada" | 0,05 Ω — **inconsistente com G, ver §7.5** |
| R, L | Carga por fase (resistiva no Python; RL no T-01/T-05) | 10 Ω; 15 mH |
| V_k, I_k | Tensão e corrente da fase k | V, A |
| I_α, I_β, \|I_αβ\| | Componentes e módulo do vetor de Clarke das correntes | A |
| THD | Distorção harmônica total da corrente de fase (FFT) | % |
| f, ω=2πf | Frequência fundamental de saída e frequência angular | 60 Hz |
| P_carga | Potência média entregue à carga (3 fases) | W |
| P_cond | Potência média dissipada por condução nos 6 canais G | W |
| P_sw | Potência média de perdas dinâmicas de comutação | W |
| P_gate | Potência média para acionar o vetor de controle (C_rot e driver) | W — **nunca calculada** |
| η = P_carga/(P_carga+P_cond+P_sw+P_gate) | **Eficiência total** — métrica decisiva, ausente do repo | — |
| ε | Resíduo postulado de perda no segmento "ZVS" de 80°: S = ε·(ω/ω_ref)² | 0,02 (postulado, não derivado) |
| S_k | Fator de suavidade do evento de comutação k no modelo do T-02 | — |
| θ_k = 30°+60°k | Ângulos dos 6 eventos de comutação sincronizados ao rotor (T-02) | graus |
| J(τ_s,δ₁,δ₂) | Função objetivo do T-02: w₁·P_sw/P_sw,unif + w₂·THD + w₃·max\|d²θ/dt²\| | — |

### 2.3 FEM e térmica

| Símbolo | Definição | Unidade / valor atual |
|---|---|---|
| E_max | Campo elétrico máximo nos vértices arredondados (T-03) | 2,40×10⁵ V/m = 0,0024 MV/cm |
| E_face | Campo elétrico médio sobre a face plana | MV/cm |
| K_e = E_max/E_face | Fator de concentração de campo ("efeito de ponta"); critério do roteiro K_e ≤ 1,45 | **nunca calculado** |
| E_ruptura | Rigidez dielétrica: HfO₂ ≈ 5 MV/cm (limite de projeto 3,5 = 0,70·E_ruptura); SiO₂ ≈ 10 (limite 7,0) | MV/cm |
| T_max, T_j | Temperatura máxima do núcleo / de junção (T-04) | 55,62 °C medido; limites 125 °C (roteiro) / 150 °C (AGENTS) |
| P_diss | Potência dissipada assumida no modelo térmico | 1,35 W (0,675 W/núcleo) — **incompatível com §7.1** |
| h | Coeficiente de convecção no dissipador AlN | 500 W/m²K (roteiro) / 1.200 (executado) |
| ΔV | Variação da tensão do barramento em regeneração (T-05) | +0,022 V |

### 2.4 Régua externa (baseline)

| Referência | Valor | Papel neste documento |
|---|---|---|
| Inversor PWM SiC/GaN + SVPWM | η = 97–99%, THD de corrente < 2–5% com filtro pequeno | **A régua.** Qualquer afirmação de vantagem é medida contra isto, no mesmo ponto de operação |
| Conversores matriciais / multinível (NPC, flying capacitor, MMC) | Senoide por degraus, regeneração nativa, sem barramento intermediário | Já resolvem "4 quadrantes sem filtro pesado" com chaves reais |
| Amplificador linear classe A/AB trifásico | η de poucos % a ~50% teórico; linearidade máxima | É o que o modelo atual de fato descreve; nicho instrumentação/RF/áudio |

---

## 3. Hipóteses — o que precisa ser verdade para a ideia funcionar

Separadas por natureza. Cada hipótese tem um estado e um teste que a decide. Hipótese sem teste nomeado não entra em afirmação pública.

### 3.1 Hipóteses de mecanismo físico (o núcleo)

- **H1 [CONJECTURA]** Existe um mecanismo físico de canal semicondutor cuja condutância é modulada continuamente por um campo girante acoplado a três faces, realizando G₀ ± ΔG·cos(θ−α_k) com m = ΔG/G₀ ≈ 0,95. *Teste que decide:* nenhum ainda — exige proposta de estrutura (material, geometria de canal, eletrodos) e modelo TCAD ou literatura de dispositivo análogo. Hoje G(θ) é postulado nos três modelos (Python, Verilog-AMS, SPICE).
- **H2 [CONJECTURA]** O segmento de 80° do perfil produz comutação suave (ZVS) com resíduo ε = 2% da perda dura. *Teste:* derivar ε de capacitâncias e correntes reais (C_rot, C_oss, corrente no evento) ou medir em bancada com chaves reais (§10, E5). Hoje ε é um número digitado no script do T-02.
- **H3 [CONJECTURA, sob pressão]** O modo linear contínuo (canais sempre conduzindo, G₀ quiescente) pode operar sem dissipação proibitiva. *Estado:* o cálculo analítico da §7.1 mostra η ≈ 3,6% nos parâmetros do repo — H3, como formulada para potência genérica, está **refutada nos parâmetros atuais**; sobrevive apenas reformulada (nicho linear, ou G₀ adaptativo, ou modo chaveado — §9).
- **H4 [CONJECTURA]** A geometria triangular arredondada elimina/reduz o efeito de ponta dielétrico em relação a vértice vivo ou geometria circular equivalente. *Teste:* varredura r_v com K_e calculado e comparação explícita (§10, E4). Hoje há só um E_max absoluto numa geometria onde o risco não mora (§8.3).

### 3.2 Hipóteses de controle (testáveis já, sem dispositivo novo)

- **H5 [LEITURA, testável em bancada]** O perfil 80°+40° como lei de trajetória de um vetor de comando reduz perdas de comutação de uma ponte real em relação à trajetória uniforme, mantendo THD aceitável. *Teste:* ESP32/STM32 + ponte MOSFET discreta, medição de P_sw e THD nos dois perfis (§10, E5). É a hipótese com caminho mais curto para um fato físico.
- **H6 [LEITURA]** A inversão do perfil (40°+80°) em regeneração, já implementada no firmware C++, produz regeneração estável com rampa de δ (não degrau). *Teste:* simulação com rampa δ: +30°→−30° e, depois, bancada (§10, E3/E5).
- **H7 [CONJECTURA]** O perfil ótimo (τ_s, δ₁, δ₂) do T-02 é robusto a carga, frequência e desequilíbrio — não um ótimo de um único ponto. *Teste:* varreduras de sensibilidade (§10, E2).

### 3.3 Hipóteses de sistema

- **H8 [CONJECTURA]** Um único componente trifásico reduz custo/volume/complexidade frente a módulo IPM de 6 chaves + driver + filtro, no mesmo ponto de operação. *Teste:* só faz sentido após H1 ou H5; hoje não há BOM nem layout para comparar.
- **H9 [CONJECTURA, estacionada]** Extensões Fase V (lógica ternária Z₃, moduladores RF 6G). Sem nenhum arquivo de suporte; ficam fora do caminho crítico até H1/H5 decidirem. Registrar como ideia, não como plano.

---

## 4. Estado atual — demonstrado, afirmado, conjectura

### 4.1 O que o repositório contém [FATO]

1 commit (`c731220`, 17/12/2026), 2 pastas, ~55 arquivos, sem README na raiz, sem licença, sem CI, sem testes automatizados.
- `Projeto_Transistor_Trifasico_BioInspirado/` — concepção: simulador Python, modelo Verilog-AMS (`.va`), subcircuito SPICE (`.lib`), firmware C++ de controle, dossiê PDF (792 KB), plano de desenvolvimento Fases II–V, 4 figuras PNG.
- `Workspace_OpenCode_Transistor_Trifasico/` — execução: `AGENTS.md` com KPIs, roteiro mestre T-01..T-05, plano de execução com status, 2 scripts Julia, 2 geometrias Gmsh, 2 casos Elmer, bancada ngspice, scripts Python de pós-processamento, `resultados/etapa_01..05/` com CSVs, logs e campos VTU.
- Ferramentas e versões registradas (Julia 1.10.2, Gmsh 4.15.2, Elmer 26.1, ngspice 47) — rastreabilidade boa. Execução real: logs, varreduras (26 pontos de τ_s + 11 de δ₂), lições de implementação documentadas.
- **Não verificado:** interior do dossiê PDF e das figuras (binários); campos VTU conferidos só pelos CSVs de KPI. Se o dossiê contém a derivação de H1/H2 ou a eficiência, este documento deve ser corrigido — verificar é o passo E0 (§11).

### 4.2 Demonstrado [FATO, com a leitura correta]

| Etapa | Resultado registrado | O que ele realmente demonstra |
|---|---|---|
| T-01 Julia EDO+RL | THD 0,0822%; I_pico 1,912 A; ripple Clarke 1,47×10⁻⁴ A | Consistência numérica do modelo; THD baixo é tautológico (§7.2) |
| T-02 Optim.jl | τ_s=0,4582; δ₁=0,0419; δ₂=−0,0079; redução de P_sw 76,47%; THD 0,65% | Ótimo legítimo *dentro* de um modelo de perda postulado (§7.3) |
| T-03 Gmsh+Elmer 2D | E_max = 0,0024 MV/cm; malha 7.250 nós | Laplace num capacitor de ~140 µm a 15 V; não é o óxido de gate (§8.3) |
| T-04 Gmsh+Elmer 3D | T_max = 55,62 °C; 9.031 nós, 47.841 tetraedros | Térmica correta para 1,35 W num bloco mm — dissipação incompatível com o modelo elétrico (§7.1) |
| T-05 ngspice | V_bus 46,767 → 46,789 V; ΔV = +0,022 V | Sinal de regeneração no modelo comportamental, com degrau de δ |
| Modelos | `.va`, `.lib`, `.cir` mutuamente consistentes; firmware com inversão 40°+80° em regeneração | Engenharia de modelo bem-feita e reaproveitável |

### 4.3 Afirmado sem suporte [FATO que está afirmado; sem suporte nos arquivos]

1. **"THD de 37,19% para <0,01%"** (plano de continuidade): nenhuma simulação de meia-onda que gere 37,19% está no repo, nem o <0,01% (T-01 mediu 0,0822%). Números órfãos — corrigir ou apresentar as simulações.
2. **"Redução de perdas dinâmicas de 79,75%"** vs. **76,47%** do T-02: dois valores para a mesma afirmação.
3. **"Eliminando o efeito de ponta dielétrico"**: sem comparação vértice vivo × arredondado e sem K_e calculado (ficou "pendência opcional").
4. **KPIs "PASS"**: critérios definidos pelo próprio projeto, com margens de 2–3 ordens de grandeza (E_max 1.450× abaixo do limite; T_max ~70 °C abaixo; ΔV de 22 mV). KPI que não pode falhar não valida nada — redesenhar critérios que possam falhar (§9, caminho A; §11, E1).

### 4.4 Conjectura (não citar como resultado)

H1 (mecanismo físico de G(θ)), H2 (ZVS com ε=2%), H8 (vantagem de sistema), H9 (Z₃/RF 6G). E, após §7.1, H3 na forma original.

---

## 5. Acertos — o que está bem feito e deve ser preservado

1. **Concepção articulada.** A síntese C₃ geométrico + ponte dupla complementar + perfil 80°+40° + reversibilidade tipo ATPase é uma ideia com identidade própria, não uma colagem de buzzwords: cada analogia (Wankel, F₁-ATPase) mapeia para um elemento do modelo (faces, subpassos, inversão de δ). Isso é raro e é o ativo principal do projeto.
2. **Complementaridade correta.** G_H,k + G_L,k = 2G₀ resolve de fato o problema de meia-onda do núcleo simples: a saída é bipolar e o vetor de Clarke é estável por construção. A evolução núcleo simples → ponte dupla foi a decisão certa de arquitetura.
3. **Execução de simulação séria e reproduzível.** Roteiro T-01..T-05 fechado em um dia, com comandos documentados, versões registradas, CSVs de varredura, logs e lições de implementação (Fillet do Gmsh, numeração Elmer, Coordinate Scaling). Quem quiser refazer, refaz.
4. **Modelos em três linguagens consistentes.** Python, Verilog-AMS e SPICE descrevem o mesmo objeto; o firmware C++ já implementa o perfil e sua inversão regenerativa. Essa base é reaproveitável em qualquer dos caminhos da §9 — inclusive no de bancada, onde o firmware é literalmente o ponto de partida.
5. **Otimização bem-posta dentro do modelo.** O T-02 formula J(τ_s,δ₁,δ₂) multi-critério (perda, THD, aceleração angular) e encontra ótimo interior, não de fronteira — sinal de que o perfil tem graus de liberdade reais para explorar, mesmo que o modelo de perda precise ser refeito (§7.3).
6. **Registro de riscos honesto.** O plano de continuidade já nomeia o risco certo ("dissipação estática devido à corrente quiescente G₀ — impacto alto") e propõe mitigação (modo chaveado suave). O projeto sabia onde doía; faltou quantificar. Este documento quantifica (§7.1) e transforma a mitigação em caminho (§9).
7. **Ferramentas abertas.** Julia/Gmsh/Elmer/ngspice: custo zero, auditável, sem licença. Para um pesquisador independente, é a pilha certa.

---

## 6. Limitações — fronteiras do que o trabalho atual pode dizer

Limitação não é falha: é o perímetro honesto do que foi feito. Ultrapassar o perímetro em afirmações é que vira falha (§7).

1. **Modelo comportamental, não de dispositivo.** Não há semicondutor, canal, óxido fino, layout, processo de fabricação nem TCAD. Tudo o que se pode afirmar é sobre as equações postuladas, não sobre um componente.
2. **Sem hardware.** Nenhuma medição física de qualquer natureza. Todas as grandezas são simuladas; ε, G₀, ΔG, C_rot são entradas, não saídas.
3. **Um ponto de operação.** 48 V, 60 Hz, carga RL equilibrada de 10 Ω/15 mH. Sem varredura de frequência executada (Teste 1.2, 10 Hz–2 kHz, pendente), sem carga não-linear, sem desequilíbrio, sem falha de fase (cenários 2–3 do roteiro SPICE não executados), sem PMSM (Fase II prevista, não feita).
4. **Sem estado da arte.** Nenhuma referência bibliográfica em nenhum arquivo. Não se sabe, hoje, o que já existe de dispositivo de canal geométrico/rotativo, modulação vetorial com trajetória assimétrica ou ZVS por trajetória — logo, nem a originalidade 7/10 está ancorada.
5. **Escalas não reconciliadas.** T-03 em µm, T-04 em mm, T-01/T-05 em 48 V/1,9 A, Python implicando outra corrente (§7.5). Não existe ainda "o componente" com tamanho, tensão, corrente e dissipação únicos ligando as etapas.
6. **Critérios divergentes.** AGENTS.md vs. roteiro: THD <2% vs. <1%; T_max <150 vs. <125 °C; redução ≥70% vs. ≥75%. Sem dizer qual vale, "PASS" é ambíguo.
7. **Higiene de repositório.** Sem README/licença; 4 códigos duplicados byte a byte entre pastas; ~7 MB de binários FEM regeneráveis versionados; caminhos absolutos Windows nos scripts; `.lib` usa atan2/hypot que o próprio `.cir` admite não rodar em ngspice.

---

## 7. Falhas — erros e fragilidades que precisam de correção

Ordenadas por gravidade. As três primeiras são as que um revisor hostil usaria para encerrar a conversa; são também as mais úteis, porque cada uma aponta um caminho da §9.

### 7.1 [FATO, cálculo analítico] O gargalo: perdas de condução do modo linear — eficiência nunca calculada

Com os parâmetros do próprio repo (V_dc=48 V, G₀=1 S, ΔG=0,95 S, R=10 Ω/fase), a tensão de fase em regime é, por divisor nodal,

$$V_k = \frac{(G_{H,k}-G_{L,k})\,V_{dc}/2}{G_{H,k}+G_{L,k}+1/R} = \frac{\Delta G\, V_{dc} \cos(\theta-\alpha_k)}{2G_0+1/R}$$

com pico de 21,7 V e I_pico = 2,17 A. A potência entregue é P_carga ≈ **70,7 W** (3 fases). Mas os dois canais de cada fase conduzem sempre (G_H+G_L=2G₀), formando um divisor resistivo permanente entre +24 V e −24 V: a dissipação nos canais é P_cond ≈ **1,9×10³ W**. Eficiência de condução η ≈ **3,6%** — amplificador classe A: senoide pura ao preço de dissipar ~27× a potência útil. Contra a régua PWM+SiC de 97–99%, são ~94 pontos percentuais de desvantagem.

Agravantes internos:
- **η não é KPI em nenhuma etapa.** A métrica que decide a viabilidade está ausente do roteiro.
- O T-04 assume P_diss = 1,35 W — três ordens de grandeza abaixo dos ~1,9 kW que o modelo elétrico implica. Se a dissipação fosse a do modo linear, o bloco do T-04 vaporizaria; se for 1,35 W, a potência útil correspondente é ~0,05 W. Térmica e elétrica nunca foram acopladas num número.
- O P_sw otimizado no T-02 é 0,031 W (uniforme): otimizar 76% de quase nada ignorando o termo dominante (10³ W) é o erro clássico de fronteira de sistema.

**Leitura de desenvolvimento [LEITURA]:** isto não mata a ideia; mata uma *identidade* dela (dispositivo linear de potência genérica). As saídas são conhecidas da eletrônica de potência — chavear (classe D), polarizar adaptativamente (classe AB/envelope tracking), ou declarar nicho onde linearidade vale o preço. §9 transforma cada saída em caminho com critério.

### 7.2 [FATO] THD baixo tautológico

O modelo impõe V_k ∝ cos(θ−α_k): saída senoidal por definição, e corrente em carga RL linear alimentada por senoide é senoidal. O THD de 0,0822% mede resíduo numérico de integração e do perfil φ, não propriedade do dispositivo. Qualquer fonte senoidal ideal passa nesse teste. O teste que importa — G(θ) realizado por física com saturação, capacitâncias, não-linearidades, desequilíbrio de faces — não foi feito. **Correção:** THD só volta a ser KPI quando o modelo contiver uma fonte de distorção que possa falhar (não-linearidade de canal, erro de face, carga não-linear, perfil quantizado).

### 7.3 [FATO] A redução de 76,47% está embutida na hipótese ε=0,02

No T-02, o segmento de 80° recebe por decreto S = ε·(ω/ω_ref)² com ε=0,02, e os 6 eventos θ_k=30°+60°k caem 4 no segmento "ZVS". Com 2/3 dos eventos multiplicados por 0,02, redução de ~65–77% sai da aritmética, não da física. A otimização de (τ_s,δ₁,δ₂) é legítima dentro do modelo; o modelo assume o que precisava provar (alinhamento triangular ⇒ comutação suave). **Correção:** derivar ε (ou substituí-lo por modelo com C_oss/C_rot e corrente no evento) ou rebaixar a afirmação a hipótese H2 a testar em bancada.

### 7.4 [FATO] FEM correto, pergunta errada

- **T-03:** núcleo de raio 110 µm em invólucro de 250 µm, 15 V sobre ~140 µm de HfO₂ ⇒ E médio ≈ 0,001 MV/cm. O limite de ruptura só morde num óxido de gate de ~50 nm, onde 15 V já dão 3,0 MV/cm. A geometria simulada não é onde o risco existe: sem óxido fino, sem semicondutor, sem canal. E K_e nunca foi calculado, logo "eliminação do efeito de ponta" não foi demonstrada.
- **T-04:** cálculo térmico plausível para uma dissipação que o modelo elétrico não sustenta (§7.1); h executado (1.200) difere do roteiro (500) sem registro da troca.

### 7.5 [FATO] Inconsistências internas de número e fórmula

- Python: `I_k = (dG·Vdc·cos)/(2·G0 + 1/Rcarga)` produz I_pico = 21,7 A — é a fórmula da *tensão* de fase (§7.1) sem dividir por R; o correto nos mesmos parâmetros é 2,17 A (Julia: 1,912 A com RL). Fator ~11× entre arquivos do mesmo repo.
- Python: "potência dissipada" via (I_H²+I_L²)·R_ds,on com R_ds,on=0,05 Ω não corresponde à dissipação dos canais G (que é V²·G em cada canal). Dois modelos de perda incompatíveis coexistindo sem nota.
- Números órfãos e duplicados da §4.3 (37,19%, <0,01%, 79,75% vs. 76,47%); critérios AGENTS vs. roteiro divergentes (§6.6); escalas µm/mm e correntes não reconciliadas (§6.5).

### 7.6 [LEITURA] Ausência de baseline e de literatura

Nenhuma etapa modela o incumbente (PWM+SiC) no mesmo ponto de operação, e nenhum arquivo cita um artigo. Sem régua e sem estado da arte, toda afirmação de vantagem é incomparável e toda afirmação de novidade é não ancorada. Para mostrar a qualquer especialista, isto precisa ser corrigido antes (§9, caminho I).

---

## 8. O que a ideia tem de aproveitável mesmo se o dispositivo não existir

[LEITURA] Vale separar os ativos por portabilidade:

1. **O perfil 80°+40° como lei de trajetória** é independente do dispositivo: pode comandar uma ponte real amanhã, com o firmware C++ já escrito. Se H5 se confirmar em bancada, há um resultado publicável mesmo que H1 nunca exista.
2. **A formulação vetorial C₃** (comando por (V_x,V_y), complementaridade, inversão de δ) é uma linguagem de controle limpa para conversores trifásicos — comparável a SVPWM como *descrição*, e pode gerar variantes (§10).
3. **A pilha de simulação** (Julia+Elmer+ngspice, roteiro, KPIs) é reutilizável para qualquer conversor; o custo afundado é baixo e o aprendizado é transferível.
4. **A analogia bio-inspirada** tem valor de comunicação e de geração de hipóteses (subpassos, reversibilidade, estados Open/Loose/Tight ↔ setores) — desde que tratada como geradora de hipóteses testáveis, não como evidência.

---

## 9. Caminhos possíveis

Cada caminho: ideia, o que resolve, custo/esforço, critério de aceitação mensurável (que pode falhar), risco principal. Custo em tempo de Euzébio + bancada, não em dinheiro de laboratório — nenhum caminho abaixo exige fabricação de semicondutor, exceto onde dito.

### Caminho A — Fechar a Fase I com eficiência como KPI nº 1 (obrigatório, antes de todos)

- **Ideia:** calcular e registrar η total (condução + comutação + gate) do modelo atual, analiticamente e em simulação, com a baseline PWM+SiC ao lado no mesmo ponto (48 V, 60 Hz, ~70 W). Redesenhar os KPIs para critérios que possam falhar. Corrigir os números órfãos e a fórmula do Python.
- **Resolve:** transforma o gargalo de suspeita em número oficial do projeto; é o fechamento honesto da Fase I e a entrada de todos os outros caminhos.
- **Custo/esforço:** baixo — horas de cálculo e edição; nenhum hardware.
- **Critério de aceitação:** tabela η × ponto de operação publicada neste documento, com P_cond, P_sw, P_gate separados e baseline ao lado; números 37,19%/<0,01%/79,75% corrigidos ou removidos; fórmula de I_k corrigida.
- **Risco:** o número é feio (~3,6%). Risco real é não olhar para ele.

### Caminho B — Lei de controle 80°+40° sobre ponte real (ESP32 + MOSFETs) ⭐ caminho curto de validação física

- **Ideia:** abandonar (por ora) o dispositivo e testar H5: ponte trifásica discreta convencional comandada por trajetória vetorial com perfil 80°+40° vs. perfil uniforme vs. SVPWM clássico, mesma carga RL, medindo P_sw (ou η total), THD e temperatura das chaves. Firmware C++ existente é o ponto de partida; ESP32-S3/STM32G4 + 6 MOSFETs + drivers + carga RL de bancada.
- **Resolve:** decide se a assimetria bio-inspirada tem valor físico mensurável — a pergunta central da ideia — sem precisar inventar um semicondutor.
- **Custo/esforço:** médio — bancada de eletrônica de potência de baixa tensão (48 V), semanas de montagem/medição cuidadosa; reaproveita hardware que Euzébio já tem (ESP32, Arduino) + MOSFETs/drivers de prateleira.
- **Critério de aceitação:** η e THD medidos nos três perfis, mesmo ponto de operação, com incerteza declarada; sucesso = vantagem de η ou de THD do perfil 80°+40° além da incerteza, ou resultado negativo limpo e registrado (que também é fechamento).
- **Risco:** segurança de bancada (48 V DC, correntes de alguns ampères — gerenciável com fonte limitada e fusível); medição de P_sw é delicada — medir η total por balanço de potência é mais robusto.

### Caminho C — Modo chaveado por setor (classe D triangular)

- **Ideia:** manter a geometria/conceito C₃, mas operar os canais como chaves (G ∈ {0, G_max}) com trajetória 80°+40° decidindo *quando* comutar, em vez de modulação linear contínua. É a mitigação que o próprio plano já sugeria ("chaveamento suave fora da região ôhmica").
- **Resolve:** ataca diretamente P_cond: canal desligado não dissipa G₀; aproxima o conceito da física que faz PWM+SiC eficiente, mantendo a identidade geométrica/vetorial.
- **Custo/esforço:** médio em simulação (refazer modelo com G chaveado, dead-time, C_oss); alto se exigir dispositivo novo — mas pode ser simulado e até emulado com ponte discreta (funde-se com o caminho B).
- **Critério de aceitação:** η simulado ≥ 90% no ponto de referência com THD < 2% sem filtro pesado, ou demonstração de por que não.
- **Risco:** ao chavear, a ideia pode colapsar em "SVPWM com outro nome" — a diferenciação precisa ser nomeada (trajetória? geometria? comando vetorial analógico?) ou a originalidade cai.

### Caminho D — Polarização adaptativa de G₀ (classe AB / envelope tracking)

- **Ideia:** manter modo linear, mas fazer G₀ seguir a envoltória da demanda: G₀(θ) mínimo necessário, ou G₀ modulado por setor (alto só onde a fase entrega potência). Análogo a classe AB (bias baixo) e envelope tracking em RF.
- **Resolve:** reduz P_cond sem abandonar a senoide "pura por construção"; quantifica quanto da ineficiência é bias e quanto é estrutural.
- **Custo/esforço:** baixo em simulação (varredura analítica de G₀ e de leis G₀(θ)); médio em qualquer realização.
- **Critério de aceitação:** curva η × THD parametrizada por lei de bias, com ótimo identificado; se η_max linear ficar < 50% com THD aceitável, declarar que linear não compete em potência e migrar para B/C/F.
- **Risco:** distorção de crossover ao reduzir bias — é exatamente o que a curva η×THD deve revelar.

### Caminho E — Mecanismo físico para G(θ) (o dispositivo, caminho longo)

- **Ideia:** propor estrutura concreta que realize H1: por exemplo, canal segmentado em 3 setores com gates setoriais (na prática, 6 transistores integrados em arranjo triangular com comando vetorial), dispositivo MEMS/eletrostático, ou canal GaN/SiC com eletrodo de campo girante. Modelar com TCAD aberto ou modelo compacto derivado de física de canal, não postulado.
- **Resolve:** é o único caminho que fecha a ideia original como *componente*.
- **Custo/esforço:** alto — meses de estudo de dispositivos, sem garantia; fabricação fora de alcance individual, logo o fechamento seria teórico/TCAD + proposta.
- **Critério de aceitação:** modelo compacto derivado (não postulado) prevendo G(θ, V_ds, T) com parâmetros de material reais, e η projetado competitivo ou nicho justificado.
- **Risco:** descobrir que o mecanismo é, no fundo, 6 MOSFETs com layout triangular — o que pode ser um resultado honesto e até útil (integração), mas muda a afirmação.

### Caminho F — Declarar nicho linear (instrumentação / RF / acionamento de precisão)

- **Ideia:** aceitar η baixo e mirar onde linearidade pura, ausência de EMI de chaveamento e reversibilidade valem mais que eficiência: fonte trifásica de laboratório, acionamento piezo/precisão, modulador vetorial RF, excitador de motores sem ruído de PWM.
- **Resolve:** relevância 4/10 sobe se o nicho for real e nomeado com números (quem paga η=10% por THD=0,01% e zero EMI?).
- **Custo/esforço:** baixo-médio — pesquisa de aplicação e requisitos; simulação nos pontos do nicho.
- **Critério de aceitação:** um caso de uso nomeado com requisitos quantitativos que o modelo atual já atende melhor que a alternativa, ou abandono declarado do nicho.
- **Risco:** nicho imaginário. Exige contato com usuário real ou literatura de aplicação, não só plausibilidade.

### Caminho G — Híbrido multinível triangular

- **Ideia:** dois ou mais núcleos/níveis empilhados (análogo a NPC/flying capacitor) gerando degraus senoidais com comando vetorial C₃, regeneração nativa.
- **Resolve:** eficiência de chaveamento com THD baixo sem filtro, mantendo identidade geométrica.
- **Custo/esforço:** médio em simulação; funde-se parcialmente com C.
- **Critério de aceitação:** η e THD simulados vs. NPC convencional no mesmo ponto.
- **Risco:** complexidade cresce e a diferenciação encolhe; só após B/C darem sinal.

### Caminho H — Modelo físico mínimo e FEM na pergunta certa

- **Ideia:** refazer T-03 com óxido de gate de 50 nm e varredura r_v calculando K_e; acoplar P_diss do modelo elétrico ao T-04; reconciliar escalas num único conjunto (tamanho, V, I, P) ligando T-01→T-05.
- **Resolve:** H4 e a credibilidade multifísica; sem isso, FEM não entra em nenhuma afirmação.
- **Custo/esforço:** baixo-médio — geometrias e scripts já existem.
- **Critério de aceitação:** K_e(r_v) tabulado com comparação vértice vivo; T_max recalculado com P_diss acoplado; tabela única de parâmetros do componente.
- **Risco:** baixo; é trabalho de fechamento, não de descoberta. Não fazer antes de A.

### Caminho I — Anterioridade e estado da arte

- **Ideia:** busca bibliográfica e de patentes: dispositivos de canal geométrico/rotativo, modulação vetorial com trajetória assimétrica, ZVS por trajetória, amplificadores lineares trifásicos, conversores bio-inspirados.
- **Resolve:** ancora originalidade, evita reinventar, encontra a régua certa e possíveis aliados/citações.
- **Custo/esforço:** baixo — horas de busca e leitura; pode ser delegado.
- **Critério de aceitação:** seção de referências com o que existe, o que é igual, o que é diferente — mesmo que a conclusão seja "a trajetória assimétrica já foi proposta por X".
- **Risco:** encontrar anterioridade forte. Melhor saber agora.

---

## 10. Novas ideias derivadas (para desenvolver, não para afirmar)

Geradas a partir das falhas e dos ativos. Cada uma é [CONJECTURA] até ganhar teste.

1. **Bias G₀(θ) setorial mínimo:** G₀ alto só no setor em que a fase entrega potência; nos outros, bias quase zero. Combina D com a geometria C₃ — a forma decide onde gastar bias.
2. **Dead-zone programável tipo apex seal:** intervalo angular de G≈0 entre núcleos, análogo ao dead-time, dimensionado pela analogia Wankel — e medido o custo em THD.
3. **Ressonância assistida (ZVS de verdade):** indutor ressonante pequeno + capacitâncias de saída fazendo a transição no segmento de 40°, com o perfil 80°+40° posicionando o evento onde a corrente ajuda. Transforma ε postulado em mecanismo calculável (H2 vira derivação).
4. **Perfil otimizado por carga, não fixo:** (τ_s,δ₁,δ₂) como função de (carga, f, δ) via tabela ou aprendizado online — a F₁-ATPase também adapta o passo à carga (torque). Fecha o ciclo bio-inspirado com conteúdo técnico.
5. **Realimentação Clarke:** fechar malha sobre |I_αβ| e fase, corrigindo assimetria de faces por LUT (mitigação já prevista no plano) — transforma defeito de fabricação em calibração.
6. **Interleaving de dois núcleos defasados:** dois componentes (ou dois pares) com θ defasado para cancelar harmônicos selecionados — análogo a birotor balanceado, agora com função espectral.
7. **Tolerância a falha de fase:** com comando vetorial, reconfigurar (V_x,V_y) para operar bifásico degradado — teste que o roteiro previa e não executou; pode ser diferencial real.
8. **DAC de potência vetorial:** tratar (V_x,V_y) como entrada analógica de um conversor D/A de potência trifásico — ponte conceitual para instrumentação (caminho F) e para modulador RF (H9 estacionada).
9. **Estados Open/Loose/Tight como máquina de estados:** mapear os três estados da β-subunidade para três regimes de canal por setor (bloqueado/linear/chaveado) — híbrido C+D com nome e estrutura, em vez de escolha binária linear × chaveado.
10. **Métrica nova de projeto:** substituir KPIs que não falham por uma fronteira de Pareto η × THD × EMI, sempre com a baseline PWM+SiC plotada no mesmo gráfico. Toda afirmação futura nasce nessa figura.

---

## 11. Experimentos propostos, em ordem

Ordem = dependência e custo crescente. Não pular para FEM/hardware antes de E1. Cada experimento registra resultado neste documento, inclusive negativo.

- **E0 — Verificar o dossiê PDF.** Ler o interior do `Dossie_Tecnico_Transistor_Trifasico.pdf` e das figuras; se contiver derivação de H1/H2 ou eficiência, corrigir §4/§7. *Aceitação:* nota datada aqui dizendo o que o dossiê contém e o que muda.
- **E1 — Eficiência total e baseline (caminho A).** η analítico e simulado do modelo atual; P_cond/P_sw/P_gate separados; baseline PWM+SiC no mesmo ponto; corrigir I_k, números órfãos e critérios divergentes. *Aceitação:* tabela η × ponto de operação + figura Pareto inicial (§10.10).
- **E2 — Sensibilidade do ótimo (H7).** Varrer carga, f e δ em torno do ótimo do T-02; medir quanto (τ_s,δ₁,δ₂) e a redução sobrevivem. *Aceitação:* mapa de robustez ou declaração de ótimo pontual.
- **E3 — Regeneração com rampa e falha de fase (H6).** δ: +30°→−30° em rampa no ngspice; falha da fase C; carga desequilibrada. *Aceitação:* ΔV, picos L·di/dt no dwell de 40° e comportamento pós-falha registrados.
- **E4 — FEM na pergunta certa (caminho H, H4).** Óxido 50 nm, varredura r_v, K_e com comparação; térmica com P_diss acoplado de E1; escalas reconciliadas. *Aceitação:* K_e(r_v) e T_max acoplado tabelados.
- **E5 — Bancada da lei de controle (caminho B, H5).** ESP32/STM32 + ponte MOSFET discreta, 48 V, carga RL: perfis uniforme × 80°+40° × SVPWM, η por balanço de potência, THD, temperatura. *Aceitação:* comparação medida com incerteza; resultado positivo ou negativo limpo, registrado.
- **E6 — Bias adaptativo em simulação (caminho D).** Leis G₀(θ) e G₀(envelope); curva η×THD. *Aceitação:* η_max linear quantificado; decisão linear × chaveado com número.
- **E7 — Modo chaveado por setor em simulação (caminho C).** G chaveado com dead-time e C_oss; η e THD vs. baseline. *Aceitação:* η ≥ 90% e THD < 2% ou refutação registrada.
- **E8 — Anterioridade (caminho I).** Busca bibliográfica/patentes; seção de referências. Pode correr em paralelo a E1–E7. *Aceitação:* tabela igual/diferente vs. estado da arte.
- **E9 — Mecanismo físico (caminho E, H1).** Só se E5/E7 derem sinal: proposta de estrutura + modelo compacto derivado/TCAD. *Aceitação:* G(θ,V_ds,T) derivado de física, não postulado.
- **E10 — Nicho ou híbrido (caminhos F/G).** Só com E1+E5+E8 na mão: caso de uso nomeado ou multinível simulado vs. NPC.

---

## 12. Decisão de identidade pendente [DECISÃO]

A pergunta que organiza todo o resto, para Euzébio decidir com E1 na mão (não antes):

| | **Identidade 1 — Dispositivo linear de nicho** | **Identidade 2 — Lei de controle 80°+40° sobre ponte real** |
|---|---|---|
| O que a ideia é | Um componente novo (núcleo triangular, G(θ) físico) operando linear, para onde linearidade/EMI zero valem o preço | Um algoritmo de trajetória vetorial assimétrica comandando chaves convencionais |
| Hipótese crítica | H1 + H3 reformulada (nicho) | H5 |
| Validação | TCAD/modelo derivado; fabricação fora de alcance | Bancada ESP32+MOSFETs, semanas |
| Régua | Amplificador linear trifásico; fonte de laboratório | SVPWM/PWM+SiC no mesmo ponto |
| Originalidade se der certo | Alta (componente) | Média (controle), mas resultado real e citável |
| Risco principal | Mecanismo não existir ou ser 6 MOSFETs disfarçados | Vantagem não aparecer na medição |
| Ativos reaproveitados | Geometria, FEM, modelos | Firmware C++, perfil otimizado, formulação vetorial |

**Recomendação registrada [LEITURA]:** executar E1 já; em seguida E5 (identidade 2) como teste físico barato da assimetria, sem abandonar a identidade 1 como horizonte — o resultado de E5 informa as duas. Decisão formal de identidade só depois de E1+E5. H9 (Z₃/RF) estacionada até lá.

---

## 13. Próximos passos imediatos

1. **E0** — verificar o dossiê PDF e registrar aqui o que ele contém.
2. **E1** — eficiência total + baseline + correção dos números órfãos e da fórmula de I_k; η vira KPI nº 1. (Sem isso, nenhum outro passo fecha nada.)
3. **E8 em paralelo** — anterioridade e referências.
4. **Preparar E5** — lista de bancada (ponte MOSFET 48 V, drivers, carga RL, medição de potência) e protocolo de comparação dos três perfis, para aprovação antes de montar.
5. **Higiene mínima do repo** (quando Euzébio aprovar mexer): README com tese e estado honesto, remover duplicatas/binários, caminhos relativos, critérios únicos. Nada é enviado ao GitHub sem aprovação dele.
6. **Registrar toda decisão neste documento** com data, na seção correspondente — documento vivo, uma única fonte de verdade do desenvolvimento.

---

## 14. Registro de decisões e mudanças

| Data | Decisão / mudança | Quem |
|---|---|---|
| 17/12/2026 | Criado este documento único de desenvolvimento, a partir da análise do repositório; gargalo de condução nomeado; eficiência total promovida a KPI nº 1; decisão de identidade (§12) deixada pendente até E1+E5 | Euzébio (pedido) / Valéria (redação) |

---

*Fim do documento. Próxima atualização esperada: resultado de E0/E1.*
