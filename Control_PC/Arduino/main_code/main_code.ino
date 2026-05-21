#include <Dynamixel2Arduino.h>

#define DXL_SERIAL Serial1
#define DEBUG_SERIAL Serial

const uint8_t DXL_DIR_PIN = 2;
const uint8_t ESTOP_BUTTON_PIN = 3;
const float DXL_PROTOCOL_VERSION = 2.0;
const uint32_t DXL_BAUD = 1000000;

Dynamixel2Arduino dxl(DXL_SERIAL, DXL_DIR_PIN);
using namespace ControlTableItem;

// -------------------- IDs --------------------
const uint8_t MOTOR_IDS[] = { 1, 2, 3, 4, 5, 6, 7, 8, 9 };
const size_t MOTOR_COUNT = sizeof(MOTOR_IDS) / sizeof(MOTOR_IDS[0]);

// -------------------- Geometry / unit conversion --------------------
const int32_t CENTER_TICK = 2048;
const float TICK_PER_DEG = 4096.0f / 360.0f;
const float VEL_RAW_TO_DEG_PER_SEC = 0.229f * 6.0f;  // 1.374 deg/s per raw unit
const int32_t ZERO_REPORT_SNAP_TICKS = 20;           // about 1.76 deg

// joint zero offsets in tick
int32_t zeroOffsetTick[MOTOR_COUNT] = { 0, 0, 0, 0, 0, 0, 0, 0, 0 };
bool motorOnline[MOTOR_COUNT] = { false, false, false, false, false, false, false, false, false };

// -------------------- Time-based profile settings --------------------
const uint32_t HOME_MOVE_TIME_MS = 10000;
const uint32_t HOME_ACC_TIME_MS = 3000;

const uint32_t RUN_MOVE_TIME_MS = 3000;
const uint32_t RUN_ACC_TIME_MS = 1000;

// The 2XC gripper motor does not support current-based position mode. Use PWM
// mode for ID 9 so the gripper can keep applying a bounded force after contact
// without fighting for an exact final angle.
const uint8_t GRIPPER_MOTOR_ID = 9;
const uint8_t GRIPPER_SIBLING_MOTOR_ID = 8;
const size_t GRIPPER_INDEX = 8;
const float GRIPPER_OPEN_DEG = -20.0f;
const float GRIPPER_CLOSE_DEG = 10.0f;
const float GRIPPER_SOFT_HOME_DEG = 0.0f;
const float GRIPPER_CLOSE_THRESHOLD_DEG = -5.0f;
// PWM stop is now angle-based rather than time-based.
// Open: keep opening PWM until the gripper reaches about -45 deg.
// Close: keep closing PWM until the gripper reaches about +10 deg.
// If an object prevents reaching the close target, the close PWM keeps applying bounded force.
const float GRIPPER_OPEN_STOP_TOLERANCE_DEG = 2.0f;
const float GRIPPER_CLOSE_STOP_TOLERANCE_DEG = 1.0f;
const uint8_t DXL_SHUTDOWN_OVERLOAD_BIT = 0x20;
const bool ARM_OVERLOAD_SHUTDOWN_ON_CONFIG = false;
const int32_t GRIPPER_OPEN_PWM_RAW = -180;
const int32_t GRIPPER_CLOSE_PWM_RAW = 885;
const int32_t GRIPPER_HOLD_PWM_RAW = 80;
const uint32_t GRIPPER_CLOSE_PWM_RAMP_MS = 1000;
const int32_t GRIPPER_CLOSE_PWM_START_RAW = 120;
const int8_t GRIPPER_PWM_DIRECTION = 1;
int16_t gripperOpenCurrentRaw = 60;
int16_t gripperCloseCurrentRaw = 120;
int16_t gripperHoldCurrentRaw = 80;
int32_t gripperPwmLimitRaw = 885;
int32_t gripperOpenPwmRaw = GRIPPER_OPEN_PWM_RAW;
int32_t gripperClosePwmRaw = GRIPPER_CLOSE_PWM_RAW;
int32_t gripperHoldPwmRaw = GRIPPER_HOLD_PWM_RAW;
uint32_t gripperClosePwmRampMs = GRIPPER_CLOSE_PWM_RAMP_MS;
int32_t gripperClosePwmStartRaw = GRIPPER_CLOSE_PWM_START_RAW;
bool gripperPwmModeActive = false;

enum GripperPwmAction {
  GRIPPER_PWM_IDLE,
  GRIPPER_PWM_OPENING,
  GRIPPER_PWM_CLOSING
};

GripperPwmAction gripperPwmAction = GRIPPER_PWM_IDLE;
float gripperPwmTargetDeg = GRIPPER_OPEN_DEG;
uint32_t gripperPwmActionStartMs = 0;

// ESTOP keeps torque on and overwrites the current goal with the measured
// present position. Use a very short time-based profile only for this hold so
// an already queued motion is interrupted as quickly as position mode allows.
const uint32_t ESTOP_HOLD_MOVE_TIME_MS = 1;
const uint32_t ESTOP_HOLD_ACC_TIME_MS = 1;
const uint8_t ESTOP_HOLD_REWRITE_COUNT = 3;

// Real hardware bring-up should never move immediately after reset. Keep the
// arm holding its current posture first, then send "home" manually after status
// looks sane.
const bool AUTO_HOME_ON_BOOT = false;

// -------------------- State streaming --------------------
const uint32_t DEFAULT_STREAM_INTERVAL_MS = 200;  // 5 Hz, keeps Dynamixel bus load modest.
const uint32_t MIN_STREAM_INTERVAL_MS = 50;
const uint32_t MAX_STREAM_INTERVAL_MS = 2000;
bool streamEnabled = true;
uint32_t lastStreamMs = 0;
uint32_t streamIntervalMs = DEFAULT_STREAM_INTERVAL_MS;

const uint32_t SERIAL_WAIT_TIMEOUT_MS = 1500;
const uint32_t ERROR_REFRESH_INTERVAL_MS = 1000;
const uint32_t GRIPPER_PWM_SERVICE_INTERVAL_MS = 50;
int32_t cachedHardwareError[MOTOR_COUNT] = { -1, -1, -1, -1, -1, -1, -1, -1, -1 };
uint32_t lastErrorRefreshMs = 0;
uint32_t lastGripperPwmServiceMs = 0;

const uint32_t MOTOR_ONLINE_CHECK_INTERVAL_MS = 1000;
const uint32_t REINIT_STABLE_WAIT_MS = 1000;
uint32_t lastMotorOnlineCheckMs = 0;
uint32_t reinitWaitStartMs = 0;
bool motorWasOffline = false;
bool autoReinitEnabled = true;

// -------------------- State machine --------------------
enum ControllerMode {
  BOOT_HOLD,
  BOOT_HOMING,
  READY,
  RECOVERING,
  REINIT_WAIT,
  REINITIALIZING,
  ESTOP
};

ControllerMode mode = BOOT_HOLD;

uint32_t homeStartMs = 0;
bool homeCommandIssued = false;

uint32_t recoverStartMs = 0;
bool recoverCommandIssued = false;

// -------------------- Target handling --------------------
float latestTargetDeg[MOTOR_COUNT] = { 0, 0, 0, 0, 0, 0, 0, 0, 0 };
bool latestTargetDirty = false;

