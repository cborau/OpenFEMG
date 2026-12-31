// Arduino Uno R3, MyoWare 2.0 envelope (ENV) outputs, BLE UART bridge.
// Upload with all electrode leads disconnected. Use battery power for sensing.
#include <SoftwareSerial.h>

#ifndef OPENFEMG_CHANNELS
#define OPENFEMG_CHANNELS 1  // Set to 2 when the second ENV output is wired to A3.
#endif

#if OPENFEMG_CHANNELS != 1 && OPENFEMG_CHANNELS != 2
#error "OPENFEMG_CHANNELS must be 1 or 2"
#endif

constexpr unsigned long kPeriodUs = 20000UL;  // 50 Hz for the envelope only.
constexpr long kBaud = 38400;  // Match the bridge's data-mode baud rate.
SoftwareSerial radio(2, 3);  // RX from TXD, TX through a divider to RXD.
unsigned long lastSample;

void setup() {
  radio.begin(kBaud);
  lastSample = micros();
}

void loop() {
  const unsigned long now = micros();
  // Unsigned subtraction works across the micros() rollover. Skip missed
  // periods instead of sending a burst that looks like fresh measurements.
  const unsigned long elapsed = now - lastSample;
  if (elapsed < kPeriodUs) return;
  lastSample += elapsed - elapsed % kPeriodUs;

  const int first = analogRead(A0);
#if OPENFEMG_CHANNELS == 2
  const int second = analogRead(A3);
  radio.print(first);
  radio.print(',');
  radio.println(second);
#else
  radio.println(first);
#endif
}
