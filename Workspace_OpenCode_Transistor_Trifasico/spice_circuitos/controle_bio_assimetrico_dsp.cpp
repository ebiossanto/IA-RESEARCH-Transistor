/**
 * Firmware Embarcado (C++ / DSP / ESP32 / STM32)
 * Gerador de Controle Vetorial Bio-Assimétrico (80° + 40° F1-ATPase)
 * e Controle de Ângulo de Carga Bidirecional (delta) para Transistor Trifásico
 */
#include <cmath>
#include <cstdint>

struct GateControlOutput {
    float theta_rad;
    float vx_norm;
    float vy_norm;
    bool modo_regenerativo;
};

class BioTrifasicoController {
private:
    static constexpr float PI = 3.14159265358979323846f;
    static constexpr float TWO_PI = 2.0f * PI;
    static constexpr float SECTOR_SIZE = TWO_PI / 3.0f; // 120 graus
    static constexpr float ANG_80_RATIO = 80.0f / 120.0f;

    float freq_hz_;
    float split_t_;
    float fase_acumulada_;

public:
    BioTrifasicoController(float freq_hz = 60.0f, float split_t = 0.55f)
        : freq_hz_(freq_hz), split_t_(split_t), fase_acumulada_(0.0f) {}

    void setFrequencia(float freq_hz) { freq_hz_ = freq_hz; }

    /**
     * Atualiza o estado do gate a cada passo de amostragem dt (segundos).
     * amplitude_norm: [0.0 a 1.0]
     * delta_carga_rad: > 0 para modo Inversor (DC->AC), < 0 para Regenerativo (AC->DC)
     */
    GateControlOutput step(float dt, float amplitude_norm, float delta_carga_rad = 0.0f) {
        fase_acumulada_ += TWO_PI * freq_hz_ * dt;
        if (fase_acumulada_ >= TWO_PI) fase_acumulada_ -= TWO_PI;

        float theta_ref = std::fmod(fase_acumulada_ + delta_carga_rad + TWO_PI, TWO_PI);
        int setor = static_cast<int>(theta_ref / SECTOR_SIZE);
        float u = (theta_ref - setor * SECTOR_SIZE) / SECTOR_SIZE;

        // Se delta_carga_rad < 0 (regeneração), inverte a assimetria para 40° + 80°
        bool regen = (delta_carga_rad < 0.0f);
        float phi = 0.0f;

        if (!regen) {
            if (u < split_t_) {
                float r = u / split_t_;
                phi = ANG_80_RATIO * r - 0.04f * std::sin(TWO_PI * r);
            } else {
                float r = (u - split_t_) / (1.0f - split_t_);
                phi = ANG_80_RATIO + (1.0f - ANG_80_RATIO) * r - 0.03f * std::sin(TWO_PI * r);
            }
        } else {
            float inv_split = 1.0f - split_t_;
            float ang_40 = 1.0f - ANG_80_RATIO;
            if (u < inv_split) {
                float r = u / inv_split;
                phi = ang_40 * r - 0.03f * std::sin(TWO_PI * r);
            } else {
                float r = (u - inv_split) / split_t_;
                phi = ang_40 + ANG_80_RATIO * r - 0.04f * std::sin(TWO_PI * r);
            }
        }

        float theta_assim = (setor + phi) * SECTOR_SIZE;
        return {
            theta_assim,
            amplitude_norm * std::cos(theta_assim),
            amplitude_norm * std::sin(theta_assim),
            regen
        };
    }
};