// Per-motor command limits in Arduino degree units.
// Motor 2 (shoulder pitch) and motor 4 (elbow pitch)
// are one-sided in the current hardware layout, so negative commands are
// clamped before converting to Dynamixel ticks. Keep this table aligned with
// parametric_arm_control/config/arduino_bridge.yaml.
const float MOTOR_MIN_DEG[MOTOR_COUNT] = {
  -160.0f, 0.0f, -180.0f, 0.0f, -180.0f, -120.0f, -90.0f, -180.0f, -90.0f
};
const float MOTOR_MAX_DEG[MOTOR_COUNT] = {
  160.0f, 180.0f, 180.0f, 180.0f, 180.0f, 120.0f, 90.0f, 180.0f, 10.0f
};

// Per-motor software zero in Dynamixel single-turn ticks.
// ID2 keeps 0 tick as zero because the current hardware already works there.
// ID4 uses 1024 tick as software zero to avoid the 0/4096 wrap boundary that
// caused a full-turn motion after power cycling.
const int32_t MOTOR_ZERO_TICK[MOTOR_COUNT] = {
  2048, 1024, 2048, 1024, 2048, 2048, 2048, 2048, 2048
};

// Hardware joints must not use extended-position multi-turn semantics during
// normal operation. After power cycling, extended position can reinterpret the
// turn count and choose a full rotation path. Use OP_POSITION and keep joint
// zero away from the 0/4096 boundary instead.
const bool MOTOR_USE_EXTENDED_POSITION[MOTOR_COUNT] = {
  false, false, false, false, false, false, false, false, false
};

// -------------------- Local ESTOP / hold-stop --------------------
bool estopLatched = false;
volatile bool localEstopRequested = false;
uint32_t lastLocalEstopMs = 0;
const uint32_t ESTOP_DEBOUNCE_MS = 150;

// -------------------- Serial command buffer --------------------
const size_t SERIAL_LINE_BUFFER_SIZE = 256;
char lineBuf[SERIAL_LINE_BUFFER_SIZE];
size_t lineBufLen = 0;
bool lineBufOverflow = false;

// ============================================================
// Utility
// ============================================================

const char* modeName() {
  switch (mode) {
    case BOOT_HOLD: return "BOOT_HOLD";
    case BOOT_HOMING: return "BOOT_HOMING";
    case READY: return "READY";
    case RECOVERING: return "RECOVERING";
    case REINIT_WAIT: return "REINIT_WAIT";
    case REINITIALIZING: return "REINITIALIZING";
    case ESTOP: return "ESTOP";
  }
  return "UNKNOWN";
}

void onLocalEstopInterrupt() {
  localEstopRequested = true;
}

int findMotorIndexById(uint8_t id) {
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (MOTOR_IDS[i] == id) return (int)i;
  }
  return -1;
}

int32_t degToTick(size_t idx, float deg) {
  if (deg < MOTOR_MIN_DEG[idx]) deg = MOTOR_MIN_DEG[idx];
  if (deg > MOTOR_MAX_DEG[idx]) deg = MOTOR_MAX_DEG[idx];

  float zeroTick = (float)MOTOR_ZERO_TICK[idx];
  float raw = zeroTick + zeroOffsetTick[idx] + deg * TICK_PER_DEG;
  if (!MOTOR_USE_EXTENDED_POSITION[idx]) {
    if (raw < 0.0f) raw = 0.0f;
    if (raw > 4095.0f) raw = 4095.0f;
  }
  return (int32_t)(raw + 0.5f);
}

bool isGripperIndex(size_t idx) {
  return idx == GRIPPER_INDEX && MOTOR_IDS[idx] == GRIPPER_MOTOR_ID;
}

bool isGripperCloseTargetDeg(float deg) {
  return deg >= GRIPPER_CLOSE_THRESHOLD_DEG;
}

int32_t gripperClosePwmForElapsed(uint32_t elapsedMs);

int32_t gripperPwmForTargetDeg(float deg) {
  if (isGripperCloseTargetDeg(deg)) {
    return gripperClosePwmForElapsed((uint32_t)(millis() - gripperPwmActionStartMs));
  }
  return GRIPPER_PWM_DIRECTION * gripperOpenPwmRaw;
}

int32_t gripperClosePwmForElapsed(uint32_t elapsedMs) {
  int32_t target = abs(gripperClosePwmRaw);
  int32_t start = abs(gripperClosePwmStartRaw);
  if (target <= 0) return 0;
  if (start <= 0) start = target;
  if (start > target) start = target;

  if (gripperClosePwmRampMs == 0 || elapsedMs >= gripperClosePwmRampMs) {
    return GRIPPER_PWM_DIRECTION * target;
  }

  float ratio = (float)elapsedMs / (float)gripperClosePwmRampMs;
  int32_t pwm = start + (int32_t)((target - start) * ratio + 0.5f);
  return GRIPPER_PWM_DIRECTION * pwm;
}

void scheduleGripperHoldPwm(float targetDeg) {
  gripperPwmTargetDeg = targetDeg;
  gripperPwmActionStartMs = millis();

  if (isGripperCloseTargetDeg(targetDeg)) {
    gripperPwmAction = GRIPPER_PWM_CLOSING;
  } else {
    gripperPwmAction = GRIPPER_PWM_OPENING;
  }
}

float clampMotorDeg(size_t idx, float deg) {
  if (deg < MOTOR_MIN_DEG[idx]) return MOTOR_MIN_DEG[idx];
  if (deg > MOTOR_MAX_DEG[idx]) return MOTOR_MAX_DEG[idx];
  return deg;
}

int32_t wrapDeltaTicks(int32_t delta) {
  while (delta > 2048) delta -= 4096;
  while (delta < -2048) delta += 4096;
  return delta;
}

float tickToDeg(size_t idx, int32_t posTick) {
  float zeroTick = (float)MOTOR_ZERO_TICK[idx];
  int32_t delta = (int32_t)(posTick - zeroTick - zeroOffsetTick[idx]);
  delta = wrapDeltaTicks(delta);
  if (abs(delta) <= ZERO_REPORT_SNAP_TICKS) {
    delta = 0;
  }
  return delta * 360.0f / 4096.0f;
}

float velRawToDegPerSec(int32_t velRaw) {
  return velRaw * VEL_RAW_TO_DEG_PER_SEC;
}

bool parseAnglesPayload(const String& payload, float outDeg[MOTOR_COUNT]) {
  int start = 0;
  int idx = 0;

  while (idx < (int)MOTOR_COUNT) {
    int comma = payload.indexOf(',', start);
    String token = (comma == -1) ? payload.substring(start) : payload.substring(start, comma);

    token.trim();
    if (token.length() == 0) return false;

    outDeg[idx] = token.toFloat();
    idx++;

    if (comma == -1) break;
    start = comma + 1;
  }

  return idx == (int)MOTOR_COUNT;
}

// ============================================================
// Motor configuration
// ============================================================

bool writeOverloadShutdownBit(uint8_t id, bool enabled) {
  uint8_t oldShutdown = (uint8_t)dxl.readControlTableItem(SHUTDOWN, id);
  uint8_t newShutdown = enabled
                          ? (oldShutdown | DXL_SHUTDOWN_OVERLOAD_BIT)
                          : (oldShutdown & ~DXL_SHUTDOWN_OVERLOAD_BIT);
  if (oldShutdown == newShutdown) {
    return true;
  }
  return dxl.writeControlTableItem(SHUTDOWN, id, newShutdown);
}

