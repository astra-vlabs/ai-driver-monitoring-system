#include <HardwareSerial.h>

HardwareSerial sim800(2);

// ---------------- Pins ----------------
#define SIM_RX 16          // ESP32 RX <- SIM800 TX
#define SIM_TX 17          // ESP32 TX -> SIM800 RX
#define BUZZER_PIN 25

// -------------- Phone Number ----------
const char phoneNumber[] = "+263783836950";

// --------------------------------------

void setup() {
  Serial.begin(115200);
  sim800.begin(9600, SERIAL_8N1, SIM_RX, SIM_TX);

  delay(3000);

  Serial.println("==================================");
  Serial.println("SIM800L_Emergency_Alert_System");
  Serial.println("Type ALERT then press ENTER");
  Serial.println("==================================");

  ledcAttach(BUZZER_PIN, 2000, 8);

  testSIM();
}

void loop() {

  while (sim800.available()) {
    Serial.write(sim800.read());
  }

  if (Serial.available()) {

    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    if (cmd.equalsIgnoreCase("ALERT")) {

      Serial.println("\nEmergency Triggered!");

      ringBuzzer();

      bool success = makeCall();

      if (!success) {
        Serial.println("Call failed.");
        sendSMS(
          "ALERT!\n"
          "Driver intoxication detected.\n"
          "Immediate attention required."
        );
      }
      else {
        Serial.println("Call completed.");
      }

      Serial.println("\nReady...");
    }
  }
}

//====================================================

void testSIM() {

  sendAT("AT", 1000);
  sendAT("AT+CSQ", 1000);
  sendAT("AT+CREG?", 1000);
}

//====================================================

void sendAT(String cmd, int waitTime) {

  Serial.print("\n>> ");
  Serial.println(cmd);

  sim800.println(cmd);

  delay(waitTime);

  while (sim800.available()) {
    Serial.write(sim800.read());
  }
}

//====================================================

void ringBuzzer() {

  Serial.println("Buzzer...");

  unsigned long start = millis();

  while (millis() - start < 5000) {

    ledcWriteTone(BUZZER_PIN, 1000);
    delay(250);

    ledcWriteTone(BUZZER_PIN, 1500);
    delay(250);
  }

  ledcWriteTone(BUZZER_PIN, 0);
}

//====================================================

bool makeCall() {

  while (sim800.available())
    sim800.read();

  Serial.println("Dialing...");

  sim800.print("ATD");
  sim800.print(phoneNumber);
  sim800.println(";");

  unsigned long start = millis();

  bool connected = false;

  while (millis() - start < 15000) {

    while (sim800.available()) {

      String line = sim800.readStringUntil('\n');
      line.trim();

      if (line.length()) {
        Serial.println(line);

        if (line.indexOf("OK") >= 0)
          connected = true;

        if (line.indexOf("CONNECT") >= 0)
          connected = true;

        if (line.indexOf("BUSY") >= 0)
          break;

        if (line.indexOf("NO CARRIER") >= 0)
          break;

        if (line.indexOf("NO ANSWER") >= 0)
          break;

        if (line.indexOf("ERROR") >= 0)
          break;
      }
    }
  }

  sim800.println("ATH");

  delay(1000);

  return connected;
}

//====================================================

bool sendSMS(String message) {

  Serial.println("Sending SMS...");

  sim800.println("AT+CMGF=1");
  delay(1000);

  while (sim800.available())
    Serial.write(sim800.read());

  sim800.print("AT+CMGS=\"");
  sim800.print(phoneNumber);
  sim800.println("\"");

  delay(1000);

  while (sim800.available())
    Serial.write(sim800.read());

  sim800.print(message);

  delay(500);

  sim800.write(26);

  unsigned long start = millis();

  while (millis() - start < 15000) {

    while (sim800.available()) {

      String line = sim800.readStringUntil('\n');
      line.trim();

      if (line.length()) {

        Serial.println(line);

        if (line.indexOf("OK") >= 0) {
          Serial.println("SMS Sent");
          return true;
        }

        if (line.indexOf("ERROR") >= 0) {
          Serial.println("SMS Failed");
          return false;
        }
      }
    }
  }

  Serial.println("SMS Timeout");

  return false;
}