#include <Dynamixel2Arduino.h>

#define DXL_SERIAL   Serial1
#define DEBUG_SERIAL Serial

const uint8_t DXL_DIR_PIN = 2;
const float DXL_PROTOCOL_VERSION = 2.0;
const uint32_t DXL_BAUD = 1000000;

Dynamixel2Arduino dxl(DXL_SERIAL, DXL_DIR_PIN);
using namespace ControlTableItem;

// Keep this aligned with Arduino/main_code/main_code.ino.
const uint8_t MOTOR_IDS[] = {1,2,3,4,5,6,7,8,9};
const size_t MOTOR_COUNT = sizeof(MOTOR_IDS) / sizeof(MOTOR_IDS[0]);

const int32_t CENTER_TICK = 2048;
const float TICK_PER_DEG = 4096.0f / 360.0f;
const int32_t REFINE_TOLERANCE_TICKS = 20;  // about 1.76 deg
const int REFINE_MAX_PASSES = 3;

// Per-motor software zero in Dynamixel single-turn ticks.
// Keep this aligned with Arduino/main_code/main_code.ino.
const int32_t MOTOR_ZERO_TICK[MOTOR_COUNT] = {
  2048, 0, 2048, 1024, 2048, 2048, 2048, 2048, 2048
};

String lineBuf;

int findMotorIndexById(uint8_t id) {
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    if (MOTOR_IDS[i] == id) return (int)i;
  }
  return -1;
}

int32_t desiredZeroPresentTick(size_t index) {
  return MOTOR_ZERO_TICK[index];
}

int32_t desiredPresentTickForAngle(size_t index, float deg) {
  float raw = desiredZeroPresentTick(index) + deg * TICK_PER_DEG;
  return (int32_t)(raw + (raw >= 0.0f ? 0.5f : -0.5f));
}

int32_t wrapDeltaTicks(int32_t delta) {
  while (delta > 2048) delta -= 4096;
  while (delta < -2048) delta += 4096;
  return delta;
}

int32_t calculateHomingOffset(int32_t oldOffset, int32_t present, int32_t target) {
  // PRESENT_POSITION is single-turn and wraps around 0/4095. Treat 359 deg as
  // -1 deg when the target is 0 deg; otherwise the computed HOMING_OFFSET can
  // become thousands of ticks and be rejected by Dynamixel in position mode.
  int32_t delta = wrapDeltaTicks(present - target);
  // On the current X-series hardware, increasing HOMING_OFFSET moves the
  // reported PRESENT_POSITION in the negative direction. Therefore the offset
  // needs to move with the measured delta, not against it.
  return oldOffset + delta;
}

bool parseIdPayload(const String& payload, uint8_t& id) {
  String token = payload;
  token.trim();
  if (token.length() == 0) return false;

  int value = token.toInt();
  if (value < 0 || value > 252) return false;

  id = (uint8_t)value;
  return true;
}

bool hasConfirmSuffix(const String& payload, String& firstToken) {
  int comma = payload.indexOf(',');
  if (comma < 0) return false;

  firstToken = payload.substring(0, comma);
  String confirm = payload.substring(comma + 1);
  firstToken.trim();
  confirm.trim();
  return confirm.equalsIgnoreCase("CONFIRM");
}

bool parseAnglesWithConfirm(const String& payload, float outDeg[MOTOR_COUNT]) {
  int start = 0;

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    int comma = payload.indexOf(',', start);
    if (comma < 0) return false;

    String token = payload.substring(start, comma);
    token.trim();
    if (token.length() == 0) return false;

    outDeg[i] = token.toFloat();
    start = comma + 1;
  }

  String confirm = payload.substring(start);
  confirm.trim();
  return confirm.equalsIgnoreCase("CONFIRM");
}