void setArmOverloadShutdown(bool enabled) {
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (isGripperIndex(i)) continue;

    uint8_t id = MOTOR_IDS[i];
    if (!dxl.ping(id)) {
      DEBUG_SERIAL.print("arm_shutdown,id=");
      DEBUG_SERIAL.print(id);
      DEBUG_SERIAL.println(",not_found");
      continue;
    }

    int32_t present = dxl.readControlTableItem(PRESENT_POSITION, id);
    dxl.torqueOff(id);
    delay(20);
    uint8_t oldShutdown = (uint8_t)dxl.readControlTableItem(SHUTDOWN, id);
    bool writeOk = writeOverloadShutdownBit(id, enabled);
    uint8_t confirmed = (uint8_t)dxl.readControlTableItem(SHUTDOWN, id);
    dxl.writeControlTableItem(GOAL_POSITION, id, present);
    dxl.torqueOn(id);
    delay(20);

    DEBUG_SERIAL.print("arm_shutdown,id=");
    DEBUG_SERIAL.print(id);
    DEBUG_SERIAL.print(",overload=");
    DEBUG_SERIAL.print(enabled ? "on" : "off");
    DEBUG_SERIAL.print(",old=");
    DEBUG_SERIAL.print(oldShutdown);
    DEBUG_SERIAL.print(",confirmed=");
    DEBUG_SERIAL.print(confirmed);
    DEBUG_SERIAL.print(",ok=");
    DEBUG_SERIAL.println(writeOk ? 1 : 0);
  }
}

void setTimeBasedProfile(uint8_t id, uint32_t moveTimeMs, uint32_t accTimeMs) {
  int index = findMotorIndexById(id);
  dxl.torqueOff(id);
  delay(20);

  if (index >= 0 && isGripperIndex((size_t)index)) {
    // 2XC/2XL-style dual-axis actuators have separate IDs but share one
    // module. EEPROM writes such as Operating Mode / PWM_LIMIT require torque
    // off on both axes, not only on the axis being configured.
    bool siblingOnline = GRIPPER_SIBLING_MOTOR_ID != id && dxl.ping(GRIPPER_SIBLING_MOTOR_ID);
    int32_t siblingPresent = 0;
    if (siblingOnline) {
      siblingPresent = dxl.readControlTableItem(PRESENT_POSITION, GRIPPER_SIBLING_MOTOR_ID);
      dxl.torqueOff(GRIPPER_SIBLING_MOTOR_ID);
      delay(20);
    }
    bool modeSet = dxl.setOperatingMode(id, OP_PWM);
    int32_t opMode = dxl.readControlTableItem(OPERATING_MODE, id);
    gripperPwmModeActive = modeSet && opMode == OP_PWM;
    dxl.writeControlTableItem(PWM_LIMIT, id, gripperPwmLimitRaw);
    dxl.setGoalPWM(id, 0, UNIT_RAW);
    DEBUG_SERIAL.print("gripper_pwm_mode,active=");
    DEBUG_SERIAL.print(gripperPwmModeActive ? 1 : 0);
    DEBUG_SERIAL.print(",opMode=");
    DEBUG_SERIAL.print(opMode);
    DEBUG_SERIAL.print(",pwmLimit=");
    DEBUG_SERIAL.println(gripperPwmLimitRaw);
    if (siblingOnline) {
      dxl.writeControlTableItem(GOAL_POSITION, GRIPPER_SIBLING_MOTOR_ID, siblingPresent);
      dxl.torqueOn(GRIPPER_SIBLING_MOTOR_ID);
      delay(20);
    }
  } else if (index >= 0 && MOTOR_USE_EXTENDED_POSITION[index]) {
    writeOverloadShutdownBit(id, ARM_OVERLOAD_SHUTDOWN_ON_CONFIG);
    dxl.setOperatingMode(id, OP_EXTENDED_POSITION);
  } else {
    writeOverloadShutdownBit(id, ARM_OVERLOAD_SHUTDOWN_ON_CONFIG);
    dxl.setOperatingMode(id, OP_POSITION);
  }

  // Drive Mode bit2 = 1 -> Time-based Profile
  uint8_t driveMode = dxl.readControlTableItem(DRIVE_MODE, id);
  driveMode |= 0x04;
  dxl.writeControlTableItem(DRIVE_MODE, id, driveMode);

  dxl.writeControlTableItem(PROFILE_ACCELERATION, id, (int32_t)accTimeMs);
  dxl.writeControlTableItem(PROFILE_VELOCITY, id, (int32_t)moveTimeMs);

  // Prevent a jump on torque enable by making the servo hold its current
  // reported position before torque is turned on.
  int32_t present = dxl.readControlTableItem(PRESENT_POSITION, id);
  dxl.writeControlTableItem(GOAL_POSITION, id, present);
  delay(10);

  dxl.torqueOn(id);
  delay(20);
}

void configureAllMotorsTimeBased(uint32_t moveTimeMs, uint32_t accTimeMs) {
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    uint8_t id = MOTOR_IDS[i];
    if (dxl.ping(id)) {
      motorOnline[i] = true;
      setTimeBasedProfile(id, moveTimeMs, accTimeMs);
      DEBUG_SERIAL.print("ID ");
      DEBUG_SERIAL.print(id);
      DEBUG_SERIAL.println(" configured");
    } else {
      motorOnline[i] = false;
      DEBUG_SERIAL.print("ID ");
      DEBUG_SERIAL.print(id);
      DEBUG_SERIAL.println(" not found");
    }
  }
}

void setProfileOnly(uint8_t id, uint32_t moveTimeMs, uint32_t accTimeMs) {
  dxl.writeControlTableItem(PROFILE_ACCELERATION, id, (int32_t)accTimeMs);
  dxl.writeControlTableItem(PROFILE_VELOCITY, id, (int32_t)moveTimeMs);
}

void setAllOnlineProfiles(uint32_t moveTimeMs, uint32_t accTimeMs) {
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (!motorOnline[i]) continue;
    setProfileOnly(MOTOR_IDS[i], moveTimeMs, accTimeMs);
  }

  DEBUG_SERIAL.print("profile,move_ms=");
  DEBUG_SERIAL.print(moveTimeMs);
  DEBUG_SERIAL.print(",acc_ms=");
  DEBUG_SERIAL.println(accTimeMs);
}

// ============================================================
// Goal send
// ============================================================

void sendAllGoalsFromDegArray(const float degs[MOTOR_COUNT]) {
  if (mode == ESTOP) return;

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (!motorOnline[i]) continue;
    uint8_t id = MOTOR_IDS[i];
    int32_t goal = degToTick(i, degs[i]);
    if (isGripperIndex(i)) {
      if (gripperPwmModeActive) {
        scheduleGripperHoldPwm(degs[i]);
        dxl.setGoalPWM(id, gripperPwmForTargetDeg(degs[i]), UNIT_RAW);
      } else {
        dxl.writeControlTableItem(GOAL_POSITION, id, goal);
      }
      continue;
    }
    dxl.writeControlTableItem(GOAL_POSITION, id, goal);
  }
}

void sendGripperGoal(float targetDeg, int16_t currentRaw, const char* label) {
  if (mode == ESTOP) {
    DEBUG_SERIAL.println("error,estop_latched");
    return;
  }
  if (!motorOnline[GRIPPER_INDEX]) {
    DEBUG_SERIAL.println("error,gripper_not_found");
    return;
  }

  float safeDeg = clampMotorDeg(GRIPPER_INDEX, targetDeg);
  int32_t goal = degToTick(GRIPPER_INDEX, safeDeg);
  uint8_t id = MOTOR_IDS[GRIPPER_INDEX];

  if (gripperPwmModeActive) {
    scheduleGripperHoldPwm(safeDeg);
    dxl.setGoalPWM(id, gripperPwmForTargetDeg(safeDeg), UNIT_RAW);
  } else {
    dxl.writeControlTableItem(GOAL_POSITION, id, goal);
  }
  latestTargetDeg[GRIPPER_INDEX] = safeDeg;

  DEBUG_SERIAL.print("gripper,");
  DEBUG_SERIAL.print(label);
  DEBUG_SERIAL.print(",deg=");
  DEBUG_SERIAL.print(safeDeg, 3);
  DEBUG_SERIAL.print(",pwm=");
  DEBUG_SERIAL.println(gripperPwmForTargetDeg(safeDeg));
}

