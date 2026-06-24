// =============================================================================
// Starshot - Flight state machine
// =============================================================================
// States and the events that move between them. The state machine owns the
// big-picture mode (PAD vs BOOST vs DROGUE_DESCENT etc.) and exposes hooks the
// rest of the firmware uses to decide telemetry rate, logging rate, and
// deployment authority.
// =============================================================================

#ifndef STARSHOT_STATE_MACHINE_H
#define STARSHOT_STATE_MACHINE_H

#include <stdint.h>

enum FlightState : uint8_t {
    STATE_BOOT            = 0,
    STATE_PAD             = 1,
    STATE_ARMED           = 2,
    STATE_BOOST           = 3,
    STATE_COAST           = 4,
    STATE_APOGEE          = 5,
    STATE_DROGUE_DESCENT  = 6,
    STATE_MAIN_DESCENT    = 7,
    STATE_LANDED          = 8,
    STATE_ABORT           = 9,
    STATE_COUNT
};

const char *flightStateName(FlightState s);

// Inputs the state machine uses to advance.
struct StateInputs {
    uint32_t t_ms;
    float    altitude_agl_m;
    float    velocity_ms;
    float    accel_g;          // axial acceleration in g (1.0 = stationary up)
    bool     arm_switch;       // true when physical key switch in armed pos
    bool     gps_fix;
};

class StateMachine {
public:
    StateMachine();

    void begin();
    FlightState state() const { return _state; }

    // Advance the state machine. Returns the *new* state if a transition
    // happened this tick, else STATE_COUNT (sentinel).
    FlightState update(const StateInputs &in);

    // Time spent in current state (ms).
    uint32_t timeInState(uint32_t now_ms) const { return now_ms - _state_entered_ms; }

    // Time since boost started (apogee/main timeouts use this).
    uint32_t flightTime(uint32_t now_ms) const {
        if (_boost_started_ms == 0) return 0;
        return now_ms - _boost_started_ms;
    }

    uint32_t apogeeTime() const { return _apogee_ms; }

    // Externally force a transition (e.g., abort, ground command).
    void forceState(FlightState s, uint32_t now_ms);

private:
    void enter_(FlightState s, uint32_t now_ms);

    FlightState _state;
    uint32_t    _state_entered_ms;
    uint32_t    _boost_started_ms;
    uint32_t    _apogee_ms;

    // Sub-state debounce timers.
    uint32_t    _accel_above_threshold_since_ms;
    uint32_t    _velocity_below_landing_since_ms;
};

#endif // STARSHOT_STATE_MACHINE_H
