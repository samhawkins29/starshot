// =============================================================================
// Starshot Flight Computer - Configuration
// =============================================================================
// Pin assignments, flight parameters, and packet format definitions for the
// ESP32-S3 based flight computer. Centralizing these here makes hardware
// revisions and tuning safer (one place to change, no magic numbers buried in
// the rest of the code base).
// =============================================================================

#ifndef STARSHOT_CONFIG_H
#define STARSHOT_CONFIG_H

#include <Arduino.h>

// -----------------------------------------------------------------------------
// Hardware identification
// -----------------------------------------------------------------------------
#define STARSHOT_FW_VERSION_MAJOR  1
#define STARSHOT_FW_VERSION_MINOR  0
#define STARSHOT_FW_VERSION_PATCH  0
#define STARSHOT_HW_REV            "A"     // PCB revision

// -----------------------------------------------------------------------------
// Serial / debug
// -----------------------------------------------------------------------------
#define DEBUG_SERIAL_BAUD          115200
#define GPS_SERIAL_BAUD            38400   // u-blox NEO-M9N default after config
#define GPS_SERIAL                 Serial2

// -----------------------------------------------------------------------------
// GPIO pin map (ESP32-S3)
// -----------------------------------------------------------------------------
// I2C bus -- shared between IMU (LSM6DSO32) and barometer (BMP388)
#define PIN_I2C_SDA                8
#define PIN_I2C_SCL                9
#define I2C_FREQ_HZ                400000

// SPI bus -- shared between LoRa (RFM95W) and microSD card
#define PIN_SPI_SCK                12
#define PIN_SPI_MISO               13
#define PIN_SPI_MOSI               11

// LoRa radio (RFM95W / SX1276 module)
#define PIN_LORA_CS                10
#define PIN_LORA_RST               14
#define PIN_LORA_DIO0              15

// SD card
#define PIN_SD_CS                  16

// GPS UART
#define PIN_GPS_TX                 17    // ESP32 TX -> GPS RX
#define PIN_GPS_RX                 18    // ESP32 RX <- GPS TX
#define PIN_GPS_PPS                4     // 1PPS time pulse (optional)

// Parachute deployment servos
#define PIN_SERVO_DROGUE           5
#define PIN_SERVO_MAIN             6

// Ematch / pyro continuity (optional secondary deployment)
#define PIN_PYRO_DROGUE            7
#define PIN_PYRO_MAIN              42
#define PIN_PYRO_CONT_DROGUE       1     // analog continuity sense
#define PIN_PYRO_CONT_MAIN         2

// User interface
#define PIN_BUZZER                 21
#define PIN_LED_STATUS             38    // RGB onboard LED data line
#define PIN_LED_ARMED              39
#define PIN_ARM_SWITCH             40    // physical key switch, INPUT_PULLUP

// Battery monitoring
#define PIN_BATT_SENSE             3     // ADC, divided 1:2 for 1S Li-ion
#define BATT_DIVIDER_RATIO         2.0f
#define BATT_ADC_VREF              3.3f
#define BATT_ADC_RESOLUTION        4095

// I2C addresses
#define IMU_I2C_ADDR               0x6A   // LSM6DSO32 default
#define BARO_I2C_ADDR              0x77   // BMP388 default

// -----------------------------------------------------------------------------
// Servo deployment angles (degrees)
// -----------------------------------------------------------------------------
#define SERVO_DROGUE_LOCKED        15
#define SERVO_DROGUE_DEPLOYED      120
#define SERVO_MAIN_LOCKED          15
#define SERVO_MAIN_DEPLOYED        120

// -----------------------------------------------------------------------------
// Flight parameters
// -----------------------------------------------------------------------------
// Detection thresholds
#define LAUNCH_ACCEL_THRESHOLD_G   3.0f   // sustained accel to leave ARMED -> BOOST
#define LAUNCH_ACCEL_DURATION_MS   100    // accel must persist this long
#define BURNOUT_ACCEL_THRESHOLD_G  0.0f   // axial accel sign flip -> COAST
#define APOGEE_VELOCITY_THRESHOLD  0.0f   // m/s, vertical velocity zero crossing
#define LANDING_VEL_THRESHOLD      2.0f   // m/s
#define LANDING_DURATION_MS        5000   // velocity must stay below threshold