void setGripperOverloadShutdown(bool enabled) {
  if (!dxl.ping(GRIPPER_MOTOR_ID)) {
    DEBUG_SERIAL.println("error,gripper_not_found");
    return;
  }

  bool siblingOnline = GRIPPER_SIBLING_MOTOR_ID != GRIPPER_MOTOR_ID && dxl.ping(GRIPPER_SIBLING_MOTOR_ID);
  int32_t siblingPresent = 0;
  int32_t gripperPresent = dxl.readControlTableItem(PRESENT_POSITION, GRIPPER_MOTOR_ID);
  if (siblingOnline) {
    siblingPresent = dxl.readControlTableItem(PRESENT_POSITION, GRIPPER_SIBLING_MOTOR_ID);
    dxl.torqueOff(GRIPPER_SIBLING_MOTOR_ID);
    delay(20);
  }

  dxl.torqueOff(GRIPPER_MOTOR_ID);
  delay(20);

  uint8_t oldShutdown = (uint8_t)dxl.readControlTableItem(SHUTDOWN, GRIPPER_MOTOR_ID);
  uint8_t newShutdown = enabled
                          ? (oldShutdown | DXL_SHUTDOWN_OVERLOAD_BIT)
                          : (oldShutdown & ~DXL_SHUTDOWN_OVERLOAD_BIT);
  dxl.writeControlTableItem(SHUTDOWN, GRIPPER_MOTOR_ID, newShutdown);

  dxl.writeControlTableItem(GOAL_POSITION, GRIPPER_MOTOR_ID, gripperPresent);
  dxl.torqueOn(GRIPPER_MOTOR_ID);
  delay(20);

  if (siblingOnline) {
    dxl.writeControlTableItem(GOAL_POSITION, GRIPPER_SIBLING_MOTOR_ID, siblingPresent);
    dxl.torqueOn(GRIPPER_SIBLING_MOTOR_ID);
    delay(20);
  }

  uint8_t confirmed = (uint8_t)dxl.readControlTableItem(SHUTDOWN, GRIPPER_MOTOR_ID);
  DEBUG_SERIAL.print("gripper_shutdown,overload=");
  DEBUG_SERIAL.print(enabled ? "on" : "off");
  DEBUG_SERIAL.print(",old=");
  DEBUG_SERIAL.print(oldShutdown);
  DEBUG_SERIAL.print(",new=");
  DEBUG_SERIAL.print(newShutdown);
  DEBUG_SERIAL.print(",confirmed=");
  DEBUG_SERIAL.println(confirmed);
}

void holdCurrentPosture(const char* reason, bool fastHold) {
  latestTargetDirty = false;

  DEBUG_SERIAL.print("hold,");
  DEBUG_SERIAL.println(reason);

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (!motorOnline[i]) continue;

    uint8_t id = MOTOR_IDS[i];
    dxl.torqueOn(id);

    if (fastHold) {
      setProfileOnly(id, ESTOP_HOLD_MOVE_TIME_MS, ESTOP_HOLD_ACC_TIME_MS);
    }

    int32_t present = 0;
    uint8_t rewriteCount = fastHold ? ESTOP_HOLD_REWRITE_COUNT : 1;
    for (uint8_t pass = 0; pass < rewriteCount; pass++) {
      present = dxl.readControlTableItem(PRESENT_POSITION, id);
      dxl.writeControlTableItem(GOAL_POSITION, id, present);
      if (fastHold) delay(2);
    }

    latestTargetDeg[i] = tickToDeg(i, present);
  }
}

void manualTorqueOffAll() {
  latestTargetDirty = false;
  gripperPwmAction = GRIPPER_PWM_IDLE;

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (!motorOnline[i]) continue;
    uint8_t id = MOTOR_IDS[i];
    int32_t present = dxl.readControlTableItem(PRESENT_POSITION, id);
    latestTargetDeg[i] = tickToDeg(i, present);
    dxl.writeControlTableItem(GOAL_POSITION, id, present);
    dxl.torqueOff(id);
    delay(5);
  }

  DEBUG_SERIAL.println("torque,off");
}

void manualTorqueOnHoldAll() {
  latestTargetDirty = false;

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (!motorOnline[i]) continue;
    uint8_t id = MOTOR_IDS[i];
    int32_t present = dxl.readControlTableItem(PRESENT_POSITION, id);
    dxl.writeControlTableItem(GOAL_POSITION, id, present);
    latestTargetDeg[i] = tickToDeg(i, present);
    dxl.torqueOn(id);
    delay(10);
  }

  DEBUG_SERIAL.println("torque,on_hold");
}

void issueHomeGoal() {
  float zeros[MOTOR_COUNT];
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    zeros[i] = 0.0f;
  }
  sendAllGoalsFromDegArray(zeros);
}

// ============================================================
// Status / streaming
// ============================================================

