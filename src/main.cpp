#include <Arduino.h>
#include <ArduinoJson.h>
#include <LiquidCrystal_I2C.h>
#include <Wire.h>
#include <string.h>

constexpr const char *FIRMWARE_VERSION = "0.2.1";
constexpr unsigned long DEBOUNCE_DELAY_MS = 20UL;
constexpr unsigned long LCD_RENDER_INTERVAL_MS = 30UL;
constexpr unsigned long POT_SAMPLE_INTERVAL_MS = 40UL;
constexpr unsigned long POT_RATE_LIMIT_MS = 150UL;
constexpr uint8_t BUTTON_COUNT = 10;
constexpr uint8_t CONTROL_BUTTON_COUNT = 3;
constexpr uint8_t POTENTIOMETER_COUNT = 1;
constexpr uint8_t LCD_COUNT = 2;
constexpr uint8_t LCD_COLUMNS = 16;
constexpr uint8_t LCD_ROWS = 2;
constexpr uint8_t MENU_PAGE_COUNT = 10;
constexpr uint8_t SERIAL_BUFFER_SIZE = 255;
constexpr uint8_t POT_FILTER_DIVISOR = 4;
constexpr int POT_DEADBAND_RAW = 8;
constexpr int POT_HYSTERESIS_RAW = 16;

constexpr uint8_t TOP_LCD_ADDRESS = 0x27;
constexpr uint8_t BOTTOM_LCD_ADDRESS = 0x27;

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

constexpr uint8_t NAV_SELECT_PIN = 32;
constexpr uint8_t NAV_BACK_PIN = 33;
constexpr uint8_t NAV_MODE_PIN = 34;
constexpr uint8_t POTENTIOMETER_PIN = A0;
constexpr uint8_t BOTTOM_LCD_SCL_PIN = 52;
constexpr uint8_t BOTTOM_LCD_SDA_PIN = 53;

LiquidCrystal_I2C topDisplay(TOP_LCD_ADDRESS, LCD_COLUMNS, LCD_ROWS);

class SoftwareI2cPcf8574Lcd {
 public:
  SoftwareI2cPcf8574Lcd(uint8_t address, uint8_t sdaPin, uint8_t sclPin)
      : address_(address), sdaPin_(sdaPin), sclPin_(sclPin), backlightMask_(PCF8574_LCD_BACKLIGHT) {}

  void init() {
    sdaHigh();
    sclHigh();
    delay(50);
    write4Bits(0x03 << 4);
    delayMicroseconds(4500);
    write4Bits(0x03 << 4);
    delayMicroseconds(4500);
    write4Bits(0x03 << 4);
    delayMicroseconds(150);
    write4Bits(0x02 << 4);
    command(0x28);
    command(0x08);
    command(0x01);
    delayMicroseconds(2000);
    command(0x06);
    command(0x0C);
  }

  bool probe() {
    start();
    const bool acknowledged = writeByte((address_ << 1) | 0);
    stop();
    return acknowledged;
  }

  void backlight() {
    backlightMask_ = PCF8574_LCD_BACKLIGHT;
    expanderWrite(0);
  }

  void noBacklight() {
    backlightMask_ = PCF8574_LCD_NOBACKLIGHT;
    expanderWrite(0);
  }

  void clear() {
    command(0x01);
    delayMicroseconds(2000);
  }

  void setCursor(uint8_t col, uint8_t row) {
    static const uint8_t rowOffsets[] = {0x00, 0x40};
    command(0x80 | (col + rowOffsets[row < LCD_ROWS ? row : 0]));
  }

  void print(char value) {
    write(value);
  }

 private:
  static constexpr uint8_t PCF8574_LCD_BACKLIGHT = 0x08;
  static constexpr uint8_t PCF8574_LCD_NOBACKLIGHT = 0x00;
  static constexpr uint8_t ENABLE = 0x04;
  static constexpr uint8_t RS = 0x01;
  static constexpr uint8_t I2C_DELAY_US = 5;

  uint8_t address_;
  uint8_t sdaPin_;
  uint8_t sclPin_;
  uint8_t backlightMask_;

  void sdaHigh() {
    pinMode(sdaPin_, INPUT_PULLUP);
  }

  void sdaLow() {
    pinMode(sdaPin_, OUTPUT);
    digitalWrite(sdaPin_, LOW);
  }

  void sclHigh() {
    pinMode(sclPin_, INPUT_PULLUP);
    delayMicroseconds(I2C_DELAY_US);
  }

