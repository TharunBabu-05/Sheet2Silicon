/* Runs the generated SSD1306 driver against an emulator of the chip's I2C protocol:
 * control byte 0x00 + one command with its arguments, or control byte 0x40 + display data
 * written to GDDRAM in horizontal addressing mode. Built by tests/test_render.py, also with
 * a small -DSSD1306_MAX_CHUNK to force many chunks. */
#include <stdio.h>
#include <string.h>

#include "ssd1306.h"

typedef struct {
    uint8_t gddram[8][128];
    unsigned col, page, col_start, col_end, page_start, page_end;
    unsigned mode;
    int display_on, charge_pump, inverse, mux;
    unsigned contrast;
    int bad;               /* transfers that do not follow the chip's protocol */
    size_t longest;        /* longest transfer seen, control byte included */
    unsigned transfers;
    uint8_t last_addr7;
    int fail;
} oled_t;

static int args_of(uint8_t op)
{
    switch (op) {
    case 0x81: case 0xA8: case 0xD3: case 0xD5: case 0xD9: case 0xDA: case 0xDB: case 0x8D: case 0x20:
        return 1;
    case 0x21: case 0x22:
        return 2;
    case 0xA0: case 0xA1: case 0xA4: case 0xA5: case 0xA6: case 0xA7: case 0xAE: case 0xAF:
    case 0xC0: case 0xC8: case 0xE3:
        return 0;
    default:
        return -1;
    }
}

static void run_command(oled_t *o, const uint8_t *p, size_t len)
{
    int n = args_of(p[0]);

    if (n < 0 || len != 1u + (size_t)n) {
        o->bad++;              /* unknown opcode, or the wrong number of argument bytes */
        return;
    }
    switch (p[0]) {
    case 0x20: o->mode = p[1]; break;
    case 0x21: o->col_start = p[1]; o->col_end = p[2]; o->col = p[1]; break;
    case 0x22: o->page_start = p[1]; o->page_end = p[2]; o->page = p[1]; break;
    case 0x81: o->contrast = p[1]; break;
    case 0x8D: o->charge_pump = p[1] == 0x14; break;
    case 0xA7: o->inverse = 1; break;
    case 0xA6: o->inverse = 0; break;
    case 0xA8: o->mux = p[1]; break;
    case 0xAE: o->display_on = 0; break;
    case 0xAF: o->display_on = 1; break;
    default: break;
    }
}

static int bus_write(void *ctx, uint8_t addr7, const uint8_t *data, size_t len)
{
    oled_t *o = (oled_t *)ctx;
    size_t i;

    if (o->fail) {
        return 1;
    }
    o->last_addr7 = addr7;
    o->transfers++;
    if (len > o->longest) {
        o->longest = len;
    }
    if (len < 2u) {
        o->bad++;
        return 0;
    }
    if (data[0] == 0x00) {
        run_command(o, data + 1, len - 1u);
    } else if (data[0] == 0x40) {
        for (i = 1; i < len; i++) {
            o->gddram[o->page][o->col] = data[i];
            if (++o->col > o->col_end) {
                o->col = o->col_start;
                if (++o->page > o->page_end) {
                    o->page = o->page_start;
                }
            }
        }
    } else {
        o->bad++;
    }
    return 0;
}

static int failures;

#define CHECK(cond) do { if (!(cond)) { printf("FAIL line %d: %s\n", __LINE__, #cond); failures++; } } while (0)
#define STEP(call) do { if ((call) != SSD1306_OK) { printf("FAIL line %d: %s\n", __LINE__, #call); failures++; } } while (0)

