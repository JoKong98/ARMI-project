#include <Dynamixel2Arduino.h>

#define DXL_SERIAL   Serial1
#define DEBUG_SERIAL Serial

const uint8_t DXL_DIR_PIN = 2;
const float DXL_PROTOCOL_VERSION = 2.0;
const uint32_t DXL_BAUD = 1000000;
const bool AUTO_SCAN_ON_BOOT = true;

Dynamixel2Arduino dxl(DXL_SERIAL, DXL_DIR_PIN);
using namespace ControlTableItem;

String lineBuf;

bool parseTwoIds(const String& payload, uint8_t& oldId, uint8_t& newId) {
  int comma = payload.indexOf(',');
  if (comma < 0) return false;

  String oldToken = payload.substring(0, comma);
  String newToken = payload.substring(comma + 1);
  oldToken.trim();
  newToken.trim();

  if (oldToken.length() == 0 || newToken.length() == 0) return false;

  int oldValue = oldToken.toInt();
  int newValue = newToken.toInt();
  if (oldValue < 0 || oldValue > 252 || newValue < 0 || newValue > 252) {
    return false;
  }

  oldId = (uint8_t)oldValue;
  newId = (uint8_t)newValue;
  return true;
}

void printUsage() {
  DEBUG_SERIAL.println();
  DEBUG_SERIAL.println("=== DYNAMIXEL ID changer ===");
  DEBUG_SERIAL.println("Use with only the target motor connected if possible.");
  DEBUG_SERIAL.println();
  DEBUG_SERIAL.println("Commands:");
  DEBUG_SERIAL.println("  scan");
  DEBUG_SERIAL.println("  ping,<id>");
  DEBUG_SERIAL.println("  change,<old_id>,<new_id>");
  DEBUG_SERIAL.println("  help");
  DEBUG_SERIAL.println();
  DEBUG_SERIAL.println("Examples:");
  DEBUG_SERIAL.println("  scan");
  DEBUG_SERIAL.println("  ping,1");
  DEBUG_SERIAL.println("  change,1,3");
  DEBUG_SERIAL.println();
}

void scanMotors() {
  DEBUG_SERIAL.println("Scanning IDs 0..252...");
  int found = 0;

  for (int id = 0; id <= 252; id++) {
    if (dxl.ping((uint8_t)id)) {
      DEBUG_SERIAL.print("FOUND ID ");
      DEBUG_SERIAL.println(id);
      found++;
    }
    delay(4);
  }

  DEBUG_SERIAL.print("Scan complete. Found ");
  DEBUG_SERIAL.print(found);
  DEBUG_SERIAL.println(" motor(s).");
}

void pingMotor(uint8_t id) {
  DEBUG_SERIAL.print("Pinging ID ");
  DEBUG_SERIAL.print(id);
  DEBUG_SERIAL.print(": ");
  DEBUG_SERIAL.println(dxl.ping(id) ? "OK" : "not found");
}

void changeMotorId(uint8_t oldId, uint8_t newId) {
  if (oldId == newId) {
    DEBUG_SERIAL.println("Old ID and new ID are the same. Nothing to do.");
    return;
  }

  DEBUG_SERIAL.print("Checking old ID ");
  DEBUG_SERIAL.println(oldId);
  if (!dxl.ping(oldId)) {
    DEBUG_SERIAL.println("Old ID not found. Abort.");
    return;
  }

  DEBUG_SERIAL.print("Checking new ID ");
  DEBUG_SERIAL.println(newId);
  if (dxl.ping(newId)) {
    DEBUG_SERIAL.println("New ID is already in use. Abort.");
    return;
  }

  DEBUG_SERIAL.println("Writing new ID...");
  dxl.torqueOff(oldId);
  delay(50);

  bool ok = dxl.writeControlTableItem(ID, oldId, newId);
  delay(200);

  if (!ok) {
    DEBUG_SERIAL.println("ID write failed.");
    return;
  }

  DEBUG_SERIAL.print("Verifying new ID ");
  DEBUG_SERIAL.print(newId);
  DEBUG_SERIAL.print(": ");
  if (dxl.ping(newId)) {
    DEBUG_SERIAL.println("OK");
    DEBUG_SERIAL.println("ID change complete.");
  } else {
    DEBUG_SERIAL.println("not found");
    DEBUG_SERIAL.println("Write returned OK, but verification failed. Power-cycle and scan.");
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

  if (cmdLine.startsWith("ping,")) {
    String idToken = cmdLine.substring(5);
    idToken.trim();
    int id = idToken.toInt();
    if (id < 0 || id > 252) {
      DEBUG_SERIAL.println("Invalid ID. Use 0..252.");
      return;
    }
    pingMotor((uint8_t)id);
    return;
  }

  if (cmdLine.startsWith("change,")) {
    uint8_t oldId = 0;
    uint8_t newId = 0;
    if (!parseTwoIds(cmdLine.substring(7), oldId, newId)) {
      DEBUG_SERIAL.println("Parse error. Use: change,<old_id>,<new_id>");
      return;
    }
    changeMotorId(oldId, newId);
    return;
  }

  DEBUG_SERIAL.println("Unknown command.");
  printUsage();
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

  if (AUTO_SCAN_ON_BOOT) {
    scanMotors();
  }
}

void loop() {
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
