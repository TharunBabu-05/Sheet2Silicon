// Reads AIN0 of an ADS1115 with the generated driver (ESP32 Arduino core).
//
// Before building, copy ads1115.h, ads1115.c and ads1115_regs.h from
// ../generated into this folder. Wiring: SDA GPIO21, SCL GPIO22, ADDR to GND.
#include <Wire.h>

#include "ads1115.h"

static int i2c_write(void *ctx, uint8_t addr7, const uint8_t *data, size_t len)
{
  TwoWire *wire = static_cast<TwoWire *>(ctx);
  wire->beginTransmission(addr7);
  wire->write(data, len);
  return wire->endTransmission(true) == 0 ? 0 : -1;
}

static int i2c_write_read(void *ctx, uint8_t addr7, const uint8_t *wdata, size_t wlen,
                          uint8_t *rdata, size_t rlen)
{
  TwoWire *wire = static_cast<TwoWire *>(ctx);
  wire->beginTransmission(addr7);
  wire->write(wdata, wlen);
  if (wire->endTransmission(false) != 0) {  // keep the bus for a repeated START
    return -1;
  }
  if (wire->requestFrom(addr7, rlen, true) != rlen) {
    return -1;
  }
  for (size_t i = 0; i < rlen; i++) {
    rdata[i] = static_cast<uint8_t>(wire->read());
  }
  return 0;
}

static ads1115_dev_t adc = { ADS1115_I2C_ADDR_0, i2c_write, i2c_write_read, &Wire };

void setup()
{
  Serial.begin(115200);
  Wire.begin();
}

void loop()
{
  // Single-shot conversion of AIN0 against GND, +/-4.096 V range, 128 samples/s.
  const uint16_t config = static_cast<uint16_t>(
      ADS1115_CONFIG_OS_SET(ADS1115_CONFIG_OS_START_OR_IDLE) |
      ADS1115_CONFIG_MUX_SET(ADS1115_CONFIG_MUX_AIN0_GND) |
      ADS1115_CONFIG_PGA_SET(ADS1115_CONFIG_PGA_FSR_4_096V) |
      ADS1115_CONFIG_MODE_SET(ADS1115_CONFIG_MODE_SINGLE_SHOT) |
      ADS1115_CONFIG_DR_SET(ADS1115_CONFIG_DR_SPS_128) |
      ADS1115_CONFIG_COMP_QUE_SET(ADS1115_CONFIG_COMP_QUE_DISABLE));

  if (ads1115_write_reg(&adc, ADS1115_REG_CONFIG, config) != ADS1115_OK) {
    Serial.println("ADS1115 did not acknowledge");
    delay(1000);
    return;
  }

  // OS reads back 1 once the conversion is done (about 8 ms at 128 SPS).
  ads1115_reg_t status = 0;
  int tries = 0;
  do {
    delay(2);
    if (ads1115_read_reg(&adc, ADS1115_REG_CONFIG, &status) != ADS1115_OK || ++tries > 50) {
      Serial.println("conversion did not finish");
      return;
    }
  } while (ADS1115_CONFIG_OS_GET(status) != ADS1115_CONFIG_OS_START_OR_IDLE);

  ads1115_reg_t raw = 0;
  if (ads1115_read_reg(&adc, ADS1115_REG_CONVERSION, &raw) == ADS1115_OK) {
    const float volts = static_cast<int16_t>(raw) * 4.096f / 32768.0f;
    Serial.printf("AIN0 = %.4f V (raw 0x%04X)\n", volts, static_cast<unsigned>(raw));
  }
  delay(500);
}
