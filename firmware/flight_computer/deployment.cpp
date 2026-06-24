// =============================================================================
// Starshot - Deployment implementation
// =============================================================================

#include "deployment.h"
#include "config.h"

#include <Arduino.h>
#include <ESP32Servo.h>

namespace {
    Servo g_drogue_servo;
    Servo g_main_servo;
}

Deployment::Deployment()
    : _drogue_deployed(false), _main_deployed(false), _safed(false) {}

void Deployment::begin() {
    // Servo timer allocation -- the ESP32Servo library multiplexes timers; we
    // explicitly assign so we don't conflict with LEDC channels.
    ESP32PWM::allocateTimer(0);
    ESP32PWM::allocateTimer(1);

    g_drogue_servo.setPeriodHertz(50);
    g_main_servo.setPeriodHertz(50);
    g_drogue_servo.attach(PIN_SERVO_DROGUE, 500, 2400);
    g_main_servo.attach(PIN_SERVO_MAIN,    500, 2400);

    writeServo_(PIN_SERVO_DROGUE, SERVO_DROGUE_LOCKED);
    writeServo_(PIN_SERVO_MAIN,   SERVO_MAIN_LOCKED);

    pinMode(PIN_PYRO_DROGUE, OUTPUT);
    pinMode(PIN_PYRO_MAIN,   OUTPUT);
    digitalWrite(PIN_PYRO_DROGUE, LOW);
    digitalWrite(PIN_PYRO_MAIN,   LOW);

    pinMode(PIN_PYRO_CONT_DROGUE, INPUT);
    pinMode(PIN_PYRO_CONT_MAIN,   INPUT);
}

void Deployment::writeServo_(uint8_t pin, int angle_deg) {
    if (pin == PIN_SERVO_DROGUE) g_drogue_servo.write(angle_deg);
    if (pin == PIN_SERVO_MAIN)   g_main_servo.write(angle_deg);
}

void Deployment::firePyro_(uint8_t pin, uint32_t pulse_ms) {
    digitalWrite(pin, HIGH);
    delay(pulse_ms);
    digitalWrite(pin, LOW);
}

void Deployment::deployDrogue() {
    if (_safed || _drogue_deployed) return;
    writeServo_(PIN_SERVO_DROGUE, SERVO_DROGUE_DEPLOYED);
    // Optional ematch for redundancy: 250 ms pulse.
    firePyro_(PIN_PYRO_DROGUE, 250);
    _drogue_deployed = true;
}

void Deployment::deployMain() {
    if (_safed || _main_deployed) return;
    writeServo_(PIN_SERVO_MAIN, SERVO_MAIN_DEPLOYED);
    firePyro_(PIN_PYRO_MAIN, 250);
    _main_deployed = true;
}

bool Deployment::drogueContinuity() {
    int v = analogRead(PIN_PYRO_CONT_DROGUE);
    // Continuity present when the divider reads above ~30 % of full scale.
    // (Wired so an intact ematch pulls the pin high through a 10k resistor;
    // a missing or fired ematch reads near 0.)
    return v > 1200;
}

bool Deployment::mainContinuity() {
    int v = analogRead(PIN_PYRO_CONT_MAIN);
    return v > 1200;
}

void Deployment::safe() {
    _safed = true;
    digitalWrite(PIN_PYRO_DROGUE, LOW);
    digitalWrite(PIN_PYRO_MAIN,   LOW);
}
