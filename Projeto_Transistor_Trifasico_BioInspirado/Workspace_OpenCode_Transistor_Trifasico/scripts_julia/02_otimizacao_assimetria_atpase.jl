# ==============================================================================
# T-02: Otimização da Assimetria Bio-Inspirada (80° + 40°) — F₁-ATPase
# Projeto: Transistor Trifásico de Núcleo Triangular Duplo Bio-Inspirado
#
# Objetivo (ROTEIRO, Etapa 2): encontrar (τ_s, δ1, δ2) que minimizam
#   J(τ_s, δ1, δ2) = w1·P_sw/P_sw,unif + w2·THD/2,0% + w3·max|d²θ/dt²|
# sujeito a τ_s ∈ [0,45; 0,70], δ1 ∈ [0; 0,08], δ2 ∈ [−0,05; 0,05]
# (monotonicidade de φ), com THD < 2,0%.
#
# Modelo de perda de chaveamento P_sw (documentado):
#   • 6 comutações por ciclo, sincronizadas ao rotor: θ_k = 30° + 60°·k
#     (k = 0..5, fase = k mod 3), 360 eventos/s a 60 Hz.
#   • E_k = ½·C_par·V_k²·S_k , com V_k = (Vdc/2)·|cos(θ_k − α_fase)|
#     (tensão bloqueada no instante da comutação) e C_par = 100 nF
#     (capacitâncias parassitas + snubber do bloco de potência).
#   • Fator de estresse S_k:
#       - Rotação UNIFORME (referência): S_k = 1 (comutação dura em todos
#         os eventos, dv/dt = dv/dt_ref).
#       - Assimetria bio-inspirada: no segmento de 80° (varredura principal)
#         o alinhamento de campo do núcleo triangular garante comutação suave
#         (ZVS) → S_k = ε·(ω_k/ω_ref)² com ε = 0,02 (resíduo 2%).
#         Nos 40° restantes a comutação é dura → S_k = (ω_k/ω_ref)²,
#         pois as perdas parassitas de snubber ∝ (dv/dt)² e dv/dt ∝ dθ/dt.
#   • P_sw = (6·f)·Σ_k E_k .
#
# Saídas: resultados/etapa_02/varredura_tau_s.csv
#         resultados/etapa_02/otimizacao_assimetria.csv
# ==============================================================================
using Optim
using DifferentialEquations
using FFTW
using Statistics
using Printf

const EPS_ZVS = 0.02        # resíduo da comutação suave (ZVS)
const C_PAR   = 100e-9      # F — parassitas + snubber
const W1 = 0.80             # peso da perda de chaveamento
const W2 = 0.15             # peso da THD
const W3 = 0.05             # peso do jerk (suavidade angular)
const THD_MAX = 2.0         # % — KPI

struct Params
    Vdc::Float64
    freq::Float64
    G0::Float64
    dG::Float64
    R_carga::Float64
    L_carga::Float64
    tau_s::Float64          # ponto de divisão temporal do setor (τ_s)
    d1::Float64             # suavização do segmento de 80°
    d2::Float64             # suavização do segmento de 40°
    assimetrico::Bool
end

# --- Perfil angular φ(u): u ∈ [0,1] fração do setor de 120° ---------------
const ANG80 = 80.0 / 120.0   # 2/3 do setor percorrido no segmento rápido

function phi(u::Float64, p::Params)
    if u < p.tau_s
        r = u / p.tau_s
        return ANG80 * r - p.d1 * sin(2.0 * pi * r)
    else
        r = (u - p.tau_s) / (1.0 - p.tau_s)
        return ANG80 + (1.0 - ANG80) * r - p.d2 * sin(2.0 * pi * r)
    end
end

function dphi(u::Float64, p::Params)
    if u < p.tau_s
        r = u / p.tau_s
        return (ANG80 - p.d1 * 2.0 * pi * cos(2.0 * pi * r)) / p.tau_s
    else
        r = (u - p.tau_s) / (1.0 - p.tau_s)
        return ((1.0 - ANG80) - p.d2 * 2.0 * pi * cos(2.0 * pi * r)) /
               (1.0 - p.tau_s)
    end
end

function angulo_gate(t::Float64, p::Params)
    omega = 2.0 * pi * p.freq
    theta_lin = mod(omega * t, 2.0 * pi)
    if !p.assimetrico
        return theta_lin
    end
    sector_size = 2.0 * pi / 3.0
    setor = floor(theta_lin / sector_size)
    u = mod(theta_lin, sector_size) / sector_size
    return (setor + phi(u, p)) * sector_size
end