void printUsage() {
  DEBUG_SERIAL.println();
  DEBUG_SERIAL.println("=== DYNAMIXEL HOMING_OFFSET calibrator ===");
  DEBUG_SERIAL.println("This sketch never homes and never enables torque on boot.");
  DEBUG_SERIAL.println("Use it with the robot held at the physical zero posture.");
  DEBUG_SERIAL.println();
  DEBUG_SERIAL.println("Commands:");
  DEBUG_SERIAL.println("  scan");
  DEBUG_SERIAL.println("  status");
  DEBUG_SERIAL.println("  torque_off");
  DEBUG_SERIAL.println("  position_mode_all");
  DEBUG_SERIAL.println("  position_mode,<id>");
  DEBUG_SERIAL.println("  preview_zero_all");
  DEBUG_SERIAL.println("  apply_zero_all,CONFIRM");
  DEBUG_SERIAL.println("  refine_zero_all,CONFIRM");
  DEBUG_SERIAL.println("  preview_pose,a1,a2,a3,a4,a5,a6,a7,a8,a9");
  DEBUG_SERIAL.println("  apply_pose,a1,a2,a3,a4,a5,a6,a7,a8,a9,CONFIRM");
  DEBUG_SERIAL.println("  refine_pose,a1,a2,a3,a4,a5,a6,a7,a8,a9,CONFIRM");
  DEBUG_SERIAL.println("  preview_zero,<id>");
  DEBUG_SERIAL.println("  apply_zero,<id>,CONFIRM");
  DEBUG_SERIAL.println("  preview_angle,<id>,<deg>");
  DEBUG_SERIAL.println("  apply_angle,<id>,<deg>,CONFIRM");
  DEBUG_SERIAL.println("  nudge_offset,<id>,<delta_ticks>,CONFIRM");
  DEBUG_SERIAL.println("  set_offset,<id>,<homing_offset>,CONFIRM");
  DEBUG_SERIAL.println("  clear_offset_all,CONFIRM");
  DEBUG_SERIAL.println("  clear_offset,<id>,CONFIRM");
  DEBUG_SERIAL.println("  reboot_all");
  DEBUG_SERIAL.println("  help");
  DEBUG_SERIAL.println();
  DEBUG_SERIAL.println("After applying offsets, upload Arduino/main_code and test status/home carefully.");
  DEBUG_SERIAL.println("Use apply_pose when the current physical posture should read as non-zero angles.");
  DEBUG_SERIAL.println();
}

void scanMotors() {
  DEBUG_SERIAL.println("Scanning configured IDs 1..9...");
  int found = 0;

  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    uint8_t id = MOTOR_IDS[i];
    if (dxl.ping(id)) {
      DEBUG_SERIAL.print("FOUND ID ");
      DEBUG_SERIAL.println(id);
      found++;
    } else {
      DEBUG_SERIAL.print("missing ID ");
      DEBUG_SERIAL.println(id);
    }
    delay(10);
  }

  DEBUG_SERIAL.print("Scan complete. Found ");
  DEBUG_SERIAL.print(found);
  DEBUG_SERIAL.print("/");
  DEBUG_SERIAL.print(MOTOR_COUNT);
  DEBUG_SERIAL.println(" configured motor(s).");
}

void torqueOffAll() {
  DEBUG_SERIAL.println("Torque OFF for configured IDs...");
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    uint8_t id = MOTOR_IDS[i];
    if (!dxl.ping(id)) {
      DEBUG_SERIAL.print("ID ");
      DEBUG_SERIAL.print(id);
      DEBUG_SERIAL.println(" skip (not found)");
      continue;
    }
    dxl.torqueOff(id);
    DEBUG_SERIAL.print("ID ");
    DEBUG_SERIAL.print(id);
    DEBUG_SERIAL.println(" torque off");
    delay(20);
  }
}