void printStatus() {
  DEBUG_SERIAL.println("=== STATUS ===");
  DEBUG_SERIAL.print("mode=");
  DEBUG_SERIAL.print(modeName());
  DEBUG_SERIAL.print(" | estopLatched=");
  DEBUG_SERIAL.print(estopLatched ? 1 : 0);
  DEBUG_SERIAL.print(" | estopPin=");
  DEBUG_SERIAL.print(digitalRead(ESTOP_BUTTON_PIN) == LOW ? "PRESSED" : "released");
  DEBUG_SERIAL.print(" | autoReinit=");
  DEBUG_SERIAL.println(autoReinitEnabled ? 1 : 0);

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    uint8_t id = MOTOR_IDS[i];

    if (!dxl.ping(id)) {
      DEBUG_SERIAL.print("ID ");
      DEBUG_SERIAL.print(id);
      DEBUG_SERIAL.println(": not found");
      continue;
    }

    int32_t torque = dxl.readControlTableItem(TORQUE_ENABLE, id);
    int32_t hwErr = dxl.readControlTableItem(HARDWARE_ERROR_STATUS, id);
    int32_t posTick = dxl.readControlTableItem(PRESENT_POSITION, id);
    int32_t velRaw = dxl.readControlTableItem(PRESENT_VELOCITY, id);
    int32_t homeOff = dxl.readControlTableItem(HOMING_OFFSET, id);
    int32_t drv = dxl.readControlTableItem(DRIVE_MODE, id);
    int32_t opm = dxl.readControlTableItem(OPERATING_MODE, id);
    int32_t acc = dxl.readControlTableItem(PROFILE_ACCELERATION, id);
    int32_t velProf = dxl.readControlTableItem(PROFILE_VELOCITY, id);

    int32_t presentCurrent = dxl.readControlTableItem(PRESENT_CURRENT, id);
    int32_t presentVoltage = dxl.readControlTableItem(PRESENT_INPUT_VOLTAGE, id);
    int32_t presentTemp = dxl.readControlTableItem(PRESENT_TEMPERATURE, id);

    int32_t pwmLimit = dxl.readControlTableItem(PWM_LIMIT, id);
    int32_t presentPwm = dxl.readControlTableItem(PRESENT_PWM, id);
    int32_t goalPwm = dxl.readControlTableItem(GOAL_PWM, id);

    int32_t currentLimit = dxl.readControlTableItem(CURRENT_LIMIT, id);
    int32_t goalCurrent = dxl.readControlTableItem(GOAL_CURRENT, id);

    DEBUG_SERIAL.print("ID ");
    DEBUG_SERIAL.print(id);
    DEBUG_SERIAL.print(" | torque=");
    DEBUG_SERIAL.print(torque);
    DEBUG_SERIAL.print(" | hwErr=");
    DEBUG_SERIAL.print(hwErr);
    DEBUG_SERIAL.print(" | posDeg=");
    DEBUG_SERIAL.print(tickToDeg(i, posTick), 3);
    DEBUG_SERIAL.print(" | posTick=");
    DEBUG_SERIAL.print(posTick);
    DEBUG_SERIAL.print(" | homingOffset=");
    DEBUG_SERIAL.print(homeOff);
    DEBUG_SERIAL.print(" | velDegPerSec=");
    DEBUG_SERIAL.print(velRawToDegPerSec(velRaw), 3);
    DEBUG_SERIAL.print(" | driveMode=");
    DEBUG_SERIAL.print(drv);
    DEBUG_SERIAL.print(" | opMode=");
    DEBUG_SERIAL.print(opm);
    DEBUG_SERIAL.print(" | acc=");
    DEBUG_SERIAL.print(acc);
    DEBUG_SERIAL.print(" | profileVel=");
    DEBUG_SERIAL.print(velProf);
    DEBUG_SERIAL.print(" | presentCurrent=");
    DEBUG_SERIAL.print(presentCurrent);

    DEBUG_SERIAL.print(" | goalCurrent=");
    DEBUG_SERIAL.print(goalCurrent);

    DEBUG_SERIAL.print(" | currentLimit=");
    DEBUG_SERIAL.print(currentLimit);

    DEBUG_SERIAL.print(" | presentPwm=");
    DEBUG_SERIAL.print(presentPwm);

    DEBUG_SERIAL.print(" | goalPwm=");
    DEBUG_SERIAL.print(goalPwm);

    DEBUG_SERIAL.print(" | pwmLimit=");
    DEBUG_SERIAL.print(pwmLimit);

    DEBUG_SERIAL.print(" | voltage=");
    DEBUG_SERIAL.print(presentVoltage);

    DEBUG_SERIAL.print(" | temp=");
    DEBUG_SERIAL.println(presentTemp);
  }

  DEBUG_SERIAL.print("gripperCurrentRaw=open:");
  DEBUG_SERIAL.print(gripperOpenCurrentRaw);
  DEBUG_SERIAL.print(",close:");
  DEBUG_SERIAL.print(gripperCloseCurrentRaw);
  DEBUG_SERIAL.print(",hold:");
  DEBUG_SERIAL.print(gripperHoldCurrentRaw);
  DEBUG_SERIAL.print(",pwmMode:");
  DEBUG_SERIAL.print(gripperPwmModeActive ? 1 : 0);
  DEBUG_SERIAL.print(",pwmLimit:");
  DEBUG_SERIAL.print(gripperPwmLimitRaw);
  DEBUG_SERIAL.print(",openPwm:");
  DEBUG_SERIAL.print(gripperOpenPwmRaw);
  DEBUG_SERIAL.print(",closePwm:");
  DEBUG_SERIAL.print(gripperClosePwmRaw);
  DEBUG_SERIAL.print(",holdPwm:");
  DEBUG_SERIAL.print(gripperHoldPwmRaw);
  DEBUG_SERIAL.print(",closeRampMs:");
  DEBUG_SERIAL.print(gripperClosePwmRampMs);
  DEBUG_SERIAL.print(",closeStartPwm:");
  DEBUG_SERIAL.println(gripperClosePwmStartRaw);
}

void refreshHardwareErrorCacheIfDue() {
  uint32_t now = millis();
  if (now - lastErrorRefreshMs < ERROR_REFRESH_INTERVAL_MS) return;
  lastErrorRefreshMs = now;

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (!motorOnline[i]) {
      cachedHardwareError[i] = -1;
      continue;
    }
    cachedHardwareError[i] = dxl.readControlTableItem(HARDWARE_ERROR_STATUS, MOTOR_IDS[i]);
  }
}

bool allRequiredMotorsOnline() {
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (!motorOnline[i]) return false;
  }
  return true;
}

void enterReinitWait(const char* reason) {
  if (mode == ESTOP || estopLatched) return;
  if (!autoReinitEnabled) return;

  latestTargetDirty = false;
  reinitWaitStartMs = millis();
  mode = REINIT_WAIT;

  DEBUG_SERIAL.print("auto_reinit,wait,reason=");
  DEBUG_SERIAL.println(reason);
}

void serviceMotorOnlineCheck() {
  uint32_t now = millis();
  if (now - lastMotorOnlineCheckMs < MOTOR_ONLINE_CHECK_INTERVAL_MS) return;
  lastMotorOnlineCheckMs = now;

  bool anyOffline = false;
  bool anyReappeared = false;

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    bool wasOnline = motorOnline[i];
    bool online = dxl.ping(MOTOR_IDS[i]);

    if (wasOnline != online) {
      motorOnline[i] = online;
      cachedHardwareError[i] = online ? 0 : -1;

      DEBUG_SERIAL.print("motor_online,id=");
      DEBUG_SERIAL.print(MOTOR_IDS[i]);
      DEBUG_SERIAL.print(",online=");
      DEBUG_SERIAL.println(online ? 1 : 0);

      if (wasOnline && !online) {
        motorWasOffline = true;
      }
      if (!wasOnline && online) {
        anyReappeared = true;
      }
    }

    if (!motorOnline[i]) {
      anyOffline = true;
    }
  }

  // Dynamixel power loss while Arduino USB remains alive.
  // Stop accepting motion until all motors come back and have been reconfigured.
  if (mode == READY && anyOffline) {
    motorWasOffline = true;
    enterReinitWait("motor_offline");
    return;
  }

  if ((mode == REINIT_WAIT || mode == REINITIALIZING) && anyOffline) {
    // Keep extending the stable wait window while any required motor is still missing.
    reinitWaitStartMs = now;
    return;
  }

  if (mode == READY && anyReappeared && motorWasOffline) {
    enterReinitWait("motor_reappeared");
  }
}

void handleReinitWait() {
  if (estopLatched || mode == ESTOP) return;

  if (!allRequiredMotorsOnline()) {
    reinitWaitStartMs = millis();
    return;
  }

  uint32_t now = millis();
  if (now - reinitWaitStartMs < REINIT_STABLE_WAIT_MS) {
    return;
  }

  DEBUG_SERIAL.println("auto_reinit,start");
  mode = REINITIALIZING;
  latestTargetDirty = false;

  // Do not dxl.reboot() here. The motors have already rebooted due to power loss.
  // Reapply operating mode, time-based profile, PWM settings, torque enable, and
  // current-position hold goals so the arm does not jump.
  configureAllMotorsTimeBased(RUN_MOVE_TIME_MS, RUN_ACC_TIME_MS);

  if (!allRequiredMotorsOnline()) {
    DEBUG_SERIAL.println("auto_reinit,failed,offline_after_config");
    mode = REINIT_WAIT;
    reinitWaitStartMs = millis();
    return;
  }

  refreshHardwareErrorCacheIfDue();

  motorWasOffline = false;
  mode = READY;
  DEBUG_SERIAL.println("auto_reinit,done");
}