int main(void)
{
    static oled_t oled;
    ssd1306_dev_t dev;
    uint8_t pixels[1024];
    unsigned p, c, i;
    const uint8_t arg9[9] = { 0 };

    memset(&oled, 0, sizeof oled);
    dev.addr7 = SSD1306_I2C_ADDR_0;
    dev.write = bus_write;
    dev.ctx = &oled;

    /* Typical start-up for a 128x64 module with the internal charge pump. */
    STEP(ssd1306_cmd_display_off(&dev));
    STEP(ssd1306_cmd_set_clock_divide(&dev, 0x80));
    STEP(ssd1306_cmd_set_multiplex_ratio(&dev, 63));
    STEP(ssd1306_cmd_set_display_offset(&dev, 0));
    STEP(ssd1306_cmd_charge_pump(&dev, 0x14));
    STEP(ssd1306_cmd_set_memory_addressing_mode(&dev, 0));
    STEP(ssd1306_cmd_set_segment_remap_flipped(&dev));
    STEP(ssd1306_cmd_set_com_scan_remapped(&dev));
    STEP(ssd1306_cmd_set_com_pins_config(&dev, 0x12));
    STEP(ssd1306_cmd_set_contrast(&dev, 0xCF));
    STEP(ssd1306_cmd_set_precharge_period(&dev, 0xF1));
    STEP(ssd1306_cmd_set_vcomh_deselect_level(&dev, 0x40));
    STEP(ssd1306_cmd_display_resume_ram(&dev));
    STEP(ssd1306_cmd_set_normal_display(&dev));
    STEP(ssd1306_cmd_display_on(&dev));

    CHECK(oled.bad == 0);
    CHECK(oled.last_addr7 == 0x3Cu);
    CHECK(oled.display_on == 1 && oled.charge_pump == 1 && oled.mode == 0u);
    CHECK(oled.contrast == 0xCFu && oled.mux == 63);

    /* Whole screen: the data is split into chunks and lands in GDDRAM in order. */
    for (i = 0; i < sizeof pixels; i++) {
        pixels[i] = (uint8_t)(i * 7u + 3u);
    }
    STEP(ssd1306_cmd_set_column_address(&dev, 0, 127));
    STEP(ssd1306_cmd_set_page_address(&dev, 0, 7));
    oled.transfers = 0;
    oled.longest = 0;
    STEP(ssd1306_write_data(&dev, pixels, sizeof pixels));
    CHECK(oled.bad == 0);
    CHECK(oled.longest <= 1u + SSD1306_MAX_CHUNK);
    CHECK(oled.transfers == (1024u + SSD1306_MAX_CHUNK - 1u) / SSD1306_MAX_CHUNK);
    for (p = 0; p < 8; p++) {
        for (c = 0; c < 128; c++) {
            CHECK(oled.gddram[p][c] == pixels[p * 128u + c]);
        }
    }

    /* A small window wraps inside itself. */
    STEP(ssd1306_cmd_set_column_address(&dev, 10, 12));
    STEP(ssd1306_cmd_set_page_address(&dev, 2, 3));
    {
        const uint8_t six[6] = { 1, 2, 3, 4, 5, 6 };
        STEP(ssd1306_write_data(&dev, six, sizeof six));
    }
    CHECK(oled.gddram[2][10] == 1 && oled.gddram[2][12] == 3);
    CHECK(oled.gddram[3][10] == 4 && oled.gddram[3][12] == 6);
    CHECK(oled.gddram[2][13] == pixels[2 * 128 + 13]);  /* outside the window: untouched */
    CHECK(oled.bad == 0);

    /* Argument checks and bus errors. */
    CHECK(ssd1306_write_cmd(&dev, 0x81, arg9, 9) == SSD1306_ERR_ARG);
    CHECK(ssd1306_write_cmd(&dev, 0x81, NULL, 1) == SSD1306_ERR_ARG);
    CHECK(ssd1306_write_cmd(NULL, 0x81, NULL, 0) == SSD1306_ERR_ARG);
    CHECK(ssd1306_write_data(&dev, NULL, 4) == SSD1306_ERR_ARG);
    CHECK(ssd1306_write_data(&dev, NULL, 0) == SSD1306_OK);
    oled.fail = 1;
    CHECK(ssd1306_cmd_display_off(&dev) == SSD1306_ERR_BUS);
    CHECK(ssd1306_write_data(&dev, pixels, 40) == SSD1306_ERR_BUS);

    if (failures == 0) {
        printf("ok\n");
    }
    return failures == 0 ? 0 : 1;
}