void configurePositionModeAll() {
  DEBUG_SERIAL.println("Configuring OP_POSITION for configured IDs...");
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    uint8_t id = MOTOR_IDS[i];
    if (!dxl.ping(id)) {
      DEBUG_SERIAL.print("ID ");
      DEBUG_SERIAL.print(id);
      DEBUG_SERIAL.println(" skip (not found)");
      continue;
    }

    dxl.torqueOff(id);
    delay(30);
    bool ok = dxl.setOperatingMode(id, OP_POSITION);
    DEBUG_SERIAL.print("ID ");
    DEBUG_SERIAL.print(id);
    DEBUG_SERIAL.print(" position mode ");
    DEBUG_SERIAL.println(ok ? "OK" : "FAILED");
    delay(30);
  }
}

void configurePositionModeOne(uint8_t id) {
  if (!dxl.ping(id)) {
    DEBUG_SERIAL.println("ID not found. Abort.");
    return;
  }

  dxl.torqueOff(id);
  delay(30);
  bool ok = dxl.setOperatingMode(id, OP_POSITION);
  DEBUG_SERIAL.print("ID ");
  DEBUG_SERIAL.print(id);
  DEBUG_SERIAL.print(" position mode ");
  DEBUG_SERIAL.println(ok ? "OK" : "FAILED");
}

void printMotorStatus(uint8_t id) {
  int index = findMotorIndexById(id);
  if (index < 0) {
    DEBUG_SERIAL.print("ID ");
    DEBUG_SERIAL.print(id);
    DEBUG_SERIAL.println(" is not in MOTOR_IDS.");
    return;
  }

  if (!dxl.ping(id)) {
    DEBUG_SERIAL.print("ID ");
    DEBUG_SERIAL.print(id);
    DEBUG_SERIAL.println(": not found");
    return;
  }

  int32_t torque = dxl.readControlTableItem(TORQUE_ENABLE, id);
  int32_t present = dxl.readControlTableItem(PRESENT_POSITION, id);
  int32_t offset = dxl.readControlTableItem(HOMING_OFFSET, id);
  int32_t target = desiredZeroPresentTick((size_t)index);
  int32_t delta = wrapDeltaTicks(present - target);
  int32_t newOffset = calculateHomingOffset(offset, present, target);
  float presentDeg = delta * 360.0f / 4096.0f;

  DEBUG_SERIAL.print("ID ");
  DEBUG_SERIAL.print(id);
  DEBUG_SERIAL.print(" | torque=");
  DEBUG_SERIAL.print(torque);
  DEBUG_SERIAL.print(" | present=");
  DEBUG_SERIAL.print(present);
  DEBUG_SERIAL.print(" | presentDeg=");
  DEBUG_SERIAL.print(presentDeg, 3);
  DEBUG_SERIAL.print(" | homingOffset=");
  DEBUG_SERIAL.print(offset);
  DEBUG_SERIAL.print(" | zeroTarget=");
  DEBUG_SERIAL.print(target);
  DEBUG_SERIAL.print(" | wrappedDelta=");
  DEBUG_SERIAL.print(delta);
  DEBUG_SERIAL.print(" | previewNewOffset=");
  DEBUG_SERIAL.println(newOffset);
}

