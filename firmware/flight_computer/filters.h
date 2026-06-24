// =============================================================================
// Starshot - Kalman filter for altitude / velocity / acceleration
// =============================================================================
// Three-state Kalman filter:
//   x = [ altitude (m AGL), vertical velocity (m/s), vertical accel (m/s^2) ]
//
// Process model (constant-acceleration assumed within dt):
//   x_{k+1} = F * x_k + w
//   F = | 1  dt  0.5*dt^2 |
//       | 0  1   dt       |
//       | 0  0   1        |
//
// Measurements:
//   z_baro  = altitude (from BMP388, AGL)
//   z_accel = vertical acceleration (from IMU, body-frame z minus gravity,
//             projected to inertial vertical via the orientation estimate;
//             for a fin-stabilized rocket the simplifying assumption that
//             body-z aligns with vertical holds well during boost & coast)
//
// This is intentionally simple. Real-time Kalman filtering on an MCU does not
// require eigen/Matrix libraries when the dimensionality is this small -- we
// hand-code the 3x3 algebra, which is significantly faster.
// =============================================================================

#ifndef STARSHOT_FILTERS_H
#define STARSHOT_FILTERS_H

#include <stdint.h>

class AltitudeKalman {
public:
    AltitudeKalman();

    // Initialize at rest on the pad. altitude_agl should be ~0.
    void reset(float altitude_agl = 0.0f);

    // Tune process / measurement noise (variances).
    void setProcessNoise(float q_pos, float q_vel, float q_acc);
    void setBaroNoise(float r_baro)   { _r_baro  = r_baro;  }
    void setAccelNoise(float r_accel) { _r_accel = r_accel; }

    // Time update (prediction). dt in seconds.
    void predict(float dt);

    // Measurement updates.
    void updateBaro(float altitude_agl_m);
    void updateAccel(float accel_vertical_ms2);

    float altitude() const { return _x[0]; }
    float velocity() const { return _x[1]; }
    float acceleration() const { return _x[2]; }

private:
    // State vector and covariance.
    float _x[3];
    float _P[3][3];

    // Process noise variances (diagonal Q).
    float _q_pos, _q_vel, _q_acc;
    float _r_baro;
    float _r_accel;
};

// Velocity zero-crossing detector with hysteresis. Used by the state machine
// to fire apogee. Looks for velocity to drop from positive into a small band
// near zero, requiring a minimum duration to debounce against vibration.
class ApogeeDetector {
public:
    ApogeeDetector();

    void reset();

    // feed each filter cycle. returns true exactly once when apogee is
    // detected.
    bool update(float velocity_ms, float altitude_agl, uint32_t now_ms);

    bool detected() const { return _detected; }

private:
    bool     _detected;
    bool     _was_positive;
    uint32_t _negative_since_ms;
    float    _peak_alt;
};

#endif // STARSHOT_FILTERS_H