void streamState() {
  refreshHardwareErrorCacheIfDue();

  DEBUG_SERIAL.print("state,");
  DEBUG_SERIAL.print(millis());

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    uint8_t id = MOTOR_IDS[i];

    float posDeg = 0.0f;
    int32_t err = -1;

    if (!motorOnline[i]) {
      DEBUG_SERIAL.print(",");
      DEBUG_SERIAL.print(posDeg, 3);
      DEBUG_SERIAL.print(",");
      DEBUG_SERIAL.print(err);
      continue;
    }

    // Compact state stream: position every cycle, hardware error from a slower cache.
    // This keeps the Dynamixel bus and USB serial much lighter than reading
    // position + velocity + hardware error for every motor at every stream tick.
    int32_t posTick = dxl.readControlTableItem(PRESENT_POSITION, id);

    posDeg = tickToDeg(i, posTick);
    err = cachedHardwareError[i];

    DEBUG_SERIAL.print(",");
    DEBUG_SERIAL.print(posDeg, 3);
    DEBUG_SERIAL.print(",");
    DEBUG_SERIAL.print(err);
  }

  DEBUG_SERIAL.print(",mode,");
  DEBUG_SERIAL.print(modeName());
  DEBUG_SERIAL.print(",estop,");
  DEBUG_SERIAL.print(estopLatched ? 1 : 0);
  DEBUG_SERIAL.print(",estop_pin,");
  DEBUG_SERIAL.print(digitalRead(ESTOP_BUTTON_PIN) == LOW ? 1 : 0);
  DEBUG_SERIAL.print(",auto_reinit,");
  DEBUG_SERIAL.print(autoReinitEnabled ? 1 : 0);
  DEBUG_SERIAL.println();
}

// ============================================================
// Mode transitions
// ============================================================

void startBootHoming() {
  DEBUG_SERIAL.println("Entering BOOT_HOMING");
  configureAllMotorsTimeBased(HOME_MOVE_TIME_MS, HOME_ACC_TIME_MS);
  issueHomeGoal();
  homeStartMs = millis();
  homeCommandIssued = true;
  mode = BOOT_HOMING;
}

void startRecovering() {
  DEBUG_SERIAL.println("Entering RECOVERING");
  recoverCommandIssued = false;
  recoverStartMs = millis();
  mode = RECOVERING;
}

void enterReadyMode() {
  DEBUG_SERIAL.println("Entering READY");
  configureAllMotorsTimeBased(RUN_MOVE_TIME_MS, RUN_ACC_TIME_MS);
  mode = READY;
}

void enterEstop() {
  DEBUG_SERIAL.println("Entering ESTOP hold");
  estopLatched = true;
  holdCurrentPosture("estop", true);
  mode = ESTOP;
}

void clearEstopAndRecover() {
  if (digitalRead(ESTOP_BUTTON_PIN) == LOW) {
    DEBUG_SERIAL.println("error,estop_pin_pressed");
    return;
  }

  DEBUG_SERIAL.println("Clearing ESTOP -> READY");
  estopLatched = false;
  holdCurrentPosture("recover", false);
  enterReadyMode();
}

// ============================================================
// Non-blocking mode handlers
// ============================================================

void handleBootHoming() {
  if (!homeCommandIssued) {
    startBootHoming();
    return;
  }

  uint32_t now = millis();
  if (now - homeStartMs >= HOME_MOVE_TIME_MS + 500) {
    homeCommandIssued = false;
    enterReadyMode();
  }
}

void handleRecovering() {
  uint32_t now = millis();

  if (!recoverCommandIssued) {
    for (size_t i = 0; i < MOTOR_COUNT; i++) {
      uint8_t id = MOTOR_IDS[i];
      if (dxl.ping(id)) {
        DEBUG_SERIAL.print("REBOOT ID ");
        DEBUG_SERIAL.println(id);
        dxl.reboot(id);
        delay(50);
      }
    }
    recoverStartMs = now;
    recoverCommandIssued = true;
    return;
  }

  if (now - recoverStartMs >= 1500) {
    recoverCommandIssued = false;
    enterReadyMode();
  }
}

// ============================================================
// Command handling
// ============================================================

void applyAnglesCommand(const String& payload) {
  float targetDeg[MOTOR_COUNT];
  bool clamped = false;

  if (!parseAnglesPayload(payload, targetDeg)) {
    DEBUG_SERIAL.println("Parse error. Need 9 comma-separated angles.");
    return;
  }

  // Latest target overwrite. No reconfiguration here.
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    float safeDeg = clampMotorDeg(i, targetDeg[i]);
    if (safeDeg != targetDeg[i]) {
      clamped = true;
    }
    latestTargetDeg[i] = safeDeg;
  }
  latestTargetDirty = true;

  DEBUG_SERIAL.print("Queued angles: ");
  DEBUG_SERIAL.println(payload);
  if (clamped) {
    DEBUG_SERIAL.print("Constrained angles: ");
    for (size_t i = 0; i < MOTOR_COUNT; i++) {
      if (i > 0) DEBUG_SERIAL.print(",");
      DEBUG_SERIAL.print(latestTargetDeg[i], 3);
    }
    DEBUG_SERIAL.println();
  }
}

void printUsage() {
  DEBUG_SERIAL.println();
  DEBUG_SERIAL.println("Commands:");
  DEBUG_SERIAL.println("  init");
  DEBUG_SERIAL.println("  home");
  DEBUG_SERIAL.println("  recover");
  DEBUG_SERIAL.println("  auto_reinit_on");
  DEBUG_SERIAL.println("  auto_reinit_off");
  DEBUG_SERIAL.println("  status");
  DEBUG_SERIAL.println("  stream_on");
  DEBUG_SERIAL.println("  stream_off");
  DEBUG_SERIAL.println("  stream_rate,interval_ms");
  DEBUG_SERIAL.println("  torque_off");
  DEBUG_SERIAL.println("  torque_on");
  DEBUG_SERIAL.println("  estop");
  DEBUG_SERIAL.println("  clear_estop");
  DEBUG_SERIAL.println("  profile,move_ms,acc_ms");
  DEBUG_SERIAL.println("  grip_open");
  DEBUG_SERIAL.println("  grip_close");
  DEBUG_SERIAL.println("  grip_home");
  DEBUG_SERIAL.println("  grip_current,open_raw,close_raw,hold_raw");
  DEBUG_SERIAL.println("  grip_pwm_limit,raw");
  DEBUG_SERIAL.println("  grip_pwm,open_raw,close_raw,hold_raw");
  DEBUG_SERIAL.println("  grip_pwm_ramp,close_ramp_ms,close_start_raw");
  DEBUG_SERIAL.println("  grip_overload_shutdown,on|off");
  DEBUG_SERIAL.println("  arm_overload_shutdown,on|off");
  DEBUG_SERIAL.println("  angles,a1,a2,a3,a4,a5,a6,a7,a8,a9");
  DEBUG_SERIAL.println();
  DEBUG_SERIAL.println("State stream format:");
  DEBUG_SERIAL.println("  state,t_ms,pos1_deg,err1,...,pos9_deg,err9,mode,MODE,estop,0|1,estop_pin,0|1");
  DEBUG_SERIAL.println();
}

