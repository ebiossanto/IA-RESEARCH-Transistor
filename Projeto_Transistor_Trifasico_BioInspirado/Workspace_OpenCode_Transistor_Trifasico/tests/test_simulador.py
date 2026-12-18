"""Testes automatizados do modelo comportamental (não-TCAD) — simulador Python.

Rodar:  python -m pytest tests/ -v
"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "spice_circuitos"))
from simulador_transistor_trifasico import TransistorTrifasicoTriangular  # noqa: E402

FS = 60000.0
T = np.arange(0, 5 / 60.0, 1.0 / FS)


@pytest.fixture(scope="module")
def modelo():
    return TransistorTrifasicoTriangular(Vdc=48.0, freq=60.0, Rcarga=10.0)


def test_clarke_ortogonal_onda_equilibrada(modelo):
    """Onda trifásica equilibrada => módulo de Clarke constante (ripple ~ 0)."""
    theta = modelo.gerar_angulo_gate(T, modo="uniforme")
    correntes, _ = modelo.simular_ponte_dupla_senoidal(T, theta)
    _, _, modulo = modelo.transformada_clarke(correntes)
    assert np.std(modulo) < 1e-9


def test_defasagem_120_graus(modelo):
    """As três fases devem estar defasadas em 120° ± 0,05° (critério T-01).

    Medida pela fase do fundamental via FFT (robusta a amostragem).
    """
    theta = modelo.gerar_angulo_gate(T, modo="uniforme")
    correntes, _ = modelo.simular_ponte_dupla_senoidal(T, theta)
    fim = T > 1 / 60.0  # descarta transiente
    fases = []
    for k in range(3):
        sinal = correntes[k][fim]
        spec = np.fft.rfft(sinal - np.mean(sinal))
        freqs = np.fft.rfftfreq(len(sinal), d=1.0 / FS)
        idx = np.argmin(np.abs(freqs - 60.0))
        fases.append(np.angle(spec[idx]))
    d12 = np.diff(fases)
    angulos = np.degrees(np.abs(d12)) % 360.0
    angulos = np.where(angulos > 180, 360 - angulos, angulos)
    assert np.allclose(angulos, 120.0, atol=0.05)


def test_thd_cosseno_puro_zero(modelo):
    """O modelo comportamental gera cosseno puro => THD ~ 0 por construção.

    NOTA EPISTÊMICA: isto NÃO é THD físico de transporte de carga. O THD
    físico (0,0822%) vem da EDO Julia (T-01), com carga RL.
    """
    theta = modelo.gerar_angulo_gate(T, modo="uniforme")
    correntes, _ = modelo.simular_ponte_dupla_senoidal(T, theta)
    thd = modelo.calcular_thd(correntes[0], FS, f_fund=60.0)
    assert thd < 1e-6


def test_angulo_gate_uniforme_cobre_2pi(modelo):
    theta = modelo.gerar_angulo_gate(T, modo="uniforme")
    assert np.isclose(theta.min(), 0.0, atol=1e-9)
    assert np.isclose(theta.max(), 2 * np.pi, atol=1e-3)


def test_angulo_gate_assimetrico_continuo_e_periodico(modelo):
    """O modo 80°+40° deve ser contínuo e com período igual ao fundamental."""
    theta = modelo.gerar_angulo_gate(T, modo="assimetrico")
    d = np.diff(theta)
    # sem saltos (exceto o wrap 2π -> 0)
    salto = d[d > np.pi]
    assert np.all(np.abs(salto - 2 * np.pi) < 1e-6)
    # dentro de cada período o ângulo avança monotonicamente
    # (ignora o wrap 2π -> 0, que é o único degrau negativo)
    interno = d[d > -np.pi]
    assert np.all(interno > 0)


def test_corrente_proporcional_a_vdc(modelo):
    """Conservação/linearidade: dobrar Vdc dobra as correntes."""
    theta = modelo.gerar_angulo_gate(T, modo="uniforme")
    i1, _ = modelo.simular_ponte_dupla_senoidal(T, theta, G0=1.0, dG=0.95)
    modelo2 = TransistorTrifasicoTriangular(Vdc=96.0, freq=60.0, Rcarga=10.0)
    i2, _ = modelo2.simular_ponte_dupla_senoidal(T, theta, G0=1.0, dG=0.95)
    assert np.allclose(i2, 2.0 * i1, rtol=1e-12)


def test_conservacao_soma_das_tres_fases(modelo):
    """Soma instantânea das 3 fases de uma ponte equilibrada = 0."""
    theta = modelo.gerar_angulo_gate(T, modo="uniforme")
    correntes, _ = modelo.simular_ponte_dupla_senoidal(T, theta)
    soma = correntes.sum(axis=0)
    assert np.max(np.abs(soma)) < 1e-9
