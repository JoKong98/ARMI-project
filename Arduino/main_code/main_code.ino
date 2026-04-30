#include <Dynamixel2Arduino.h>

#define DXL_SERIAL   Serial1
#define DEBUG_SERIAL Serial

const uint8_t DXL_DIR_PIN = 2;
const uint8_t ESTOP_BUTTON_PIN = 3;
const float DXL_PROTOCOL_VERSION = 2.0;
const uint32_t DXL_BAUD = 1000000;

Dynamixel2Arduino dxl(DXL_SERIAL, DXL_DIR_PIN);
using namespace ControlTableItem;

// -------------------- IDs --------------------
const uint8_t MOTOR_IDS[] = {1,2,3,4,5,6,7,8,9};
const size_t MOTOR_COUNT = sizeof(MOTOR_IDS) / sizeof(MOTOR_IDS[0]);

// -------------------- Geometry / unit conversion --------------------
const int32_t CENTER_TICK = 2048;
const float TICK_PER_DEG = 4096.0f / 360.0f;
const float VEL_RAW_TO_DEG_PER_SEC = 0.229f * 6.0f;  // 1.374 deg/s per raw unit
const int32_t ZERO_REPORT_SNAP_TICKS = 20;  // about 1.76 deg

// joint zero offsets in tick
int32_t zeroOffsetTick[MOTOR_COUNT] = {0,0,0,0,0,0,0,0,0};
bool motorOnline[MOTOR_COUNT] = {false,false,false,false,false,false,false,false,false};

// -------------------- Time-based profile settings --------------------
const uint32_t HOME_MOVE_TIME_MS = 10000;
const uint32_t HOME_ACC_TIME_MS  = 3000;

const uint32_t RUN_MOVE_TIME_MS  = 5000;
const uint32_t RUN_ACC_TIME_MS   = 3000;

// ESTOP keeps torque on and overwrites the current goal with the measured
// present position. Use a very short time-based profile only for this hold so
// an already queued motion is interrupted as quickly as position mode allows.
const uint32_t ESTOP_HOLD_MOVE_TIME_MS = 1;
const uint32_t ESTOP_HOLD_ACC_TIME_MS  = 1;
const uint8_t ESTOP_HOLD_REWRITE_COUNT = 3;

// Real hardware bring-up should never move immediately after reset. Keep the
// arm holding its current posture first, then send "home" manually after status
// looks sane.
const bool AUTO_HOME_ON_BOOT = false;

// -------------------- State streaming --------------------
const uint32_t STREAM_INTERVAL_MS = 100;   // 10 Hz
bool streamEnabled = true;
uint32_t lastStreamMs = 0;

// -------------------- State machine --------------------
enum ControllerMode {
  BOOT_HOLD,
  BOOT_HOMING,
  READY,
  RECOVERING,
  ESTOP
};

ControllerMode mode = BOOT_HOLD;

uint32_t homeStartMs = 0;
bool homeCommandIssued = false;

uint32_t recoverStartMs = 0;
bool recoverCommandIssued = false;

// -------------------- Target handling --------------------
float latestTargetDeg[MOTOR_COUNT] = {0,0,0,0,0,0,0,0,0};
bool latestTargetDirty = false;

// Per-motor command limits in Arduino degree units.
// Motor 2 (shoulder pitch) and motor 4 (elbow pitch)
// are one-sided in the current hardware layout, so negative commands are
// clamped before converting to Dynamixel ticks. Keep this table aligned with
// parametric_arm_control/config/arduino_bridge.yaml.
const float MOTOR_MIN_DEG[MOTOR_COUNT] = {
  -180.0f,   0.0f, -180.0f,   0.0f, -180.0f, -120.0f,  -90.0f, -180.0f,   0.0f
};
const float MOTOR_MAX_DEG[MOTOR_COUNT] = {
   180.0f, 180.0f,  180.0f, 180.0f,  180.0f,  120.0f,   90.0f,  180.0f,  40.0f
};

