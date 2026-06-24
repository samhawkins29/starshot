// =============================================================================
// Starshot - Flight state machine implementation
// =============================================================================

#include "state_machine.h"
#include "config.h"
#include <Arduino.h>

const char *flightStateName(FlightState s) {
    switch (s) {
        case STATE_BOOT:           return "BOOT";
        case STATE_PAD:            return "PAD";
        case STATE_ARMED:          return "ARMED";
        case STATE_BOOST:          return "BOOST";
        case STATE_COAST:          return "COAST";
        case STATE_APOGEE:         return "APOGEE";
        case STATE_DROGUE_DESCENT: return "DROGUE";
        case STATE_MAIN_DESCENT:   return "MAIN";
        case STATE_LANDED:         return "LANDED";
        case STATE_ABORT:          return "ABORT";
        default:                   return "?";
    }
}

StateMachine::StateMachine()
    : _state(STATE_BOOT),
      _state_entered_ms(0),
      _boost_started_ms(0),
      _apogee_ms(0),
      _accel_above_threshold_since_ms(0),
      _velocity_below_landing_since_ms(0) {}

void StateMachine::begin() {
    _state = STATE_PAD;
    _state_entered_ms = millis();
}

void StateMachine::enter_(FlightState s, uint32_t now_ms) {
    _state = s;
    _state_entered_ms = now_ms;
    _accel_above_threshold_since_ms = 0;
    _velocity_below_landing_since_ms = 0;

    if (s == STATE_BOOST)  _boost_started_ms = now_ms;
    if (s == STATE_APOGEE) _apogee_ms = now_ms;
}

void StateMachine::forceState(FlightState s, uint32_t now_ms) {
    enter_(s, now_ms);
}

FlightState StateMachine::update(const StateInputs &in) {
    FlightState prev = _state;

    switch (_state) {
        case STATE_BOOT:
            // begin() handles the initial transition; nothing else here.
            break;

        case STATE_PAD:
            if (in.arm_switch) {
                enter_(STATE_ARMED, in.t_ms);
            }
            break;

        case STATE_ARMED:
            // Drop back to PAD if disarmed.
            if (!in.arm_switch) {
                enter_(STATE_PAD, in.t_ms);
                break;
            }
            // Detect launch by sustained acceleration above threshold.
            if (in.accel_g > LAUNCH_ACCEL_THRESHOLD_G) {
                if (_accel_above_threshold_since_ms == 0) {
                    _accel_above_threshold_since_ms = in.t_ms;
                } else if ((in.t_ms - _accel_above_threshold_since_ms)
                           >= LAUNCH_ACCEL_DURATION_MS) {
                    enter_(STATE_BOOST, in.t_ms);
                }
            } else {
                _accel_above_threshold_since_ms = 0;
            }
            break;

        case STATE_BOOST:
            // Motor burnout: axial acceleration drops below 0 g (the rocket
            // is now decelerating from drag + gravity).
            if (in.accel_g < BURNOUT_ACCEL_THRESHOLD_G) {
                enter_(STATE_COAST, in.t_ms);
            }
            break;

        case STATE_COAST:
            // Apogee detection is handled by ApogeeDetector externally; the
            // main loop will call forceState(APOGEE) when it fires. We also
            // include a velocity-based fallback here in case the apogee
            // detector is suppressed.
            if (in.velocity_ms < APOGEE_VELOCITY_THRESHOLD &&
                in.altitude_agl_m > APOGEE_LOCKOUT_ALTITUDE_M) {
                enter_(STATE_APOGEE, in.t_ms);
            }
            break;

        case STATE_APOGEE:
            // Spend a few hundred ms in APOGEE so deployment hardware has time
            // to actuate, then transition into descent.
            if (timeInState(in.t_ms) >= 500) {
                enter_(STATE_DROGUE_DESCENT, in.t_ms);
            }
            break;

        case STATE_DROGUE_DESCENT:
            if (in.altitude_agl_m < MAIN_DEPLOY_ALTITUDE_M) {
                enter_(STATE_MAIN_DESCENT, in.t_ms);
            }
            // Backup: if we've been past apogee for too long without main
            // deploy fire it anyway (handles baro failure mid-flight).
            if (_apogee_ms > 0 &&
                (in.t_ms - _apogee_ms) >= BACKUP_MAIN_TIMEOUT_MS) {
                enter_(STATE_MAIN_DESCENT, in.t_ms);
            }
            break;

        case STATE_MAIN_DESCENT:
            // Landing detect: vertical speed remains low for N ms.
            if (fabsf(in.velocity_ms) < LANDING_VEL_THRESHOLD) {
                if (_velocity_below_landing_since_ms == 0) {
                    _velocity_below_landing_since_ms = in.t_ms;
                } else if ((in.t_ms - _velocity_below_landing_since_ms)
                           >= LANDING_DURATION_MS) {
                    enter_(STATE_LANDED, in.t_ms);
                }
            } else {
                _velocity_below_landing_since_ms = 0;
            }
            break;

        case STATE_LANDED:
            // Terminal -- only re-armed by reset.
            break;

        case STATE_ABORT:
            // Terminal until reset. Deployment runs immediately when entered.
            break;

        default: break;
    }

    return (_state == prev) ? STATE_COUNT : _state;
}