void printMotorPreviewForAngle(uint8_t id, float targetDeg) {
  int index = findMotorIndexById(id);
  if (index < 0) {
    DEBUG_SERIAL.print("ID ");
    DEBUG_SERIAL.print(id);
    DEBUG_SERIAL.println(" is not in MOTOR_IDS.");
    return;
  }

  if (!dxl.ping(id)) {
    DEBUG_SERIAL.print("ID ");
    DEBUG_SERIAL.print(id);
    DEBUG_SERIAL.println(": not found");
    return;
  }

  int32_t torque = dxl.readControlTableItem(TORQUE_ENABLE, id);
  int32_t present = dxl.readControlTableItem(PRESENT_POSITION, id);
  int32_t offset = dxl.readControlTableItem(HOMING_OFFSET, id);
  int32_t target = desiredPresentTickForAngle((size_t)index, targetDeg);
  int32_t delta = wrapDeltaTicks(present - target);
  int32_t newOffset = calculateHomingOffset(offset, present, target);

  DEBUG_SERIAL.print("ID ");
  DEBUG_SERIAL.print(id);
  DEBUG_SERIAL.print(" | targetDeg=");
  DEBUG_SERIAL.print(targetDeg, 3);
  DEBUG_SERIAL.print(" | torque=");
  DEBUG_SERIAL.print(torque);
  DEBUG_SERIAL.print(" | present=");
  DEBUG_SERIAL.print(present);
  DEBUG_SERIAL.print(" | homingOffset=");
  DEBUG_SERIAL.print(offset);
  DEBUG_SERIAL.print(" | targetPresentTick=");
  DEBUG_SERIAL.print(target);
  DEBUG_SERIAL.print(" | wrappedDelta=");
  DEBUG_SERIAL.print(delta);
  DEBUG_SERIAL.print(" | previewNewOffset=");
  DEBUG_SERIAL.println(newOffset);
}

void printStatus() {
  DEBUG_SERIAL.println("=== STATUS / PREVIEW ===");
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    printMotorStatus(MOTOR_IDS[i]);
  }
}

bool writeHomingOffset(uint8_t id, int32_t newOffset) {
  dxl.torqueOff(id);
  delay(50);
  bool ok = dxl.writeControlTableItem(HOMING_OFFSET, id, newOffset);
  delay(100);
  return ok;
}

void previewZeroHere(uint8_t id) {
  printMotorStatus(id);
}

void applyZeroHere(uint8_t id) {
  applyAngleHere(id, 0.0f);
}

void applyAngleHere(uint8_t id, float targetDeg) {
  int index = findMotorIndexById(id);
  if (index < 0) {
    DEBUG_SERIAL.println("ID is not in configured MOTOR_IDS. Abort.");
    return;
  }

  if (!dxl.ping(id)) {
    DEBUG_SERIAL.println("ID not found. Abort.");
    return;
  }

  int32_t present = dxl.readControlTableItem(PRESENT_POSITION, id);
  int32_t offset = dxl.readControlTableItem(HOMING_OFFSET, id);
  int32_t target = desiredPresentTickForAngle((size_t)index, targetDeg);
  int32_t newOffset = calculateHomingOffset(offset, present, target);

  DEBUG_SERIAL.print("Writing ID ");
  DEBUG_SERIAL.print(id);
  DEBUG_SERIAL.print(" current posture as ");
  DEBUG_SERIAL.print(targetDeg, 3);
  DEBUG_SERIAL.print(" deg, ");
  DEBUG_SERIAL.print(" HOMING_OFFSET ");
  DEBUG_SERIAL.print(offset);
  DEBUG_SERIAL.print(" -> ");
  DEBUG_SERIAL.println(newOffset);

  if (!writeHomingOffset(id, newOffset)) {
    DEBUG_SERIAL.println("Write failed.");
    return;
  }

  int32_t verifyOffset = dxl.readControlTableItem(HOMING_OFFSET, id);
  int32_t verifyPresent = dxl.readControlTableItem(PRESENT_POSITION, id);
  DEBUG_SERIAL.print("Verify ID ");
  DEBUG_SERIAL.print(id);
  DEBUG_SERIAL.print(" | homingOffset=");
  DEBUG_SERIAL.print(verifyOffset);
  DEBUG_SERIAL.print(" | present=");
  DEBUG_SERIAL.println(verifyPresent);
}

void applyZeroAll() {
  DEBUG_SERIAL.println("Applying current posture as zero for all found configured IDs...");
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    applyZeroHere(MOTOR_IDS[i]);
    delay(50);
  }
  DEBUG_SERIAL.println("Apply complete. Run status, then reboot_all or power-cycle motors.");
}

void previewPose(const float targetDeg[MOTOR_COUNT]) {
  DEBUG_SERIAL.println("=== POSE PREVIEW ===");
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    printMotorPreviewForAngle(MOTOR_IDS[i], targetDeg[i]);
  }
}

