# ==============================================================================
# T-01: Simulação Dinâmica Trifásica (Carga Indutiva RL) e Transformada de Clarke
# Projeto: Transistor Trifásico de Núcleo Triangular Duplo Bio-Inspirado
# ==============================================================================
using DifferentialEquations
using FFTW
using LinearAlgebra
using Statistics
using Printf

struct ParametrosTrifasicos
    Vdc::Float64
    freq::Float64
    G0::Float64
    dG::Float64
    R_carga::Float64
    L_carga::Float64
    split_t::Float64
    modo_assimetrico::Bool
end

function angulo_gate(t::Float64, p::ParametrosTrifasicos)
    omega = 2.0 * pi * p.freq
    theta_lin = mod(omega * t, 2.0 * pi)
    if !p.modo_assimetrico
        return theta_lin
    end
    sector_size = 2.0 * pi / 3.0
    setor = floor(theta_lin / sector_size)
    u = mod(theta_lin, sector_size) / sector_size
    ang_80 = 80.0 / 120.0
    if u < p.split_t
        r = u / p.split_t
        phi = ang_80 * r - 0.04 * sin(2.0 * pi * r)
    else
        r = (u - p.split_t) / (1.0 - p.split_t)
        phi = ang_80 + (1.0 - ang_80) * r - 0.03 * sin(2.0 * pi * r)
    end
    return (setor + phi) * sector_size
end

function sistema_rl_trifasico!(du, u, p::ParametrosTrifasicos, t)
    # u = [Ia, Ib, Ic]
    theta = angulo_gate(t, p)
    for k in 1:3
        alpha_k = 2.0 * pi * (k - 1) / 3.0
        cos_val = cos(theta - alpha_k)
        # Tensão equivalente de Thévenin na saída da ponte triangular dupla
        V_eq = (p.dG * p.Vdc / (2.0 * p.G0)) * cos_val
        R_eq = p.R_carga + 1.0 / (2.0 * p.G0)
        du[k] = (V_eq - R_eq * u[k]) / p.L_carga
    end
end

function calcular_thd(sinal::Vector{Float64}, fs::Float64, f_fund::Float64)
    N = length(sinal)
    spec = abs.(rfft(sinal .- mean(sinal)))
    freqs = rfftfreq(N, fs)
    idx_f = argmin(abs.(freqs .- f_fund))
    V1 = spec[idx_f]
    harm = sqrt(sum(spec[(2*idx_f):idx_f:end] .^ 2))
    return (harm / V1) * 100.0
end

# Execução da Bancada T-01
p_sim = ParametrosTrifasicos(48.0, 60.0, 1.0, 0.95, 10.0, 0.015, 0.55, false)
u0 = [0.0, 0.0, 0.0]
tspan = (0.0, 0.15) # 9 ciclos de 60 Hz
fs = 20000.0
prob = ODEProblem(sistema_rl_trifasico!, u0, tspan, p_sim)
sol = solve(prob, Tsit5(), saveat=1.0/fs)

# Analisar últimos 3 ciclos (regime permanente)
idx_ss = findall(t -> t >= 0.10, sol.t)
Ia = [sol.u[i][1] for i in idx_ss]
Ib = [sol.u[i][2] for i in idx_ss]
Ic = [sol.u[i][3] for i in idx_ss]

I_alpha = (2.0/3.0) .* (Ia .- 0.5 .* Ib .- 0.5 .* Ic)
I_beta  = (2.0/3.0) .* ((sqrt(3.0)/2.0) .* (Ib .- Ic))
mod_clarke = sqrt.(I_alpha.^2 .+ I_beta.^2)
thd_a = calcular_thd(Ia, fs, 60.0)

println("=== RESULTADO T-01 (JULIA EDO + CARGA INDUTIVA RL) ===")
@printf("Corrente Pico Fase A:   %.4f A\n", maximum(Ia))
@printf("Módulo Clarke Médio:    %.4f A (Ripple std: %.2e A)\n", mean(mod_clarke), std(mod_clarke))
@printf("THD Fase A (Regime):    %.4f %%\n", thd_a)
