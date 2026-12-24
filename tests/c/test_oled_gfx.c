/* Host test for the demo's text rendering: prints and checks the pixels of real strings. */
#include <stdio.h>
#include <string.h>

#include "../../examples/ssd1306/esp32_demo/oled_gfx.h"

static int failures;

#define CHECK(cond) do { if (!(cond)) { printf("FAIL line %d: %s\n", __LINE__, #cond); failures++; } } while (0)

static void ascii(const gfx_t *g, int x0, int y0, int w, int h, char *out)
{
    int x, y;

    for (y = 0; y < h; y++) {
        for (x = 0; x < w; x++) {
            *out++ = gfx_get(g, x0 + x, y0 + y) ? '#' : '.';
        }
        *out++ = '\n';
    }
    *out = '\0';
}

int main(void)
{
    static gfx_t g;
    static char art[4096];
    int end;

    gfx_clear(&g);
    end = gfx_text(&g, 0, 0, "Sheet2Silicon", 1);
    CHECK(end == 13 * 6);
    CHECK(gfx_text_width("Sheet2Silicon", 1) == 13 * 6 - 1);
    CHECK(gfx_text_width("", 3) == 0);
    ascii(&g, 0, 0, 78, 7, art);
    printf("%s", art);  /* shown by pytest -s */

    /* Spot checks on the first glyph, S, and on the spacing. */
    CHECK(gfx_get(&g, 1, 0) == 1);      /* top row of S: .#### */
    CHECK(gfx_get(&g, 0, 0) == 0);
    CHECK(gfx_get(&g, 0, 1) == 1);      /* S left stroke */
    CHECK(gfx_get(&g, 5, 3) == 0);      /* gap column between characters */
    CHECK(gfx_get(&g, 80, 3) == 0);     /* nothing drawn past the text */

    /* Scaling doubles every pixel. */
    gfx_clear(&g);
    gfx_text(&g, 10, 20, "S", 2);
    CHECK(gfx_get(&g, 12, 20) == 1 && gfx_get(&g, 13, 21) == 1);
    CHECK(gfx_get(&g, 10, 20) == 0 && gfx_get(&g, 11, 21) == 0);

    /* Unknown characters draw a box, and drawing outside the screen is ignored. */
    gfx_clear(&g);
    gfx_text(&g, 124, 60, "?", 1);
    gfx_pixel(&g, -1, 0, 1);
    gfx_pixel(&g, 0, 64, 1);
    CHECK(gfx_get(&g, 124, 60) == 1);

    /* Pixel layout matches GDDRAM: bit 0 of each byte is the top pixel of its page. */
    gfx_clear(&g);
    gfx_pixel(&g, 5, 0, 1);
    gfx_pixel(&g, 5, 9, 1);
    CHECK(g.buf[5] == 0x01);
    CHECK(g.buf[128 + 5] == 0x02);
    gfx_pixel(&g, 5, 0, 0);
    CHECK(g.buf[5] == 0x00);

    /* Every printable character used by the demo is in the font. */
    {
        const char *used = "Sheet2Silicon SSD1306 128x64 frame 0123456789";
        const char *p;
        unsigned i;

        for (p = used; *p; p++) {
            int found = 0;

            for (i = 0; i < sizeof GFX_FONT / sizeof GFX_FONT[0]; i++) {
                found |= GFX_FONT[i].c == *p;
            }
            CHECK(found);
        }
    }

    if (failures == 0) {
        printf("ok\n");
    }
    return failures == 0 ? 0 : 1;
}
