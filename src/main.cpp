#include <Arduino.h>

constexpr unsigned long DEBOUNCE_DELAY_MS = 20UL;
constexpr uint8_t BUTTON_COUNT = 10;

constexpr uint8_t BUTTON_1_PIN = 22;
constexpr uint8_t BUTTON_2_PIN = 23;
constexpr uint8_t BUTTON_3_PIN = 24;
constexpr uint8_t BUTTON_4_PIN = 25;
constexpr uint8_t BUTTON_5_PIN = 26;
constexpr uint8_t BUTTON_6_PIN = 27;
constexpr uint8_t BUTTON_7_PIN = 28;
constexpr uint8_t BUTTON_8_PIN = 29;
constexpr uint8_t BUTTON_9_PIN = 30;
constexpr uint8_t BUTTON_10_PIN = 31;

struct Button {
  uint8_t pin;
  uint8_t id;
  uint8_t lastRawReading;
  uint8_t stableState;
  unsigned long lastChangeTime;
};

Button buttons[BUTTON_COUNT] = {
    {BUTTON_1_PIN, 1, HIGH, HIGH, 0UL},
    {BUTTON_2_PIN, 2, HIGH, HIGH, 0UL},
    {BUTTON_3_PIN, 3, HIGH, HIGH, 0UL},
    {BUTTON_4_PIN, 4, HIGH, HIGH, 0UL},
    {BUTTON_5_PIN, 5, HIGH, HIGH, 0UL},
    {BUTTON_6_PIN, 6, HIGH, HIGH, 0UL},
    {BUTTON_7_PIN, 7, HIGH, HIGH, 0UL},
    {BUTTON_8_PIN, 8, HIGH, HIGH, 0UL},
    {BUTTON_9_PIN, 9, HIGH, HIGH, 0UL},
    {BUTTON_10_PIN, 10, HIGH, HIGH, 0UL},
};

void sendButtonEvent(uint8_t id, const char *action) {
  Serial.print(F("{\"type\":\"button\",\"id\":"));
  Serial.print(id);
  Serial.print(F(",\"action\":\""));
  Serial.print(action);
  Serial.println(F("\"}"));
}

void updateButton(Button &button, unsigned long now) {
  const uint8_t rawReading = digitalRead(button.pin);

  if (rawReading != button.lastRawReading) {
    button.lastRawReading = rawReading;
    button.lastChangeTime = now;
  }

  if ((now - button.lastChangeTime) < DEBOUNCE_DELAY_MS) {
    return;
  }

  if (rawReading == button.stableState) {
    return;
  }

  button.stableState = rawReading;

  if (button.stableState == LOW) {
    sendButtonEvent(button.id, "pressed");
  } else {
    sendButtonEvent(button.id, "released");
  }
}

void setupButtons() {
  const unsigned long now = millis();

  for (uint8_t i = 0; i < BUTTON_COUNT; ++i) {
    pinMode(buttons[i].pin, INPUT_PULLUP);

    const uint8_t initialReading = digitalRead(buttons[i].pin);
    buttons[i].lastRawReading = initialReading;
    buttons[i].stableState = initialReading;
    buttons[i].lastChangeTime = now;
  }
}

void setup() {
  Serial.begin(115200);
  setupButtons();

  Serial.println(F("STREAM_DECK_READY"));
  Serial.print(F("BUTTON_COUNT="));
  Serial.println(BUTTON_COUNT);
}

void loop() {
  const unsigned long now = millis();

  for (uint8_t i = 0; i < BUTTON_COUNT; ++i) {
    updateButton(buttons[i], now);
  }
}

/*
Test plan:
1. Press every key individually and verify the correct pressed/released ID.
2. Hold one key and verify that only one pressed event is sent.
3. Press one key repeatedly and verify every valid press/release pair.
4. Press two or more keys at the same time and verify independent events.
5. Verify that switch bounce does not create duplicate pressed or released events.
*/