void applyPose(const float targetDeg[MOTOR_COUNT]) {
  DEBUG_SERIAL.println("Applying current posture as requested target angles...");
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    applyAngleHere(MOTOR_IDS[i], targetDeg[i]);
    delay(50);
  }
  DEBUG_SERIAL.println("Apply complete. Run status, then reboot_all or power-cycle motors.");
}

bool refineOneMotor(uint8_t id, float targetDeg) {
  int index = findMotorIndexById(id);
  if (index < 0) return false;
  if (!dxl.ping(id)) return false;

  int32_t present = dxl.readControlTableItem(PRESENT_POSITION, id);
  int32_t offset = dxl.readControlTableItem(HOMING_OFFSET, id);
  int32_t target = desiredPresentTickForAngle((size_t)index, targetDeg);
  int32_t delta = wrapDeltaTicks(present - target);

  DEBUG_SERIAL.print("ID ");
  DEBUG_SERIAL.print(id);
  DEBUG_SERIAL.print(" targetDeg=");
  DEBUG_SERIAL.print(targetDeg, 3);
  DEBUG_SERIAL.print(" deltaTicks=");
  DEBUG_SERIAL.print(delta);
  DEBUG_SERIAL.print(" deltaDeg=");
  DEBUG_SERIAL.print(delta * 360.0f / 4096.0f, 3);

  if (abs(delta) <= REFINE_TOLERANCE_TICKS) {
    DEBUG_SERIAL.println(" OK");
    return false;
  }

  int32_t newOffset = calculateHomingOffset(offset, present, target);
  DEBUG_SERIAL.print(" writeOffset ");
  DEBUG_SERIAL.print(offset);
  DEBUG_SERIAL.print(" -> ");
  DEBUG_SERIAL.println(newOffset);
  writeHomingOffset(id, newOffset);
  return true;
}

void refinePose(const float targetDeg[MOTOR_COUNT]) {
  DEBUG_SERIAL.println("Refining HOMING_OFFSET with limited EEPROM writes...");
  for (int pass = 1; pass <= REFINE_MAX_PASSES; pass++) {
    DEBUG_SERIAL.print("=== refine pass ");
    DEBUG_SERIAL.print(pass);
    DEBUG_SERIAL.print("/");
    DEBUG_SERIAL.print(REFINE_MAX_PASSES);
    DEBUG_SERIAL.println(" ===");

    bool changed = false;
    for (size_t i = 0; i < MOTOR_COUNT; i++) {
      changed = refineOneMotor(MOTOR_IDS[i], targetDeg[i]) || changed;
      delay(50);
    }

    if (!changed) {
      DEBUG_SERIAL.println("All found motors are within tolerance.");
      printStatus();
      return;
    }

    DEBUG_SERIAL.println("Rebooting motors so new HOMING_OFFSET values are re-applied...");
    rebootAll();
    delay(1500);
  }

  DEBUG_SERIAL.println("Refine pass limit reached. Final status:");
  printStatus();
}

void refineZeroAll() {
  float zeros[MOTOR_COUNT];
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    zeros[i] = 0.0f;
  }
  refinePose(zeros);
}

void clearHomingOffset(uint8_t id) {
  if (!dxl.ping(id)) {
    DEBUG_SERIAL.println("ID not found. Abort.");
    return;
  }

  DEBUG_SERIAL.print("Clearing ID ");
  DEBUG_SERIAL.print(id);
  DEBUG_SERIAL.println(" HOMING_OFFSET to 0");

  if (!writeHomingOffset(id, 0)) {
    DEBUG_SERIAL.println("Write failed.");
    return;
  }

  printMotorStatus(id);
}

