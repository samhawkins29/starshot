// =============================================================================
// Starshot - Recovery system / deployment
// =============================================================================
// Owns the parachute servos and the optional pyro channels. Designed to be
// triple-redundant on the main chute deployment path:
//   1. Velocity zero-crossing (apogee detector) commands drogue.
//   2. Barometric main-deploy altitude commands main.
//   3. Backup timer (config.h: BACKUP_MAIN_TIMEOUT_MS) commands main.
// At any time, an external command (ground uplink CMD_DEPLOY_NOW) can also
// fire deployment.
// =============================================================================

#ifndef STARSHOT_DEPLOYMENT_H
#define STARSHOT_DEPLOYMENT_H

#include <stdint.h>

class Deployment {
public:
    Deployment();

    // Configure servo PWM channels and pyro outputs.
    void begin();

    // The state machine calls these once per tick.
    void deployDrogue();
    void deployMain();

    // Diagnostics.
    bool drogueDeployed() const { return _drogue_deployed; }
    bool mainDeployed()   const { return _main_deployed;   }

    // Continuity test on pyro channels (read once at startup and periodically
    // on the pad). Implemented as analogRead on PIN_PYRO_CONT_*.
    bool drogueContinuity();
    bool mainContinuity();

    // Hard-disable any future deployment (used after LANDED or on ABORT-but-
    // chute-already-deployed). Idempotent.
    void safe();

private:
    void writeServo_(uint8_t pin, int angle_deg);
    void firePyro_(uint8_t pin, uint32_t pulse_ms);

    bool _drogue_deployed;
    bool _main_deployed;
    bool _safed;
};

#endif // STARSHOT_DEPLOYMENT_H
