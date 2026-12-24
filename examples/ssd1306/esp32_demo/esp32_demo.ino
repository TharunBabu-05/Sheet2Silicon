// Drives a 0.96" 128x64 I2C OLED (SSD1306) with the generated Sheet2Silicon driver.
//
// Before building, copy ssd1306.h, ssd1306.c and ssd1306_cmds.h from ../generated into
// this folder (next to oled_gfx.h). Wiring: SDA GPIO21, SCL GPIO22, VCC 3V3, GND GND.
// Check the pin labels on your module before powering it. Some boards swap VCC and GND.
#include <Wire.h>
#include <math.h>
#include <stdio.h>

#include "oled_gfx.h"
#include "ssd1306.h"

static const int SDA_PIN = 21;
static const int SCL_PIN = 22;

static int i2c_write(void *ctx, uint8_t addr7, const uint8_t *data, size_t len)
{
  TwoWire *wire = static_cast<TwoWire *>(ctx);
  wire->beginTransmission(addr7);
  wire->write(data, len);
  return wire->endTransmission(true) == 0 ? 0 : -1;
}

static ssd1306_dev_t oled = { SSD1306_I2C_ADDR_0, i2c_write, &Wire };
static gfx_t screen;

// Standard start-up for a 128x64 panel with the internal charge pump.
static bool oled_init()
{
  return ssd1306_cmd_display_off(&oled) == SSD1306_OK &&
         ssd1306_cmd_set_clock_divide(&oled, 0x80) == SSD1306_OK &&
         ssd1306_cmd_set_multiplex_ratio(&oled, 63) == SSD1306_OK &&
         ssd1306_cmd_set_display_offset(&oled, 0) == SSD1306_OK &&
         ssd1306_cmd_charge_pump(&oled, 0x14) == SSD1306_OK &&
         ssd1306_cmd_set_memory_addressing_mode(&oled, 0) == SSD1306_OK &&  // horizontal
         ssd1306_cmd_set_segment_remap_flipped(&oled) == SSD1306_OK &&
         ssd1306_cmd_set_com_scan_remapped(&oled) == SSD1306_OK &&
         ssd1306_cmd_set_com_pins_config(&oled, 0x12) == SSD1306_OK &&
         ssd1306_cmd_set_contrast(&oled, 0xCF) == SSD1306_OK &&
         ssd1306_cmd_set_precharge_period(&oled, 0xF1) == SSD1306_OK &&
         ssd1306_cmd_set_vcomh_deselect_level(&oled, 0x40) == SSD1306_OK &&
         ssd1306_cmd_display_resume_ram(&oled) == SSD1306_OK &&
         ssd1306_cmd_set_normal_display(&oled) == SSD1306_OK &&
         ssd1306_cmd_display_on(&oled) == SSD1306_OK;
}

// Send the whole framebuffer: window = full screen, then 1024 data bytes.
static bool oled_show()
{
  return ssd1306_cmd_set_column_address(&oled, 0, GFX_W - 1) == SSD1306_OK &&
         ssd1306_cmd_set_page_address(&oled, 0, GFX_H / 8 - 1) == SSD1306_OK &&
         ssd1306_write_data(&oled, screen.buf, sizeof screen.buf) == SSD1306_OK;
}

static void centered(int y, const char *text, int scale)
{
  gfx_text(&screen, (GFX_W - gfx_text_width(text, scale)) / 2, y, text, scale);
}

void setup()
{
  Serial.begin(115200);
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(400000);

  if (!oled_init()) {
    Serial.println("SSD1306 did not acknowledge. Check wiring and the 0x3C/0x3D address.");
    return;
  }
  Serial.println("SSD1306 ready");
}

void loop()
{
  static unsigned frame = 0;
  char line[16];

  gfx_clear(&screen);
  gfx_rect(&screen, 0, 0, GFX_W, GFX_H);
  centered(6, "Sheet2Silicon", 1);
  centered(18, "SSD1306", 2);

  // A sine wave that scrolls, so you can see the whole frame update.
  for (int x = 4; x < GFX_W - 4; x++) {
    const float angle = (x + frame * 3) * 0.12f;
    gfx_pixel(&screen, x, 43 + static_cast<int>(sinf(angle) * 7.0f), 1);
  }

  snprintf(line, sizeof line, "frame %u", frame);
  gfx_text(&screen, 6, 54, line, 1);

  if (!oled_show()) {
    Serial.println("write failed");
  }
  frame++;
  delay(30);
}