void setHomingOffset(uint8_t id, int32_t newOffset) {
  if (!dxl.ping(id)) {
    DEBUG_SERIAL.println("ID not found. Abort.");
    return;
  }

  int32_t oldOffset = dxl.readControlTableItem(HOMING_OFFSET, id);
  DEBUG_SERIAL.print("Setting ID ");
  DEBUG_SERIAL.print(id);
  DEBUG_SERIAL.print(" HOMING_OFFSET ");
  DEBUG_SERIAL.print(oldOffset);
  DEBUG_SERIAL.print(" -> ");
  DEBUG_SERIAL.println(newOffset);

  if (!writeHomingOffset(id, newOffset)) {
    DEBUG_SERIAL.println("Write failed.");
    return;
  }

  printMotorStatus(id);
}

void nudgeHomingOffset(uint8_t id, int32_t deltaTicks) {
  if (!dxl.ping(id)) {
    DEBUG_SERIAL.println("ID not found. Abort.");
    return;
  }

  int32_t oldOffset = dxl.readControlTableItem(HOMING_OFFSET, id);
  int32_t newOffset = oldOffset + deltaTicks;
  DEBUG_SERIAL.print("Nudging ID ");
  DEBUG_SERIAL.print(id);
  DEBUG_SERIAL.print(" HOMING_OFFSET by ");
  DEBUG_SERIAL.print(deltaTicks);
  DEBUG_SERIAL.print(" ticks: ");
  DEBUG_SERIAL.print(oldOffset);
  DEBUG_SERIAL.print(" -> ");
  DEBUG_SERIAL.println(newOffset);

  if (!writeHomingOffset(id, newOffset)) {
    DEBUG_SERIAL.println("Write failed.");
    return;
  }

  printMotorStatus(id);
}

void clearHomingOffsetAll() {
  DEBUG_SERIAL.println("Clearing HOMING_OFFSET for all found configured IDs...");
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    clearHomingOffset(MOTOR_IDS[i]);
    delay(50);
  }
}

void rebootAll() {
  DEBUG_SERIAL.println("Rebooting all found configured IDs...");
  for (size_t i = 0; i < MOTOR_COUNT; i++) {
    uint8_t id = MOTOR_IDS[i];
    if (!dxl.ping(id)) {
      DEBUG_SERIAL.print("ID ");
      DEBUG_SERIAL.print(id);
      DEBUG_SERIAL.println(" skip (not found)");
      continue;
    }
    DEBUG_SERIAL.print("REBOOT ID ");
    DEBUG_SERIAL.println(id);
    dxl.reboot(id);
    delay(300);
  }
}

