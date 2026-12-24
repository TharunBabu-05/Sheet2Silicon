/* Minimal 128x64 monochrome framebuffer: pixels, rectangles and a 5x7 font.
 *
 * Header-only, plain C99, so the same code runs on the ESP32 and in the host test
 * (tests/c/test_oled_gfx.c). Layout matches the SSD1306 GDDRAM in horizontal
 * addressing mode: 8 pages of 128 bytes, bit 0 of each byte is the top pixel.
 *
 * Only the characters used by the demo are drawn; anything else is a hollow box.
 */
#ifndef OLED_GFX_H
#define OLED_GFX_H

#include <stdint.h>
#include <string.h>

#define GFX_W 128
#define GFX_H 64

typedef struct {
    uint8_t buf[GFX_W * GFX_H / 8];
} gfx_t;

/* 5x7 glyphs, one byte per row, bit 4 is the leftmost column. */
typedef struct {
    char c;
    uint8_t rows[7];
} gfx_glyph_t;

static const gfx_glyph_t GFX_FONT[] = {
    { ' ', { 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00 } },
    { '0', { 0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E } },
    { '1', { 0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E } },
    { '2', { 0x0E, 0x11, 0x01, 0x02, 0x04, 0x08, 0x1F } },
    { '3', { 0x1F, 0x02, 0x04, 0x02, 0x01, 0x11, 0x0E } },
    { '4', { 0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02 } },
    { '5', { 0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E } },
    { '6', { 0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E } },
    { '7', { 0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08 } },
    { '8', { 0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E } },
    { '9', { 0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C } },
    { 'D', { 0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E } },
    { 'S', { 0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E } },
    { 'a', { 0x00, 0x00, 0x0E, 0x01, 0x0F, 0x11, 0x0F } },
    { 'c', { 0x00, 0x00, 0x0E, 0x11, 0x10, 0x11, 0x0E } },
    { 'e', { 0x00, 0x00, 0x0E, 0x11, 0x1F, 0x10, 0x0F } },
    { 'f', { 0x06, 0x09, 0x08, 0x1C, 0x08, 0x08, 0x08 } },
    { 'h', { 0x10, 0x10, 0x16, 0x19, 0x11, 0x11, 0x11 } },
    { 'i', { 0x04, 0x00, 0x0C, 0x04, 0x04, 0x04, 0x0E } },
    { 'l', { 0x0C, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E } },
    { 'm', { 0x00, 0x00, 0x1A, 0x15, 0x15, 0x11, 0x11 } },
    { 'n', { 0x00, 0x00, 0x16, 0x19, 0x11, 0x11, 0x11 } },
    { 'o', { 0x00, 0x00, 0x0E, 0x11, 0x11, 0x11, 0x0E } },
    { 'r', { 0x00, 0x00, 0x16, 0x19, 0x10, 0x10, 0x10 } },
    { 't', { 0x08, 0x08, 0x1C, 0x08, 0x08, 0x09, 0x06 } },
    { 'x', { 0x00, 0x00, 0x11, 0x0A, 0x04, 0x0A, 0x11 } },
};

static const uint8_t GFX_BOX[7] = { 0x1F, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1F };

static inline void gfx_clear(gfx_t *g)
{
    memset(g->buf, 0, sizeof g->buf);
}

static inline void gfx_pixel(gfx_t *g, int x, int y, int on)
{
    if (x < 0 || x >= GFX_W || y < 0 || y >= GFX_H) {
        return;
    }
    if (on) {
        g->buf[(y >> 3) * GFX_W + x] |= (uint8_t)(1u << (y & 7));
    } else {
        g->buf[(y >> 3) * GFX_W + x] &= (uint8_t)~(1u << (y & 7));
    }
}

static inline int gfx_get(const gfx_t *g, int x, int y)
{
    if (x < 0 || x >= GFX_W || y < 0 || y >= GFX_H) {
        return 0;
    }
    return (g->buf[(y >> 3) * GFX_W + x] >> (y & 7)) & 1;
}

/* Outline of a w x h rectangle with its top-left corner at (x, y). */
static inline void gfx_rect(gfx_t *g, int x, int y, int w, int h)
{
    int i;

    for (i = 0; i < w; i++) {
        gfx_pixel(g, x + i, y, 1);
        gfx_pixel(g, x + i, y + h - 1, 1);
    }
    for (i = 0; i < h; i++) {
        gfx_pixel(g, x, y + i, 1);
        gfx_pixel(g, x + w - 1, y + i, 1);
    }
}

/* Width in pixels of s at the given integer scale (6 columns per character, 1 is blank spacing). */
static inline int gfx_text_width(const char *s, int scale)
{
    int n = (int)strlen(s);

    return n == 0 ? 0 : (6 * n - 1) * scale;
}

/* Draw s with its top-left corner at (x, y). Returns the x position after the text. */
static inline int gfx_text(gfx_t *g, int x, int y, const char *s, int scale)
{
    for (; *s != '\0'; s++) {
        const uint8_t *rows = GFX_BOX;
        unsigned i;
        int row, col, dx, dy;

        for (i = 0; i < sizeof GFX_FONT / sizeof GFX_FONT[0]; i++) {
            if (GFX_FONT[i].c == *s) {
                rows = GFX_FONT[i].rows;
                break;
            }
        }
        for (row = 0; row < 7; row++) {
            for (col = 0; col < 5; col++) {
                if ((rows[row] >> (4 - col)) & 1) {
                    for (dy = 0; dy < scale; dy++) {
                        for (dx = 0; dx < scale; dx++) {
                            gfx_pixel(g, x + col * scale + dx, y + row * scale + dy, 1);
                        }
                    }
                }
            }
        }
        x += 6 * scale;
    }
    return x;
}

#endif /* OLED_GFX_H */