void handleCommand(const String& cmdLine) {
  if (cmdLine.equalsIgnoreCase("init")) {
    if (estopLatched) {
      DEBUG_SERIAL.println("error,estop_latched");
      return;
    }
    enterReadyMode();
    DEBUG_SERIAL.println("init,done");
    return;
  }

  if (cmdLine.equalsIgnoreCase("home")) {
    if (estopLatched) {
      DEBUG_SERIAL.println("error,estop_latched");
      return;
    }
    startBootHoming();
    return;
  }

  if (cmdLine.equalsIgnoreCase("recover")) {
    if (estopLatched) {
      clearEstopAndRecover();
    } else {
      startRecovering();
    }
    return;
  }

  if (cmdLine.equalsIgnoreCase("auto_reinit_on")) {
    autoReinitEnabled = true;
    DEBUG_SERIAL.println("auto_reinit,enabled=1");
    return;
  }

  if (cmdLine.equalsIgnoreCase("auto_reinit_off")) {
    autoReinitEnabled = false;
    DEBUG_SERIAL.println("auto_reinit,enabled=0");
    return;
  }

  if (cmdLine.equalsIgnoreCase("status")) {
    printStatus();
    return;
  }

  if (cmdLine.equalsIgnoreCase("stream_on")) {
    streamEnabled = true;
    DEBUG_SERIAL.println("State streaming ON");
    return;
  }

  if (cmdLine.equalsIgnoreCase("stream_off")) {
    streamEnabled = false;
    DEBUG_SERIAL.println("State streaming OFF");
    return;
  }

  if (cmdLine.startsWith("stream_rate,")) {
    uint32_t intervalMs = (uint32_t)cmdLine.substring(12).toInt();
    if (intervalMs < MIN_STREAM_INTERVAL_MS || intervalMs > MAX_STREAM_INTERVAL_MS) {
      DEBUG_SERIAL.println("error,stream_rate_range");
      return;
    }

    streamIntervalMs = intervalMs;
    lastStreamMs = millis();
    DEBUG_SERIAL.print("stream_rate,ms=");
    DEBUG_SERIAL.println(streamIntervalMs);
    return;
  }

  if (cmdLine.equalsIgnoreCase("torque_off")) {
    manualTorqueOffAll();
    return;
  }

  if (cmdLine.equalsIgnoreCase("torque_on")) {
    manualTorqueOnHoldAll();
    return;
  }

  if (cmdLine.equalsIgnoreCase("estop")) {
    enterEstop();
    return;
  }

  if (cmdLine.equalsIgnoreCase("clear_estop")) {
    clearEstopAndRecover();
    return;
  }

  if (cmdLine.equalsIgnoreCase("grip_open")) {
    sendGripperGoal(GRIPPER_OPEN_DEG, gripperOpenCurrentRaw, "open");
    return;
  }

  if (cmdLine.equalsIgnoreCase("grip_close")) {
    sendGripperGoal(GRIPPER_CLOSE_DEG, gripperCloseCurrentRaw, "close");
    return;
  }

  if (cmdLine.equalsIgnoreCase("grip_home")) {
    sendGripperGoal(GRIPPER_SOFT_HOME_DEG, gripperHoldCurrentRaw, "home");
    return;
  }

  if (cmdLine.startsWith("grip_current,")) {
    int first = cmdLine.indexOf(',', 13);
    int second = first < 0 ? -1 : cmdLine.indexOf(',', first + 1);
    if (first < 0 || second < 0) {
      DEBUG_SERIAL.println("error,grip_current_parse");
      return;
    }

    int openRaw = cmdLine.substring(13, first).toInt();
    int closeRaw = cmdLine.substring(first + 1, second).toInt();
    int holdRaw = cmdLine.substring(second + 1).toInt();
    if (openRaw <= 0 || closeRaw <= 0 || holdRaw <= 0) {
      DEBUG_SERIAL.println("error,grip_current_range");
      return;
    }

    gripperOpenCurrentRaw = (int16_t)openRaw;
    gripperCloseCurrentRaw = (int16_t)closeRaw;
    gripperHoldCurrentRaw = (int16_t)holdRaw;
    DEBUG_SERIAL.print("gripper_current,open=");
    DEBUG_SERIAL.print(gripperOpenCurrentRaw);
    DEBUG_SERIAL.print(",close=");
    DEBUG_SERIAL.print(gripperCloseCurrentRaw);
    DEBUG_SERIAL.print(",hold=");
    DEBUG_SERIAL.println(gripperHoldCurrentRaw);
    return;
  }

  if (cmdLine.startsWith("grip_pwm_limit,")) {
    int raw = cmdLine.substring(15).toInt();
    if (raw <= 0) {
      DEBUG_SERIAL.println("error,grip_pwm_limit_range");
      return;
    }

    gripperPwmLimitRaw = raw;
    if (motorOnline[GRIPPER_INDEX]) {
      bool siblingOnline = GRIPPER_SIBLING_MOTOR_ID != GRIPPER_MOTOR_ID && dxl.ping(GRIPPER_SIBLING_MOTOR_ID);
      if (siblingOnline) {
        dxl.torqueOff(GRIPPER_SIBLING_MOTOR_ID);
        delay(20);
      }
      dxl.torqueOff(GRIPPER_MOTOR_ID);
      delay(20);
      dxl.writeControlTableItem(PWM_LIMIT, GRIPPER_MOTOR_ID, gripperPwmLimitRaw);
      dxl.torqueOn(GRIPPER_MOTOR_ID);
      delay(20);
      if (siblingOnline) {
        dxl.torqueOn(GRIPPER_SIBLING_MOTOR_ID);
        delay(20);
      }
    }
    DEBUG_SERIAL.print("gripper_pwm_limit,raw=");
    DEBUG_SERIAL.println(gripperPwmLimitRaw);
    return;
  }

  if (cmdLine.startsWith("grip_pwm,")) {
    int first = cmdLine.indexOf(',', 9);
    int second = first < 0 ? -1 : cmdLine.indexOf(',', first + 1);
    if (first < 0 || second < 0) {
      DEBUG_SERIAL.println("error,grip_pwm_parse");
      return;
    }

    int openRaw = cmdLine.substring(9, first).toInt();
    int closeRaw = cmdLine.substring(first + 1, second).toInt();
    int holdRaw = cmdLine.substring(second + 1).toInt();
    if (openRaw < 0 || closeRaw <= 0 || holdRaw < 0) {
      DEBUG_SERIAL.println("error,grip_pwm_range");
      return;
    }

    gripperOpenPwmRaw = -abs(openRaw);
    gripperClosePwmRaw = abs(closeRaw);
    gripperHoldPwmRaw = abs(holdRaw);
    DEBUG_SERIAL.print("gripper_pwm,open=");
    DEBUG_SERIAL.print(gripperOpenPwmRaw);
    DEBUG_SERIAL.print(",close=");
    DEBUG_SERIAL.print(gripperClosePwmRaw);
    DEBUG_SERIAL.print(",hold=");
    DEBUG_SERIAL.println(gripperHoldPwmRaw);
    return;
  }

  if (cmdLine.startsWith("grip_pwm_ramp,")) {
    int comma = cmdLine.indexOf(',', 14);
    if (comma < 0) {
      DEBUG_SERIAL.println("error,grip_pwm_ramp_parse");
      return;
    }

    int rampMs = cmdLine.substring(14, comma).toInt();
    int startRaw = cmdLine.substring(comma + 1).toInt();
    if (rampMs < 0 || startRaw < 0) {
      DEBUG_SERIAL.println("error,grip_pwm_ramp_range");
      return;
    }

    gripperClosePwmRampMs = (uint32_t)rampMs;
    gripperClosePwmStartRaw = abs(startRaw);
    DEBUG_SERIAL.print("gripper_pwm_ramp,closeRampMs=");
    DEBUG_SERIAL.print(gripperClosePwmRampMs);
    DEBUG_SERIAL.print(",closeStartPwm=");
    DEBUG_SERIAL.println(gripperClosePwmStartRaw);
    return;
  }

  if (cmdLine.startsWith("grip_overload_shutdown,")) {
    String value = cmdLine.substring(23);
    value.trim();
    if (value.equalsIgnoreCase("on")) {
      setGripperOverloadShutdown(true);
      return;
    }
    if (value.equalsIgnoreCase("off")) {
      setGripperOverloadShutdown(false);
      return;
    }

    DEBUG_SERIAL.println("error,grip_overload_shutdown_value");
    return;
  }

  if (cmdLine.startsWith("arm_overload_shutdown,")) {
    String value = cmdLine.substring(22);
    value.trim();
    if (value.equalsIgnoreCase("on")) {
      setArmOverloadShutdown(true);
      return;
    }
    if (value.equalsIgnoreCase("off")) {
      setArmOverloadShutdown(false);
      return;
    }

    DEBUG_SERIAL.println("error,arm_overload_shutdown_value");
    return;
  }

  if (cmdLine.startsWith("profile,")) {
    int comma = cmdLine.indexOf(',', 8);
    if (comma < 0) {
      DEBUG_SERIAL.println("error,profile_parse");
      return;
    }

    uint32_t moveTimeMs = (uint32_t)cmdLine.substring(8, comma).toInt();
    uint32_t accTimeMs = (uint32_t)cmdLine.substring(comma + 1).toInt();
    if (moveTimeMs == 0 || accTimeMs == 0) {
      DEBUG_SERIAL.println("error,profile_range");
      return;
    }

    setAllOnlineProfiles(moveTimeMs, accTimeMs);
    return;
  }

  if (cmdLine.startsWith("angles,")) {
    if (estopLatched) {
      DEBUG_SERIAL.println("error,estop_latched");
      return;
    }
    applyAnglesCommand(cmdLine.substring(7));
    return;
  }

  DEBUG_SERIAL.println("Unknown command.");
  printUsage();
}