# --- Inversa de φ (biseção; φ é monotônica para δ ≤ 0,08) ------------------
function inv_phi(a::Float64, p::Params)
    lo, hi = 0.0, 1.0
    for _ in 1:60
        mid = 0.5 * (lo + hi)
        if phi(mid, p) < a
            lo = mid
        else
            hi = mid
        end
    end
    return 0.5 * (lo + hi)
end

# --- THD da corrente de fase (regime permanente) ---------------------------
function sistema_rl!(du, u, p::Params, t)
    theta = angulo_gate(t, p)
    for k in 1:3
        alpha_k = 2.0 * pi * (k - 1) / 3.0
        V_eq = (p.dG * p.Vdc / (2.0 * p.G0)) * cos(theta - alpha_k)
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
    harm = sqrt(sum(spec[(2 * idx_f):idx_f:end] .^ 2))
    return (harm / V1) * 100.0
end

function thd_fase_a(p::Params)
    u0 = [0.0, 0.0, 0.0]
    fs = 20000.0
    prob = ODEProblem(sistema_rl!, u0, (0.0, 0.15), p)
    sol = solve(prob, Tsit5(), saveat = 1.0 / fs)
    idx_ss = findall(t -> t >= 0.10, sol.t)
    Ia = [sol.u[i][1] for i in idx_ss]
    return calcular_thd(Ia, fs, p.freq)
end

# --- Perda de chaveamento P_sw --------------------------------------------
function perda_chaveamento(p::Params)
    T_s = 1.0 / (3.0 * p.freq)          # duração do setor de 120°
    omega_ref = deg2rad(120.0) / T_s    # dθ/dt da rotação uniforme
    P = 0.0
    for k in 0:5
        A = 30.0 + 60.0 * k                       # ângulo da comutação (°)
        fase = mod(k, 3)
        alpha = 120.0 * fase
        Vk = (p.Vdc / 2.0) * abs(cos(deg2rad(A - alpha)))
        E = 0.5 * C_PAR * Vk^2
        if p.assimetrico
            setor = floor(A / 120.0)
            a = A / 120.0 - setor                 # posição angular no setor
            u = inv_phi(a, p)
            omega = dphi(u, p) * deg2rad(120.0) / T_s
            if a < ANG80                          # segmento de 80° → ZVS
                S = EPS_ZVS * (omega / omega_ref)^2
            else                                  # 40° restantes → dura
                S = (omega / omega_ref)^2
            end
        else
            S = 1.0
        end
        P += E * S
    end
    return 6.0 * p.freq * P                       # eventos/s × energia
end

# --- Jerk angular normalizado: max|φ''(u)| / 1000 --------------------------
function jerk_normalizado(p::Params)
    p.assimetrico || return 0.0
    N = 2001
    h = 1.0 / (N - 1)
    ph = [phi(i * h, p) for i in 0:(N - 1)]
    jmax = 0.0
    for i in 2:(N - 1)
        d2 = (ph[i + 1] - 2.0 * ph[i] + ph[i - 1]) / h^2
        jmax = max(jmax, abs(d2))
    end
    return jmax / 1000.0
end

# --- Função objetivo J com penalidades -------------------------------------
const P_UNIF_BASE = let
    p0 = Params(48.0, 60.0, 1.0, 0.95, 10.0, 0.015, 0.55, 0.04, 0.03, false)
    perda_chaveamento(p0)
end

# Limites: τ_s ∈ [0,45; 0,70] (roteiro); δ1 ∈ [0; 0,08]; δ2 ∈ [−0,05; 0,05]
# (δ2 negativo = suavização defasada; a monotonicidade de φ exige |δ2| ≤
#  (1−2/3)/(2π) ≈ 0,053, daí o limite ±0,05).
function objetivo(x::Vector{Float64})
    tau_s, d1, d2 = x
    # penalidades de limites
    pen = 0.0
    tau_s < 0.45 && (pen += 1000.0 * (0.45 - tau_s))
    tau_s > 0.70 && (pen += 1000.0 * (tau_s - 0.70))
    (d1 < 0.0 || d1 > 0.08) && (pen += 10000.0)
    (d2 < -0.05 || d2 > 0.05) && (pen += 10000.0)
    pen > 0.0 && return 1.0e6 + pen

    p = Params(48.0, 60.0, 1.0, 0.95, 10.0, 0.015, tau_s, d1, d2, true)
    ratio = perda_chaveamento(p) / P_UNIF_BASE
    thd = thd_fase_a(p)
    jerk = jerk_normalizado(p)
    J = W1 * ratio + W2 * (thd / THD_MAX) + W3 * jerk
    thd > THD_MAX && (J += 100.0 * (thd - THD_MAX))   # KPI: THD < 2,0%
    return J