  void sclLow() {
    pinMode(sclPin_, OUTPUT);
    digitalWrite(sclPin_, LOW);
    delayMicroseconds(I2C_DELAY_US);
  }

  void start() {
    sdaHigh();
    sclHigh();
    sdaLow();
    sclLow();
  }

  void stop() {
    sdaLow();
    sclHigh();
    sdaHigh();
    delayMicroseconds(I2C_DELAY_US);
  }

  bool writeByte(uint8_t value) {
    for (uint8_t mask = 0x80; mask != 0; mask >>= 1) {
      if (value & mask) {
        sdaHigh();
      } else {
        sdaLow();
      }
      sclHigh();
      sclLow();
    }

    sdaHigh();
    sclHigh();
    const bool acknowledged = digitalRead(sdaPin_) == LOW;
    sclLow();
    return acknowledged;
  }

  void expanderWrite(uint8_t value) {
    start();
    writeByte((address_ << 1) | 0);
    writeByte(value | backlightMask_);
    stop();
  }

  void pulseEnable(uint8_t value) {
    expanderWrite(value | ENABLE);
    delayMicroseconds(1);
    expanderWrite(value & ~ENABLE);
    delayMicroseconds(50);
  }

  void write4Bits(uint8_t value) {
    expanderWrite(value);
    pulseEnable(value);
  }

  void send(uint8_t value, uint8_t mode) {
    write4Bits((value & 0xF0) | mode);
    write4Bits(((value << 4) & 0xF0) | mode);
  }

  void command(uint8_t value) {
    send(value, 0);
  }

  void write(uint8_t value) {
    send(value, RS);
  }
};

SoftwareI2cPcf8574Lcd bottomDisplay(BOTTOM_LCD_ADDRESS, BOTTOM_LCD_SDA_PIN, BOTTOM_LCD_SCL_PIN);

struct Button {
  uint8_t pin;
  uint8_t id;
  uint8_t lastRawReading;
  uint8_t stableState;
  unsigned long lastChangeTime;
};

struct ControlButton {
  uint8_t pin;
  const char *name;
  uint8_t lastRawReading;
  uint8_t stableState;
  unsigned long lastChangeTime;
};

struct LcdBuffer {
  char current[LCD_ROWS][LCD_COLUMNS + 1];
  char target[LCD_ROWS][LCD_COLUMNS + 1];
};