void handleSerialInput() {
  while (DEBUG_SERIAL.available()) {
    char c = (char)DEBUG_SERIAL.read();
    if (c == '\r') continue;

    if (c == '\n') {
      if (lineBufOverflow) {
        DEBUG_SERIAL.println("error,serial_line_overflow");
      } else if (lineBufLen > 0) {
        lineBuf[lineBufLen] = '\0';
        String cmdLine(lineBuf);
        cmdLine.trim();
        if (cmdLine.length() > 0) {
          handleCommand(cmdLine);
        }
      }
      lineBufLen = 0;
      lineBufOverflow = false;
    } else {
      if (lineBufOverflow) continue;
      if (lineBufLen + 1 >= SERIAL_LINE_BUFFER_SIZE) {
        lineBufOverflow = true;
        lineBufLen = 0;
        continue;
      }
      lineBuf[lineBufLen++] = c;
    }
  }
}

// ============================================================
// Loop services
// ============================================================

void serviceLocalEstopButton() {
  bool pinPressed = digitalRead(ESTOP_BUTTON_PIN) == LOW;
  if (!localEstopRequested && !pinPressed) return;

  noInterrupts();
  localEstopRequested = false;
  interrupts();

  if (estopLatched) return;

  uint32_t now = millis();
  if (now - lastLocalEstopMs < ESTOP_DEBOUNCE_MS) return;
  lastLocalEstopMs = now;

  if (pinPressed) {
    enterEstop();
  }
}

void serviceLatestTarget() {
  if (mode != READY) return;
  if (estopLatched) return;
  if (!latestTargetDirty) return;

  sendAllGoalsFromDegArray(latestTargetDeg);
  latestTargetDirty = false;
}

void serviceGripperHoldOutput() {
  if (mode == ESTOP || estopLatched) return;

  uint32_t now = millis();
  if (now - lastGripperPwmServiceMs < GRIPPER_PWM_SERVICE_INTERVAL_MS) {
    return;
  }
  lastGripperPwmServiceMs = now;

  if (!motorOnline[GRIPPER_INDEX]) {
    gripperPwmAction = GRIPPER_PWM_IDLE;
    return;
  }

  if (!gripperPwmModeActive) {
    gripperPwmAction = GRIPPER_PWM_IDLE;
    return;
  }

  if (gripperPwmAction == GRIPPER_PWM_IDLE) return;

  int32_t present = dxl.readControlTableItem(PRESENT_POSITION, GRIPPER_MOTOR_ID);
  float presentDeg = tickToDeg(GRIPPER_INDEX, present);

  if (gripperPwmAction == GRIPPER_PWM_OPENING) {
    bool reachedOpen = presentDeg <= gripperPwmTargetDeg + GRIPPER_OPEN_STOP_TOLERANCE_DEG;

    if (reachedOpen) {
      dxl.setGoalPWM(GRIPPER_MOTOR_ID, 0, UNIT_RAW);
      gripperPwmAction = GRIPPER_PWM_IDLE;

      DEBUG_SERIAL.print("gripper,open_stop,pwm=0,posDeg=");
      DEBUG_SERIAL.print(presentDeg, 3);
      DEBUG_SERIAL.println(",reason=target");
    }

    return;
  }

  if (gripperPwmAction == GRIPPER_PWM_CLOSING) {
    bool reachedClose = presentDeg >= gripperPwmTargetDeg - GRIPPER_CLOSE_STOP_TOLERANCE_DEG;

    if (reachedClose) {
      dxl.setGoalPWM(GRIPPER_MOTOR_ID, 0, UNIT_RAW);
      gripperPwmAction = GRIPPER_PWM_IDLE;

      DEBUG_SERIAL.print("gripper,close_stop,pwm=0,posDeg=");
      DEBUG_SERIAL.print(presentDeg, 3);
      DEBUG_SERIAL.println(",reason=target");
    }

    dxl.setGoalPWM(
      GRIPPER_MOTOR_ID,
      gripperClosePwmForElapsed((uint32_t)(millis() - gripperPwmActionStartMs)),
      UNIT_RAW
    );
    return;
  }
}

void serviceStateStreaming() {
  if (!streamEnabled) return;

  uint32_t now = millis();
  if (now - lastStreamMs >= streamIntervalMs) {
    lastStreamMs = now;
    streamState();
  }
}

// ============================================================
// Arduino setup/loop
// ============================================================

void setup() {
  DEBUG_SERIAL.begin(115200);
  uint32_t serialWaitStart = millis();
  while (!DEBUG_SERIAL && millis() - serialWaitStart < SERIAL_WAIT_TIMEOUT_MS) {
    delay(10);
  }

  pinMode(ESTOP_BUTTON_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(ESTOP_BUTTON_PIN), onLocalEstopInterrupt, FALLING);

  dxl.begin(DXL_BAUD);
  dxl.setPortProtocolVersion(DXL_PROTOCOL_VERSION);

  DEBUG_SERIAL.println("=== DYNAMIXEL 9-axis time-based control + non-blocking FSM ===");
  printUsage();

  if (AUTO_HOME_ON_BOOT) {
    startBootHoming();
  } else {
    DEBUG_SERIAL.println("AUTO_HOME_ON_BOOT disabled. Waiting in BOOT_HOLD for init/home/recover command.");
    mode = BOOT_HOLD;
  }
  DEBUG_SERIAL.println("boot,ready_for_commands");

  if (digitalRead(ESTOP_BUTTON_PIN) == LOW) {
    enterEstop();
  }
}

void loop() {
  serviceLocalEstopButton();
  handleSerialInput();
  serviceMotorOnlineCheck();

  switch (mode) {
    case BOOT_HOLD:
      break;
    case BOOT_HOMING:
      handleBootHoming();
      break;
    case READY:
      break;
    case RECOVERING:
      handleRecovering();
      break;
    case REINIT_WAIT:
    case REINITIALIZING:
      handleReinitWait();
      break;
    case ESTOP:
      break;
  }

  serviceLatestTarget();
  serviceGripperHoldOutput();
  serviceStateStreaming();
}