void handleCommand(const String& cmdLine) {
  if (cmdLine.equalsIgnoreCase("help")) {
    printUsage();
    return;
  }

  if (cmdLine.equalsIgnoreCase("scan")) {
    scanMotors();
    return;
  }

  if (cmdLine.equalsIgnoreCase("status") || cmdLine.equalsIgnoreCase("preview_zero_all")) {
    printStatus();
    return;
  }

  if (cmdLine.equalsIgnoreCase("torque_off")) {
    torqueOffAll();
    return;
  }

  if (cmdLine.equalsIgnoreCase("position_mode_all")) {
    configurePositionModeAll();
    return;
  }

  if (cmdLine.startsWith("position_mode,")) {
    uint8_t id = 0;
    if (!parseIdPayload(cmdLine.substring(14), id)) {
      DEBUG_SERIAL.println("Parse error. Use: position_mode,<id>");
      return;
    }
    configurePositionModeOne(id);
    return;
  }

  if (cmdLine.equalsIgnoreCase("reboot_all")) {
    rebootAll();
    return;
  }

  if (cmdLine.equalsIgnoreCase("apply_zero_all,CONFIRM")) {
    applyZeroAll();
    return;
  }

  if (cmdLine.equalsIgnoreCase("refine_zero_all,CONFIRM")) {
    refineZeroAll();
    return;
  }

  if (cmdLine.startsWith("preview_pose,")) {
    float targetDeg[MOTOR_COUNT];
    String payload = cmdLine.substring(13) + ",CONFIRM";
    if (!parseAnglesWithConfirm(payload, targetDeg)) {
      DEBUG_SERIAL.println("Parse error. Use: preview_pose,a1,a2,a3,a4,a5,a6,a7,a8,a9");
      return;
    }
    previewPose(targetDeg);
    return;
  }

  if (cmdLine.startsWith("apply_pose,")) {
    float targetDeg[MOTOR_COUNT];
    if (!parseAnglesWithConfirm(cmdLine.substring(11), targetDeg)) {
      DEBUG_SERIAL.println("Parse error. Use: apply_pose,a1,a2,a3,a4,a5,a6,a7,a8,a9,CONFIRM");
      return;
    }
    applyPose(targetDeg);
    return;
  }

  if (cmdLine.startsWith("refine_pose,")) {
    float targetDeg[MOTOR_COUNT];
    if (!parseAnglesWithConfirm(cmdLine.substring(12), targetDeg)) {
      DEBUG_SERIAL.println("Parse error. Use: refine_pose,a1,a2,a3,a4,a5,a6,a7,a8,a9,CONFIRM");
      return;
    }
    refinePose(targetDeg);
    return;
  }

  if (cmdLine.equalsIgnoreCase("clear_offset_all,CONFIRM")) {
    clearHomingOffsetAll();
    return;
  }

  if (cmdLine.startsWith("preview_zero,")) {
    uint8_t id = 0;
    if (!parseIdPayload(cmdLine.substring(13), id)) {
      DEBUG_SERIAL.println("Parse error. Use: preview_zero,<id>");
      return;
    }
    previewZeroHere(id);
    return;
  }

  if (cmdLine.startsWith("preview_angle,")) {
    String payload = cmdLine.substring(14);
    int comma = payload.indexOf(',');
    if (comma < 0) {
      DEBUG_SERIAL.println("Parse error. Use: preview_angle,<id>,<deg>");
      return;
    }

    uint8_t id = 0;
    if (!parseIdPayload(payload.substring(0, comma), id)) {
      DEBUG_SERIAL.println("Invalid ID.");
      return;
    }

    String degToken = payload.substring(comma + 1);
    degToken.trim();
    if (degToken.length() == 0) {
      DEBUG_SERIAL.println("Invalid angle.");
      return;
    }

    printMotorPreviewForAngle(id, degToken.toFloat());
    return;
  }

  if (cmdLine.startsWith("apply_zero,")) {
    String idToken;
    if (!hasConfirmSuffix(cmdLine.substring(11), idToken)) {
      DEBUG_SERIAL.println("Parse error. Use: apply_zero,<id>,CONFIRM");
      return;
    }
    uint8_t id = 0;
    if (!parseIdPayload(idToken, id)) {
      DEBUG_SERIAL.println("Invalid ID.");
      return;
    }
    applyZeroHere(id);
    return;
  }

  if (cmdLine.startsWith("apply_angle,")) {
    String payload = cmdLine.substring(12);
    int firstComma = payload.indexOf(',');
    int secondComma = payload.indexOf(',', firstComma + 1);
    if (firstComma < 0 || secondComma < 0) {
      DEBUG_SERIAL.println("Parse error. Use: apply_angle,<id>,<deg>,CONFIRM");
      return;
    }

    String idToken = payload.substring(0, firstComma);
    String degToken = payload.substring(firstComma + 1, secondComma);
    String confirm = payload.substring(secondComma + 1);
    idToken.trim();
    degToken.trim();
    confirm.trim();

    if (!confirm.equalsIgnoreCase("CONFIRM")) {
      DEBUG_SERIAL.println("Missing CONFIRM. Use: apply_angle,<id>,<deg>,CONFIRM");
      return;
    }

    uint8_t id = 0;
    if (!parseIdPayload(idToken, id)) {
      DEBUG_SERIAL.println("Invalid ID.");
      return;
    }
    if (degToken.length() == 0) {
      DEBUG_SERIAL.println("Invalid angle.");
      return;
    }

    applyAngleHere(id, degToken.toFloat());
    return;
  }

  if (cmdLine.startsWith("clear_offset,")) {
    String idToken;
    if (!hasConfirmSuffix(cmdLine.substring(13), idToken)) {
      DEBUG_SERIAL.println("Parse error. Use: clear_offset,<id>,CONFIRM");
      return;
    }
    uint8_t id = 0;
    if (!parseIdPayload(idToken, id)) {
      DEBUG_SERIAL.println("Invalid ID.");
      return;
    }
    clearHomingOffset(id);
    return;
  }

  if (cmdLine.startsWith("nudge_offset,")) {
    String payload = cmdLine.substring(13);
    int firstComma = payload.indexOf(',');
    int secondComma = payload.indexOf(',', firstComma + 1);
    if (firstComma < 0 || secondComma < 0) {
      DEBUG_SERIAL.println("Parse error. Use: nudge_offset,<id>,<delta_ticks>,CONFIRM");
      return;
    }

    String idToken = payload.substring(0, firstComma);
    String deltaToken = payload.substring(firstComma + 1, secondComma);
    String confirm = payload.substring(secondComma + 1);
    idToken.trim();
    deltaToken.trim();
    confirm.trim();

    if (!confirm.equalsIgnoreCase("CONFIRM")) {
      DEBUG_SERIAL.println("Missing CONFIRM. Use: nudge_offset,<id>,<delta_ticks>,CONFIRM");
      return;
    }

    uint8_t id = 0;
    if (!parseIdPayload(idToken, id)) {
      DEBUG_SERIAL.println("Invalid ID.");
      return;
    }
    if (deltaToken.length() == 0) {
      DEBUG_SERIAL.println("Invalid delta ticks.");
      return;
    }

    nudgeHomingOffset(id, deltaToken.toInt());
    return;
  }

  if (cmdLine.startsWith("set_offset,")) {
    String payload = cmdLine.substring(11);
    int firstComma = payload.indexOf(',');
    int secondComma = payload.indexOf(',', firstComma + 1);
    if (firstComma < 0 || secondComma < 0) {
      DEBUG_SERIAL.println("Parse error. Use: set_offset,<id>,<homing_offset>,CONFIRM");
      return;
    }

    String idToken = payload.substring(0, firstComma);
    String offsetToken = payload.substring(firstComma + 1, secondComma);
    String confirm = payload.substring(secondComma + 1);
    idToken.trim();
    offsetToken.trim();
    confirm.trim();

    if (!confirm.equalsIgnoreCase("CONFIRM")) {
      DEBUG_SERIAL.println("Missing CONFIRM. Use: set_offset,<id>,<homing_offset>,CONFIRM");
      return;
    }

    uint8_t id = 0;
    if (!parseIdPayload(idToken, id)) {
      DEBUG_SERIAL.println("Invalid ID.");
      return;
    }
    if (offsetToken.length() == 0) {
      DEBUG_SERIAL.println("Invalid homing offset.");
      return;
    }

    setHomingOffset(id, offsetToken.toInt());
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

void setup() {
  DEBUG_SERIAL.begin(115200);
  while (!DEBUG_SERIAL) {}

  dxl.begin(DXL_BAUD);
  dxl.setPortProtocolVersion(DXL_PROTOCOL_VERSION);

  printUsage();
  DEBUG_SERIAL.print("Configured protocol ");
  DEBUG_SERIAL.print(DXL_PROTOCOL_VERSION, 1);
  DEBUG_SERIAL.print(" at ");
  DEBUG_SERIAL.print(DXL_BAUD);
  DEBUG_SERIAL.println(" bps.");

  torqueOffAll();
  configurePositionModeAll();
  scanMotors();
  printStatus();
}

void loop() {
  handleSerialInput();
}