struct DisplayState {
  LcdBuffer normalTop;
  LcdBuffer normalBottom;
  LcdBuffer notificationTop;
  LcdBuffer notificationBottom;
  bool notificationTopActive;
  bool notificationBottomActive;
  bool forceTopRender;
  bool forceBottomRender;
  unsigned long notificationExpiresAt;
  bool topBacklight;
  bool bottomBacklight;
  bool topPresent;
  bool bottomPresent;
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

ControlButton controls[CONTROL_BUTTON_COUNT] = {
    {NAV_SELECT_PIN, "select", HIGH, HIGH, 0UL},
    {NAV_BACK_PIN, "back", HIGH, HIGH, 0UL},
    {NAV_MODE_PIN, "mode", HIGH, HIGH, 0UL},
};

DisplayState displayState = {};
char serialBuffer[SERIAL_BUFFER_SIZE + 1];
uint8_t serialBufferLength = 0;
bool serialOverflow = false;
unsigned long lastLcdRenderTime = 0UL;
unsigned long lastPotSampleTime = 0UL;
unsigned long lastPotEventTime = 0UL;
int filteredPotRaw = 0;
int lastPotEventRaw = 0;
int lastPotPage = 0;

void formatLcdLine(char *target, const char *source) {
  uint8_t index = 0;
  if (source != nullptr) {
    while (source[index] != '\0' && index < LCD_COLUMNS) {
      target[index] = source[index];
      ++index;
    }
  }
  while (index < LCD_COLUMNS) {
    target[index++] = ' ';
  }
  target[LCD_COLUMNS] = '\0';
}

void resetBuffer(LcdBuffer &buffer) {
  for (uint8_t row = 0; row < LCD_ROWS; ++row) {
    formatLcdLine(buffer.current[row], "");
    formatLcdLine(buffer.target[row], "");
  }
}

void setBufferLines(LcdBuffer &buffer, const char *line1, const char *line2) {
  formatLcdLine(buffer.target[0], line1);
  formatLcdLine(buffer.target[1], line2);
}

void copyTargetToCurrent(LcdBuffer &buffer) {
  for (uint8_t row = 0; row < LCD_ROWS; ++row) {
    memcpy(buffer.current[row], buffer.target[row], LCD_COLUMNS + 1);
  }
}

template <typename LcdType>
void writeTwoRowsNow(LcdType &lcd, LcdBuffer &buffer) {
  lcd.clear();
  delayMicroseconds(2000);
  for (uint8_t row = 0; row < LCD_ROWS; ++row) {
    lcd.setCursor(0, row);
    for (uint8_t col = 0; col < LCD_COLUMNS; ++col) {
      lcd.print(buffer.target[row][col]);
      buffer.current[row][col] = buffer.target[row][col];
    }
  }
}

void applyDisplayBacklights() {
  if (displayState.topBacklight) {
    topDisplay.backlight();
  } else {
    topDisplay.noBacklight();
  }
  if (displayState.bottomBacklight) {
    bottomDisplay.backlight();
  } else {
    bottomDisplay.noBacklight();
  }
}

void reinitializeDisplaysForWrite() {
  topDisplay.init();
  bottomDisplay.init();
  applyDisplayBacklights();
  Serial.println(F("DISPLAY_REINIT"));
}

void writeNormalDisplaysNow(bool reinitialize = false) {
  if (reinitialize) {
    reinitializeDisplaysForWrite();
  }
  writeTwoRowsNow(topDisplay, displayState.normalTop);
  writeTwoRowsNow(bottomDisplay, displayState.normalBottom);
  Serial.println(F("DISPLAY_WRITE_NOW"));
}

void printDisplayFrameDiagnostic() {
  Serial.print(F("DISPLAY_TOP1="));
  Serial.println(displayState.normalTop.target[0]);
  Serial.print(F("DISPLAY_TOP2="));
  Serial.println(displayState.normalTop.target[1]);
  Serial.print(F("DISPLAY_BOTTOM1="));
  Serial.println(displayState.normalBottom.target[0]);
  Serial.print(F("DISPLAY_BOTTOM2="));
  Serial.println(displayState.normalBottom.target[1]);
}

void initializeDisplayBuffers() {
  resetBuffer(displayState.normalTop);
  resetBuffer(displayState.normalBottom);
  resetBuffer(displayState.notificationTop);
  resetBuffer(displayState.notificationBottom);
  setBufferLines(displayState.normalTop, "DeskDeck v0.2.1", "Waiting for PC");
  setBufferLines(displayState.normalBottom, "USB Serial Ready", "Page: Overview");
  displayState.notificationTopActive = false;
  displayState.notificationBottomActive = false;
  displayState.forceTopRender = true;
  displayState.forceBottomRender = true;
  displayState.notificationExpiresAt = 0UL;
  displayState.topBacklight = true;
  displayState.bottomBacklight = true;
}

void sendButtonEvent(uint8_t id, const char *action) {
  Serial.print(F("{\"type\":\"button\",\"id\":"));
  Serial.print(id);
  Serial.print(F(",\"action\":\""));
  Serial.print(action);
  Serial.println(F("\"}"));
}

void sendControlEvent(const char *control, const char *action) {
  Serial.print(F("{\"type\":\"control\",\"control\":\""));
  Serial.print(control);
  Serial.print(F("\",\"action\":\""));
  Serial.print(action);
  Serial.println(F("\"}"));
}

void sendPotPageChanged(uint8_t page, int raw) {
  const float normalized = constrain(raw, 0, 1023) / 1023.0f;
  Serial.print(F("{\"type\":\"menu\",\"control\":\"pot\",\"action\":\"page_changed\",\"page\":"));
  Serial.print(page);
  Serial.print(F(",\"raw\":"));
  Serial.print(raw);
  Serial.print(F(",\"normalized\":"));
  Serial.print(normalized, 3);
  Serial.println(F("}"));
}

void sendDeviceReady() {
  Serial.print(F("{\"type\":\"device_ready\",\"device\":\"DeskDeck\",\"macro_buttons\":"));
  Serial.print(BUTTON_COUNT);
  Serial.print(F(",\"control_buttons\":"));
  Serial.print(CONTROL_BUTTON_COUNT);
  Serial.print(F(",\"potentiometers\":"));
  Serial.print(POTENTIOMETER_COUNT);
  Serial.print(F(",\"lcd_count\":"));
  Serial.print(LCD_COUNT);
  Serial.print(F(",\"firmware_version\":\""));
  Serial.print(FIRMWARE_VERSION);
  Serial.println(F("\"}"));
}

void sendDiagnostic(const __FlashStringHelper *message) {
  Serial.println(message);
}

void updateButton(Button &button, unsigned long now) {
  const uint8_t rawReading = digitalRead(button.pin);

  if (rawReading != button.lastRawReading) {
    button.lastRawReading = rawReading;
    button.lastChangeTime = now;
  }

  if ((now - button.lastChangeTime) < DEBOUNCE_DELAY_MS || rawReading == button.stableState) {
    return;
  }

  button.stableState = rawReading;
  sendButtonEvent(button.id, button.stableState == LOW ? "pressed" : "released");
}

void updateControlButton(ControlButton &button, unsigned long now) {
  const uint8_t rawReading = digitalRead(button.pin);

  if (rawReading != button.lastRawReading) {
    button.lastRawReading = rawReading;
    button.lastChangeTime = now;
  }

  if ((now - button.lastChangeTime) < DEBOUNCE_DELAY_MS || rawReading == button.stableState) {
    return;
  }

  button.stableState = rawReading;
  sendControlEvent(button.name, button.stableState == LOW ? "pressed" : "released");
}

int pageForPotRaw(int raw) {
  const long page = (static_cast<long>(constrain(raw, 0, 1023)) * MENU_PAGE_COUNT) / 1024L;
  return constrain(static_cast<int>(page), 0, MENU_PAGE_COUNT - 1);
}

bool potMovedEnoughForPage(int candidatePage, int raw) {
  if (candidatePage == lastPotPage) {
    return false;
  }

  const int boundary = candidatePage > lastPotPage
                           ? (candidatePage * 1024) / MENU_PAGE_COUNT
                           : ((lastPotPage * 1024) / MENU_PAGE_COUNT);
  return abs(raw - boundary) >= POT_HYSTERESIS_RAW && abs(raw - lastPotEventRaw) >= POT_DEADBAND_RAW;
}

void updatePotentiometer(unsigned long now) {
  if ((now - lastPotSampleTime) < POT_SAMPLE_INTERVAL_MS) {
    return;
  }
  lastPotSampleTime = now;

  const int raw = analogRead(POTENTIOMETER_PIN);
  filteredPotRaw = ((filteredPotRaw * (POT_FILTER_DIVISOR - 1)) + raw) / POT_FILTER_DIVISOR;
  const int candidatePage = pageForPotRaw(filteredPotRaw);

  if (!potMovedEnoughForPage(candidatePage, filteredPotRaw)) {
    return;
  }
  if ((now - lastPotEventTime) < POT_RATE_LIMIT_MS) {
    return;
  }

  lastPotPage = candidatePage;
  lastPotEventRaw = filteredPotRaw;
  lastPotEventTime = now;
  sendPotPageChanged(static_cast<uint8_t>(candidatePage), filteredPotRaw);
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

void setupControls() {
  const unsigned long now = millis();
  for (uint8_t i = 0; i < CONTROL_BUTTON_COUNT; ++i) {
    pinMode(controls[i].pin, INPUT_PULLUP);
    const uint8_t initialReading = digitalRead(controls[i].pin);
    controls[i].lastRawReading = initialReading;
    controls[i].stableState = initialReading;
    controls[i].lastChangeTime = now;
  }
}

void setupPotentiometer() {
  filteredPotRaw = analogRead(POTENTIOMETER_PIN);
  lastPotEventRaw = filteredPotRaw;
  lastPotPage = pageForPotRaw(filteredPotRaw);
  lastPotSampleTime = millis();
  lastPotEventTime = millis();
}

void printHexAddress(uint8_t address) {
  Serial.print(F("0x"));
  if (address < 16) {
    Serial.print('0');
  }
  Serial.print(address, HEX);
}

bool scanAddress(uint8_t targetAddress) {
  Wire.beginTransmission(targetAddress);
  return Wire.endTransmission() == 0;
}

void scanI2cBus() {
  uint8_t foundCount = 0;
  for (uint8_t address = 1; address < 127; ++address) {
    Wire.beginTransmission(address);
    if (Wire.endTransmission() == 0) {
      ++foundCount;
      Serial.print(F("I2C_DEVICE_FOUND="));
      printHexAddress(address);
      Serial.println();
    }
  }

  displayState.topPresent = scanAddress(TOP_LCD_ADDRESS);
  displayState.bottomPresent = bottomDisplay.probe();
  if (displayState.bottomPresent) {
    Serial.print(F("SOFTWARE_I2C_DEVICE_FOUND="));
    printHexAddress(BOTTOM_LCD_ADDRESS);
    Serial.println();
  }

  Serial.print(F("LCD_TOP_READY="));
  Serial.println(displayState.topPresent ? 1 : 0);
  Serial.print(F("LCD_BOTTOM_READY="));
  Serial.println(displayState.bottomPresent ? 1 : 0);
  Serial.print(F("LCD_TOP_BUS=HARDWARE_I2C_ADDRESS_"));
  printHexAddress(TOP_LCD_ADDRESS);
  Serial.println();
  Serial.print(F("LCD_BOTTOM_BUS=SOFTWARE_I2C_SDA_"));
  Serial.print(BOTTOM_LCD_SDA_PIN);
  Serial.print(F("_SCL_"));
  Serial.print(BOTTOM_LCD_SCL_PIN);
  Serial.print(F("_ADDRESS_"));
  printHexAddress(BOTTOM_LCD_ADDRESS);
  Serial.println();

  if (foundCount == 0) {
    Serial.println(F("LCD_DIAGNOSTIC=NO_HARDWARE_I2C_DEVICES_FOUND"));
  } else if (!displayState.topPresent || !displayState.bottomPresent) {
    Serial.println(F("LCD_DIAGNOSTIC=EXPECTED_LCD_ADDRESS_MISSING"));
  }
}

void setupDisplays() {
  Wire.begin();
  initializeDisplayBuffers();
  scanI2cBus();

  topDisplay.init();
  bottomDisplay.init();
  applyDisplayBacklights();
  writeNormalDisplaysNow();
}

bool targetIncludes(const char *target, const char *name) {
  return strcmp(target, name) == 0 || strcmp(target, "both") == 0;
}

void handleDisplayFrame(JsonDocument &doc) {
  JsonObject top = doc["top"];
  JsonObject bottom = doc["bottom"];
  setBufferLines(displayState.normalTop, top["line1"] | "", top["line2"] | "");
  setBufferLines(displayState.normalBottom, bottom["line1"] | "", bottom["line2"] | "");
  displayState.forceTopRender = true;
  displayState.forceBottomRender = true;
  printDisplayFrameDiagnostic();
  writeNormalDisplaysNow(true);
  displayState.forceTopRender = false;
  displayState.forceBottomRender = false;
  Serial.println(F("DISPLAY_FRAME_OK"));
}

void handleDisplayNotification(JsonDocument &doc, unsigned long now) {
  const char *target = doc["target"] | "bottom";
  const char *line1 = doc["line1"] | "";
  const char *line2 = doc["line2"] | "";
  const unsigned long timeoutMs = doc["timeout_ms"] | 2500UL;

  if (targetIncludes(target, "top")) {
    setBufferLines(displayState.notificationTop, line1, line2);
    displayState.notificationTopActive = true;
    displayState.forceTopRender = true;
  }
  if (targetIncludes(target, "bottom")) {
    setBufferLines(displayState.notificationBottom, line1, line2);
    displayState.notificationBottomActive = true;
    displayState.forceBottomRender = true;
  }
  displayState.notificationExpiresAt = now + timeoutMs;
}

void handleDisplayBacklight(JsonDocument &doc) {
  const char *target = doc["target"] | "both";
  const bool enabled = doc["enabled"] | true;

  if (targetIncludes(target, "top")) {
    displayState.topBacklight = enabled;
    enabled ? topDisplay.backlight() : topDisplay.noBacklight();
  }
  if (targetIncludes(target, "bottom")) {
    displayState.bottomBacklight = enabled;
    enabled ? bottomDisplay.backlight() : bottomDisplay.noBacklight();
  }
}

void handleSerialCommand(const char *line, unsigned long now) {
  StaticJsonDocument<768> doc;
  const DeserializationError error = deserializeJson(doc, line);
  if (error) {
    Serial.println(F("DISPLAY_JSON_ERROR=INVALID"));
    return;
  }

  const char *type = doc["type"] | "";
  if (strcmp(type, "display_frame") == 0) {
    handleDisplayFrame(doc);
  } else if (strcmp(type, "display_notification") == 0) {
    handleDisplayNotification(doc, now);
  } else if (strcmp(type, "display_backlight") == 0) {
    handleDisplayBacklight(doc);
  } else {
    Serial.println(F("DISPLAY_JSON_ERROR=UNSUPPORTED_TYPE"));
  }
}

void updateSerialInput(unsigned long now) {
  while (Serial.available() > 0) {
    const char incoming = static_cast<char>(Serial.read());
    if (incoming == '\r') {
      continue;
    }

    if (incoming == '\n') {
      if (serialOverflow) {
        Serial.println(F("DISPLAY_JSON_ERROR=TOO_LONG"));
      } else {
        serialBuffer[serialBufferLength] = '\0';
        if (serialBufferLength > 0) {
          handleSerialCommand(serialBuffer, now);
        }
      }
      serialBufferLength = 0;
      serialOverflow = false;
      continue;
    }

    if (serialBufferLength < SERIAL_BUFFER_SIZE) {
      serialBuffer[serialBufferLength++] = incoming;
    } else {
      serialOverflow = true;
    }
  }
}

void maybeExpireNotification(unsigned long now) {
  if ((displayState.notificationTopActive || displayState.notificationBottomActive) &&
      static_cast<long>(now - displayState.notificationExpiresAt) >= 0) {
    if (displayState.notificationTopActive) {
      displayState.forceTopRender = true;
    }
    if (displayState.notificationBottomActive) {
      displayState.forceBottomRender = true;
    }
    displayState.notificationTopActive = false;
    displayState.notificationBottomActive = false;
  }
}

template <typename LcdType>
bool renderBuffer(LcdType &lcd, LcdBuffer &normal, LcdBuffer &notification, bool notificationActive, bool forceRender) {
  LcdBuffer &effective = notificationActive ? notification : normal;
  bool rendered = false;
  if (forceRender) {
    lcd.clear();
    delayMicroseconds(2000);
  }
  for (uint8_t row = 0; row < LCD_ROWS; ++row) {
    bool rowChanged = forceRender;
    for (uint8_t col = 0; col < LCD_COLUMNS; ++col) {
      if (normal.current[row][col] != effective.target[row][col]) {
        rowChanged = true;
        break;
      }
    }
    if (!rowChanged) {
      continue;
    }
    lcd.setCursor(0, row);
    for (uint8_t col = 0; col < LCD_COLUMNS; ++col) {
      lcd.print(effective.target[row][col]);
      normal.current[row][col] = effective.target[row][col];
    }
    rendered = true;
  }
  return rendered;
}

void renderDisplays(unsigned long now) {
  maybeExpireNotification(now);
  if ((now - lastLcdRenderTime) < LCD_RENDER_INTERVAL_MS) {
    return;
  }
  lastLcdRenderTime = now;
  if (renderBuffer(topDisplay, displayState.normalTop, displayState.notificationTop, displayState.notificationTopActive, displayState.forceTopRender)) {
    Serial.println(F("DISPLAY_RENDER_TOP"));
  }
  if (renderBuffer(bottomDisplay, displayState.normalBottom, displayState.notificationBottom, displayState.notificationBottomActive, displayState.forceBottomRender)) {
    Serial.println(F("DISPLAY_RENDER_BOTTOM"));
  }
  displayState.forceTopRender = false;
  displayState.forceBottomRender = false;
}

void setup() {
  Serial.begin(115200);
  setupButtons();
  setupControls();
  setupPotentiometer();

  Serial.println(F("STREAM_DECK_READY"));
  Serial.print(F("BUTTON_COUNT="));
  Serial.println(BUTTON_COUNT);
  setupDisplays();
  sendDeviceReady();
}

void loop() {
  const unsigned long now = millis();

  for (uint8_t i = 0; i < BUTTON_COUNT; ++i) {
    updateButton(buttons[i], now);
  }
  for (uint8_t i = 0; i < CONTROL_BUTTON_COUNT; ++i) {
    updateControlButton(controls[i], now);
  }

  updatePotentiometer(now);
  updateSerialInput(now);
  renderDisplays(now);
}

/*
Test plan:
1. Press every macro key individually and verify the correct button pressed/released ID.
2. Hold one macro key and verify that only one pressed event is sent.
3. Press SELECT/BACK/MODE and verify control pressed/released JSON only.
4. Move A0 across ten menu regions and verify one page_changed event per region change.
5. Verify I2C scan diagnostics for 0x27 and 0x26.
6. Send display_frame, display_notification, and display_backlight JSON lines.
7. Verify LCD updates do not clear and only changed character positions are written.
*/