// Deployment altitudes (meters AGL)
#define MAIN_DEPLOY_ALTITUDE_M     300.0f
#define APOGEE_LOCKOUT_ALTITUDE_M  100.0f // ignore apogee detect below this AGL

// Redundant timer-based backup deployment
#define BACKUP_MAIN_TIMEOUT_MS     30000  // ms past apogee before forced main deploy

// Sensor sampling
#define IMU_SAMPLE_RATE_HZ         200
#define BARO_SAMPLE_RATE_HZ        50
#define GPS_UPDATE_RATE_HZ         10

// Telemetry rate by state (Hz)
#define TELEM_RATE_PAD_HZ          1.0f
#define TELEM_RATE_FLIGHT_HZ       10.0f
#define TELEM_RATE_LANDED_HZ       0.2f

// SD logging rate
#define LOG_RATE_PAD_HZ            5
#define LOG_RATE_FLIGHT_HZ         50
#define LOG_RATE_LANDED_HZ         1

// -----------------------------------------------------------------------------
// LoRa radio configuration (US 915 MHz ISM band)
// -----------------------------------------------------------------------------
#define LORA_FREQ_HZ               915000000UL
#define LORA_TX_POWER_DBM          17
#define LORA_BANDWIDTH             125000
#define LORA_SPREADING_FACTOR      9      // SF9 -> ~1.8 kbps, ~5km LOS
#define LORA_CODING_RATE           5      // 4/5
#define LORA_PREAMBLE_LEN          8
#define LORA_SYNC_WORD             0x5A   // unique to Starshot

// -----------------------------------------------------------------------------
// Telemetry packet format -- 26 bytes total (24 payload + 2 CRC), little-endian
// -----------------------------------------------------------------------------
// Off  Size  Type      Field
//  0   1     uint8     state (high nibble = magic 0xA, low nibble = FlightState)
//  1   4     uint32    time_ms
//  5   4     int32     lat_e7   (degrees * 1e7)
//  9   4     int32     lon_e7
// 13   2     int16     alt_baro (meters AGL)
// 15   2     int16     alt_gps  (meters MSL)
// 17   2     int16     vel_cms  (cm/s, vertical, signed)
// 19   2     int16     accel_cg (hundredths of g, signed)
// 21   1     int8      temp_c
// 22   1     uint8     battery_pct (0-100)
// 23   1     uint8     flags
// 24   2     uint16    CRC-16/CCITT-FALSE over bytes 0..23
//
// flags bits (LSB first):
//   0  gps_fix  1  armed  2  drogue  3  main
//   4  pyro_cont_d  5  pyro_cont_m  6  sd_ok  7  low_batt
// -----------------------------------------------------------------------------
#define TELEM_PAYLOAD_SIZE         24
#define TELEM_PACKET_SIZE          26
#define TELEM_MAGIC_NIBBLE         0xA0

// flag bit masks
#define TELEM_FLAG_GPS_FIX         0x01
#define TELEM_FLAG_ARMED           0x02
#define TELEM_FLAG_DROGUE_DEPLOYED 0x04
#define TELEM_FLAG_MAIN_DEPLOYED   0x08
#define TELEM_FLAG_PYRO_CONT_D     0x10
#define TELEM_FLAG_PYRO_CONT_M     0x20
#define TELEM_FLAG_SD_OK           0x40
#define TELEM_FLAG_LOWBATT         0x80

// -----------------------------------------------------------------------------
// Physical constants (ISA standard atmosphere, sea level)
// -----------------------------------------------------------------------------
#define SEA_LEVEL_PRESSURE_PA      101325.0f
#define SEA_LEVEL_TEMP_K           288.15f
#define LAPSE_RATE_K_PER_M         0.0065f
#define R_SPECIFIC_AIR             287.05f   // J/(kg*K)
#define G0                         9.80665f  // m/s^2

// -----------------------------------------------------------------------------
// Buffer / queue sizes
// -----------------------------------------------------------------------------
#define LOG_BUFFER_LINES           32        // CSV lines buffered before SD flush
#define LOG_LINE_MAX               192       // max characters per CSV line

#endif // STARSHOT_CONFIG_H