// Per-motor software zero in Dynamixel single-turn ticks.
// ID2 keeps 0 tick as zero because the current hardware already works there.
// ID4 uses 1024 tick as software zero to avoid the 0/4096 wrap boundary that
// caused a full-turn motion after power cycling.
const int32_t MOTOR_ZERO_TICK[MOTOR_COUNT] = {
  2048, 0, 2048, 1024, 2048, 2048, 2048, 2048, 2048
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
String lineBuf;

// ============================================================
// Utility
// ============================================================

const char* modeName() {
  switch (mode) {
    case BOOT_HOLD: return "BOOT_HOLD";
    case BOOT_HOMING: return "BOOT_HOMING";
    case READY: return "READY";
    case RECOVERING: return "RECOVERING";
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

void setTimeBasedProfile(uint8_t id, uint32_t moveTimeMs, uint32_t accTimeMs) {
  int index = findMotorIndexById(id);
  dxl.torqueOff(id);
  delay(20);

  if (index >= 0 && MOTOR_USE_EXTENDED_POSITION[index]) {
    dxl.setOperatingMode(id, OP_EXTENDED_POSITION);
  } else {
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

// ============================================================
// Goal send
// ============================================================

void sendAllGoalsFromDegArray(const float degs[MOTOR_COUNT]) {
  if (mode == ESTOP) return;

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (!motorOnline[i]) continue;
    uint8_t id = MOTOR_IDS[i];
    int32_t goal = degToTick(i, degs[i]);
    dxl.writeControlTableItem(GOAL_POSITION, id, goal);
  }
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
  DEBUG_SERIAL.println(digitalRead(ESTOP_BUTTON_PIN) == LOW ? "PRESSED" : "released");

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    uint8_t id = MOTOR_IDS[i];

    if (!dxl.ping(id)) {
      DEBUG_SERIAL.print("ID ");
      DEBUG_SERIAL.print(id);
      DEBUG_SERIAL.println(": not found");
      continue;
    }

    int32_t torque = dxl.readControlTableItem(TORQUE_ENABLE, id);
    int32_t hwErr  = dxl.readControlTableItem(HARDWARE_ERROR_STATUS, id);
    int32_t posTick = dxl.readControlTableItem(PRESENT_POSITION, id);
    int32_t velRaw  = dxl.readControlTableItem(PRESENT_VELOCITY, id);
    int32_t homeOff = dxl.readControlTableItem(HOMING_OFFSET, id);
    int32_t drv     = dxl.readControlTableItem(DRIVE_MODE, id);
    int32_t opm     = dxl.readControlTableItem(OPERATING_MODE, id);
    int32_t acc     = dxl.readControlTableItem(PROFILE_ACCELERATION, id);
    int32_t velProf = dxl.readControlTableItem(PROFILE_VELOCITY, id);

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
    DEBUG_SERIAL.println(velProf);
  }
}

void streamState() {
  DEBUG_SERIAL.print("state,");
  DEBUG_SERIAL.print(millis());

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    uint8_t id = MOTOR_IDS[i];

    float posDeg = 0.0f;
    float velDegPerSec = 0.0f;
    int32_t err = -1;

    if (!motorOnline[i]) {
      DEBUG_SERIAL.print(",");
      DEBUG_SERIAL.print(posDeg, 3);
      DEBUG_SERIAL.print(",");
      DEBUG_SERIAL.print(velDegPerSec, 3);
      DEBUG_SERIAL.print(",");
      DEBUG_SERIAL.print(err);
      continue;
    }

    // To keep loop lighter, skip ping here and directly try reading.
    int32_t posTick = dxl.readControlTableItem(PRESENT_POSITION, id);
    int32_t velRaw  = dxl.readControlTableItem(PRESENT_VELOCITY, id);
    int32_t hwErr   = dxl.readControlTableItem(HARDWARE_ERROR_STATUS, id);

    posDeg = tickToDeg(i, posTick);
    velDegPerSec = velRawToDegPerSec(velRaw);
    err = hwErr;

    DEBUG_SERIAL.print(",");
    DEBUG_SERIAL.print(posDeg, 3);
    DEBUG_SERIAL.print(",");
    DEBUG_SERIAL.print(velDegPerSec, 3);
    DEBUG_SERIAL.print(",");
    DEBUG_SERIAL.print(err);
  }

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
  DEBUG_SERIAL.println("  home");
  DEBUG_SERIAL.println("  recover");
  DEBUG_SERIAL.println("  status");
  DEBUG_SERIAL.println("  stream_on");
  DEBUG_SERIAL.println("  stream_off");
  DEBUG_SERIAL.println("  estop");
  DEBUG_SERIAL.println("  clear_estop");
  DEBUG_SERIAL.println("  angles,a1,a2,a3,a4,a5,a6,a7,a8,a9");
  DEBUG_SERIAL.println();
  DEBUG_SERIAL.println("State stream format:");
  DEBUG_SERIAL.println("  state,t_ms,pos1_deg,vel1_deg_s,err1,...,pos9_deg,vel9_deg_s,err9");
  DEBUG_SERIAL.println();
}

void handleCommand(const String& cmdLine) {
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

  if (cmdLine.equalsIgnoreCase("estop")) {
    enterEstop();
    return;
  }

  if (cmdLine.equalsIgnoreCase("clear_estop")) {
    clearEstopAndRecover();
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
      lineBuf.trim();
      if (lineBuf.length() > 0) {
        handleCommand(lineBuf);
      }
      lineBuf = "";
    } else {
      lineBuf += c;
    }
  }
}

// ============================================================
// Loop services
// ============================================================

void serviceLocalEstopButton() {
  if (!localEstopRequested) return;

  noInterrupts();
  localEstopRequested = false;
  interrupts();

  uint32_t now = millis();
  if (now - lastLocalEstopMs < ESTOP_DEBOUNCE_MS) return;
  lastLocalEstopMs = now;

  if (digitalRead(ESTOP_BUTTON_PIN) == LOW) {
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

void serviceStateStreaming() {
  if (!streamEnabled) return;

  uint32_t now = millis();
  if (now - lastStreamMs >= STREAM_INTERVAL_MS) {
    lastStreamMs = now;
    streamState();
  }
}

// ============================================================
// Arduino setup/loop
// ============================================================

void setup() {
  DEBUG_SERIAL.begin(115200);
  while (!DEBUG_SERIAL) {}

  pinMode(ESTOP_BUTTON_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(ESTOP_BUTTON_PIN), onLocalEstopInterrupt, FALLING);

  dxl.begin(DXL_BAUD);
  dxl.setPortProtocolVersion(DXL_PROTOCOL_VERSION);

  DEBUG_SERIAL.println("=== DYNAMIXEL 9-axis time-based control + non-blocking FSM ===");
  printUsage();

  if (AUTO_HOME_ON_BOOT) {
    startBootHoming();
  } else {
    DEBUG_SERIAL.println("AUTO_HOME_ON_BOOT disabled. Holding current posture.");
    enterReadyMode();
  }

  if (digitalRead(ESTOP_BUTTON_PIN) == LOW) {
    enterEstop();
  }
}

void loop() {
  serviceLocalEstopButton();
  handleSerialInput();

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
    case ESTOP:
      break;
  }

  serviceLatestTarget();
  serviceStateStreaming();
}