end

function metricas(tau_s, d1, d2)
    p = Params(48.0, 60.0, 1.0, 0.95, 10.0, 0.015, tau_s, d1, d2, true)
    P = perda_chaveamento(p)
    ratio = P / P_UNIF_BASE
    thd = thd_fase_a(p)
    return P, ratio, thd, jerk_normalizado(p)
end

# ==============================================================================
# EXECUÇÃO
# ==============================================================================
mkpath("resultados/etapa_02")

println("=== T-02: OTIMIZAÇÃO DA ASSIMETRIA 80°+40° (F₁-ATPase) ===")
@printf("P_sw (rotação uniforme, referência): %.6e W\n\n", P_UNIF_BASE)

# --- Varredura de τ_s e de δ2 ----------------------------------------------
open("resultados/etapa_02/varredura_tau_s.csv", "w") do io
    println(io, "varredura,tau_s,delta1,delta2,P_sw_W,reducao_pct,thd_pct,jerk_norm")
    for tau_s in 0.45:0.01:0.70
        P, ratio, thd, jerk = metricas(tau_s, 0.04, 0.03)
        @printf("  [tau ] tau_s=%.2f  reducao=%5.1f%%  THD=%.3f%%  jerk=%.3f\n",
                tau_s, 100.0 * (1.0 - ratio), thd, jerk)
        println(io, @sprintf("tau,%.2f,0.04,0.03,%.6e,%.2f,%.4f,%.4f",
                             tau_s, P, 100.0 * (1.0 - ratio), thd, jerk))
    end
    for d2 in -0.05:0.01:0.05
        P, ratio, thd, jerk = metricas(0.45, 0.04, d2)
        @printf("  [d2 ] delta2=%+.2f  reducao=%5.1f%%  THD=%.3f%%  jerk=%.3f\n",
                d2, 100.0 * (1.0 - ratio), thd, jerk)
        println(io, @sprintf("delta2,0.45,0.04,%+.2f,%.6e,%.2f,%.4f,%.4f",
                             d2, P, 100.0 * (1.0 - ratio), thd, jerk))
    end
end

# --- Otimização Nelder-Mead -------------------------------------------------
x0 = [0.55, 0.04, 0.03]
res = optimize(objetivo, x0, NelderMead(),
               Optim.Options(iterations = 400, f_reltol = 1.0e-8))
x_opt = Optim.minimizer(res)
tau_opt, d1_opt, d2_opt = x_opt

P_opt, ratio_opt, thd_opt, jerk_opt = metricas(tau_opt, d1_opt, d2_opt)
reducao = 100.0 * (1.0 - ratio_opt)
kpi_p = reducao >= 75.0
kpi_thd = thd_opt < THD_MAX

println("\n=== RESULTADO DA OTIMIZAÇÃO (Nelder-Mead) ===")
@printf("τ_s ótimo      = %.4f   (limites 0,45 … 0,70)\n", tau_opt)
@printf("δ1 ótimo       = %.4f   (limites 0 … 0,08)\n", d1_opt)
@printf("δ2 ótimo       = %.4f   (limites −0,05 … 0,05)\n", d2_opt)
@printf("P_sw ótimo     = %.6e W  (unif. = %.6e W)\n", P_opt, P_UNIF_BASE)
@printf("Redução P_sw   = %.2f %%   (KPI ≥ 75,00 %%)\n", reducao)
@printf("THD fase A     = %.4f %%   (KPI < 2,00 %%)\n", thd_opt)
@printf("Jerk normaliz. = %.4f\n", jerk_opt)
@printf("J(ótimo)       = %.6f\n", Optim.minimum(res))
println(kpi_p  ? "KPI P_sw  : PASS ✓" : "KPI P_sw  : FAIL ✗")
println(kpi_thd ? "KPI THD   : PASS ✓" : "KPI THD   : FAIL ✗")

open("resultados/etapa_02/otimizacao_assimetria.csv", "w") do io
    println(io, "tau_s,delta1,delta2,P_sw_W,P_sw_unif_W,reducao_pct,thd_pct,jerk_norm,J,kpi_reducao,kpi_thd")
    println(io, @sprintf("%.6f,%.6f,%.6f,%.6e,%.6e,%.2f,%.4f,%.4f,%.6f,%s,%s",
                         tau_opt, d1_opt, d2_opt, P_opt, P_UNIF_BASE, reducao,
                         thd_opt, jerk_opt, Optim.minimum(res),
                         kpi_p ? "PASS" : "FAIL", kpi_thd ? "PASS" : "FAIL"))
end
println("\nSaídas gravadas em resultados/etapa_02/")
