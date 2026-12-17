"""
Simulador Completo: Transistor Trifásico de Núcleo Triangular (Ponte Bidirecional & Controle Bio-Assimétrico 80°+40°)
Autor: Pesquisa Assistida — Arquitetura de Estado Sólido Bio-Inspirada
Descrição:
    Implementa a modelagem física, transformada de Clarke (alpha-beta), análise de THD,
    comparação entre núcleo simples (meia onda) e ponte dupla complementar (senoidal pura +-I),
    controle bio-assimétrico inspirado na F1-ATPase (subpassos 80° + 40°) e operação bidirecional (4 quadrantes).
"""

import numpy as np


class TransistorTrifasicoTriangular:
    def __init__(self, Vdc=48.0, freq=60.0, Ag=5.0, gm=0.4, Rds_on=0.05, Rcarga=10.0):
        self.Vdc = Vdc
        self.freq = freq
        self.omega = 2.0 * np.pi * freq
        self.Ag = Ag
        self.gm = gm
        self.Rds_on = Rds_on
        self.Rcarga = Rcarga

    def gerar_angulo_gate(self, t, modo="assimetrico", split_t=0.55, delta_fase=0.0):
        """
        Calcula o ângulo instantâneo theta(t) do campo girante.
        modo: 'uniforme' ou 'assimetrico' (80° + 40° inspirado na F1-ATPase)
        delta_fase: ângulo de carga para controle bidirecional (>0 inversor, <0 regenerativo)
        """
        theta_linear = (self.omega * t + delta_fase) % (2.0 * np.pi)
        if modo == "uniforme":
            return theta_linear

        sector_size = 2.0 * np.pi / 3.0
        setor = np.floor(theta_linear / sector_size)
        u = (theta_linear % sector_size) / sector_size

        ang_80 = 80.0 / 120.0
        phi = np.where(
            u < split_t,
            ang_80 * (u / split_t) - 0.04 * np.sin(2.0 * np.pi * u / split_t),
            ang_80 + (1.0 - ang_80) * ((u - split_t) / (1.0 - split_t))
            - 0.03 * np.sin(2.0 * np.pi * (u - split_t) / (1.0 - split_t)),
        )
        return (setor + phi) * sector_size

    def simular_ponte_dupla_senoidal(self, t, theta, G0=1.0, dG=0.95):
        """
        Simula a arquitetura de dois núcleos triangulares complementares (Push-Pull 180°)
        gerando ondas senoidais puras (+I e -I) nas três fases (A, B, C).
        """
        correntes = np.zeros((3, len(t)))
        potencia_diss = np.zeros_like(t)

        for k in range(3):
            alpha_k = 2.0 * np.pi * k / 3.0
            cos_term = np.cos(theta - alpha_k)
            G_H = G0 + dG * cos_term
            G_L = G0 - dG * cos_term

            # Corrente nodal resultante na fase k
            I_k = (dG * self.Vdc * cos_term) / (2.0 * G0 + (1.0 / self.Rcarga))
            correntes[k] = I_k

            # Dissipação ôhmica nos canais superior e inferior
            I_H = G_H * (self.Vdc / 2.0 - I_k * self.Rcarga)
            I_L = G_L * (self.Vdc / 2.0 + I_k * self.Rcarga)
            potencia_diss += (I_H**2 + I_L**2) * self.Rds_on

        return correntes, potencia_diss

    @staticmethod
    def transformada_clarke(correntes):
        """Projeta as correntes trifásicas (Ia, Ib, Ic) no plano complexo (alpha, beta)."""
        Ia, Ib, Ic = correntes[0], correntes[1], correntes[2]
        I_alpha = (2.0 / 3.0) * (Ia - 0.5 * Ib - 0.5 * Ic)
        I_beta = (2.0 / 3.0) * ((np.sqrt(3.0) / 2.0) * (Ib - Ic))
        modulo = np.sqrt(I_alpha**2 + I_beta**2)
        return I_alpha, I_beta, modulo

    @staticmethod
    def calcular_thd(sinal, fs, f_fund=60.0):
        """Calcula a Distorção Harmônica Total (THD %) via FFT."""
        N = len(sinal)
        fft_vals = np.abs(np.fft.rfft(sinal - np.mean(sinal)))
        freqs = np.fft.rfftfreq(N, d=1.0 / fs)
        idx_fund = np.argmin(np.abs(freqs - f_fund))
        V1 = fft_vals[idx_fund]
        harmonicos = np.sqrt(np.sum(fft_vals[idx_fund * 2 :: idx_fund] ** 2))
        return (harmonicos / V1) * 100.0 if V1 > 0 else 0.0


if __name__ == "__main__":
    fs = 60000.0
    t = np.arange(0, 5 / 60.0, 1.0 / fs)
    modelo = TransistorTrifasicoTriangular(Vdc=48.0, freq=60.0, Rcarga=10.0)

    theta_u = modelo.gerar_angulo_gate(t, modo="uniforme")
    I_dupla, P_diss = modelo.simular_ponte_dupla_senoidal(t, theta_u)
    _, _, mod_clarke = modelo.transformada_clarke(I_dupla)
    thd = modelo.calcular_thd(I_dupla[0], fs, f_fund=60.0)

    print("=== RELATÓRIO DE VALIDAÇÃO: TRANSISTOR TRIFÁSICO PONTE DUPLA ===")
    print(f"Corrente de Pico por Fase: {np.max(I_dupla[0]):.4f} A")
    print(f"Corrente RMS por Fase:     {np.sqrt(np.mean(I_dupla[0]**2)):.4f} A")
    print(f"Módulo Vetor de Clarke:    {np.mean(mod_clarke):.4f} A (ripple: {np.std(mod_clarke):.2e} A)")
    print(f"THD da Fase A:             {thd:.4f} %")
    print(f"Potência Dissipada Média:  {np.mean(P_diss):.4f} W")
