// =============================================================================
// Starshot - Kalman filter implementation
// =============================================================================

#include "filters.h"
#include "config.h"
#include <Arduino.h>
#include <math.h>
#include <string.h>

AltitudeKalman::AltitudeKalman() {
    reset(0.0f);
    // Defaults tuned for a small high-power rocket. These get overridden by
    // setProcessNoise() in flight_computer.ino during sensor calibration.
    _q_pos  = 0.01f;
    _q_vel  = 0.1f;
    _q_acc  = 1.0f;
    _r_baro  = 4.0f;    // sigma ~2 m (BMP388 with IIR coeff 3)
    _r_accel = 1.0f;    // sigma ~1 m/s^2 once on-pad bias is removed
}

void AltitudeKalman::reset(float altitude_agl) {
    _x[0] = altitude_agl;
    _x[1] = 0.0f;
    _x[2] = 0.0f;
    memset(_P, 0, sizeof(_P));
    _P[0][0] = 1.0f;
    _P[1][1] = 1.0f;
    _P[2][2] = 1.0f;
}

void AltitudeKalman::setProcessNoise(float q_pos, float q_vel, float q_acc) {
    _q_pos = q_pos;
    _q_vel = q_vel;
    _q_acc = q_acc;
}

// Predict step.
//   x' = F x
//   P' = F P F^T + Q
void AltitudeKalman::predict(float dt) {
    if (dt <= 0.0f) return;

    const float dt2 = 0.5f * dt * dt;

    // x' = F x
    float new_x0 = _x[0] + _x[1] * dt + _x[2] * dt2;
    float new_x1 = _x[1] + _x[2] * dt;
    float new_x2 = _x[2];
    _x[0] = new_x0;
    _x[1] = new_x1;
    _x[2] = new_x2;

    // P' = F P F^T + Q  -- expanded by hand for the 3x3 case.
    // Let:
    //   a = dt, b = 0.5*dt^2
    //   F = | 1 a b |
    //       | 0 1 a |
    //       | 0 0 1 |
    const float a = dt;
    const float b = dt2;

    float p00 = _P[0][0] + a*_P[1][0] + b*_P[2][0]
                + a*(_P[0][1] + a*_P[1][1] + b*_P[2][1])
                + b*(_P[0][2] + a*_P[1][2] + b*_P[2][2]);
    float p01 = _P[0][1] + a*_P[1][1] + b*_P[2][1]
                + a*(_P[0][2] + a*_P[1][2] + b*_P[2][2]);
    float p02 = _P[0][2] + a*_P[1][2] + b*_P[2][2];
    float p11 = _P[1][1] + a*_P[2][1] + a*(_P[1][2] + a*_P[2][2]);
    float p12 = _P[1][2] + a*_P[2][2];
    float p22 = _P[2][2];

    _P[0][0] = p00 + _q_pos;
    _P[0][1] = p01;
    _P[0][2] = p02;
    _P[1][0] = p01;
    _P[1][1] = p11 + _q_vel;
    _P[1][2] = p12;
    _P[2][0] = p02;
    _P[2][1] = p12;
    _P[2][2] = p22 + _q_acc;
}

// Scalar measurement update for altitude (H = [1 0 0]).
void AltitudeKalman::updateBaro(float z) {
    float y = z - _x[0];                          // innovation
    float S = _P[0][0] + _r_baro;                 // innovation covariance
    if (S <= 0.0f) return;
    float K0 = _P[0][0] / S;
    float K1 = _P[1][0] / S;
    float K2 = _P[2][0] / S;

    _x[0] += K0 * y;
    _x[1] += K1 * y;
    _x[2] += K2 * y;

    // P = (I - K H) P. With H=[1 0 0]:
    float p00 = (1.0f - K0) * _P[0][0];
    float p01 = (1.0f - K0) * _P[0][1];
    float p02 = (1.0f - K0) * _P[0][2];
    float p10 = _P[1][0] - K1 * _P[0][0];
    float p11 = _P[1][1] - K1 * _P[0][1];
    float p12 = _P[1][2] - K1 * _P[0][2];
    float p20 = _P[2][0] - K2 * _P[0][0];
    float p21 = _P[2][1] - K2 * _P[0][1];
    float p22 = _P[2][2] - K2 * _P[0][2];

    _P[0][0]=p00; _P[0][1]=p01; _P[0][2]=p02;
    _P[1][0]=p10; _P[1][1]=p11; _P[1][2]=p12;
    _P[2][0]=p20; _P[2][1]=p21; _P[2][2]=p22;
}

// Scalar measurement update for acceleration (H = [0 0 1]).
void AltitudeKalman::updateAccel(float z) {
    float y = z - _x[2];
    float S = _P[2][2] + _r_accel;
    if (S <= 0.0f) return;
    float K0 = _P[0][2] / S;
    float K1 = _P[1][2] / S;
    float K2 = _P[2][2] / S;

    _x[0] += K0 * y;
    _x[1] += K1 * y;
    _x[2] += K2 * y;

    float p00 = _P[0][0] - K0 * _P[2][0];
    float p01 = _P[0][1] - K0 * _P[2][1];
    float p02 = _P[0][2] - K0 * _P[2][2];
    float p10 = _P[1][0] - K1 * _P[2][0];
    float p11 = _P[1][1] - K1 * _P[2][1];
    float p12 = _P[1][2] - K1 * _P[2][2];
    float p20 = (1.0f - K2) * _P[2][0];
    float p21 = (1.0f - K2) * _P[2][1];
    float p22 = (1.0f - K2) * _P[2][2];

    _P[0][0]=p00; _P[0][1]=p01; _P[0][2]=p02;
    _P[1][0]=p10; _P[1][1]=p11; _P[1][2]=p12;
    _P[2][0]=p20; _P[2][1]=p21; _P[2][2]=p22;
}

// -----------------------------------------------------------------------------
// Apogee detector
// -----------------------------------------------------------------------------
ApogeeDetector::ApogeeDetector() { reset(); }

void ApogeeDetector::reset() {
    _detected = false;
    _was_positive = false;
    _negative_since_ms = 0;
    _peak_alt = 0.0f;
}

bool ApogeeDetector::update(float velocity, float altitude_agl, uint32_t now_ms) {
    if (_detected) return false;

    // Only consider apogee if we're well above the pad. This avoids false
    // triggers on launch-pad noise.
    if (altitude_agl < APOGEE_LOCKOUT_ALTITUDE_M) {
        _was_positive = velocity > 1.0f;
        return false;
    }

    if (altitude_agl > _peak_alt) _peak_alt = altitude_agl;

    if (velocity > 1.0f) {
        _was_positive = true;
        _negative_since_ms = 0;
        return false;
    }

    if (_was_positive && velocity < APOGEE_VELOCITY_THRESHOLD) {
        if (_negative_since_ms == 0) _negative_since_ms = now_ms;
        // Require 100 ms of negative velocity before declaring apogee. The
        // peak-altitude check guards against spurious early detection.
        if ((now_ms - _negative_since_ms) >= 100 &&
            (_peak_alt - altitude_agl) > 1.0f) {
            _detected = true;
            return true;
        }
    }
    return false;
}
