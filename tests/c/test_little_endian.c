/* Runs the generated driver for tests/fixtures/little_endian.json: 16-bit register
 * addresses, little-endian data and 8/24/32-bit registers. Built by tests/test_render.py. */
#include <stdio.h>
#include <string.h>

#include "testdev.h"

typedef struct {
    uint8_t last_write[8];
    size_t last_write_len;
    uint8_t reply[4];
    uint8_t last_wdata[2];
} fake_bus_t;

static int fake_write(void *ctx, uint8_t addr7, const uint8_t *data, size_t len)
{
    fake_bus_t *bus = (fake_bus_t *)ctx;
    (void)addr7;
    memcpy(bus->last_write, data, len);
    bus->last_write_len = len;
    return 0;
}

static int fake_write_read(void *ctx, uint8_t addr7, const uint8_t *wdata, size_t wlen,
                           uint8_t *rdata, size_t rlen)
{
    fake_bus_t *bus = (fake_bus_t *)ctx;
    (void)addr7;
    if (wlen != 2u) {
        return 1;
    }
    memcpy(bus->last_wdata, wdata, 2u);
    memcpy(rdata, bus->reply, rlen);
    return 0;
}

static int failures;

#define CHECK(cond) do { if (!(cond)) { printf("FAIL line %d: %s\n", __LINE__, #cond); failures++; } } while (0)

int main(void)
{
    fake_bus_t bus;
    testdev_dev_t dev;
    testdev_reg_t value = 0;

    memset(&bus, 0, sizeof bus);
    dev.addr7 = TESTDEV_I2C_ADDR_0;
    dev.write = fake_write;
    dev.write_read = fake_write_read;
    dev.ctx = &bus;

    /* 24-bit register at 0x1234: address high byte first, data least significant byte first. */
    CHECK(testdev_write_reg(&dev, TESTDEV_REG_GAIN, 0xABCDEFu) == TESTDEV_OK);
    CHECK(bus.last_write_len == 5u);
    CHECK(bus.last_write[0] == 0x12u && bus.last_write[1] == 0x34u);
    CHECK(bus.last_write[2] == 0xEFu && bus.last_write[3] == 0xCDu && bus.last_write[4] == 0xABu);

    /* A value wider than the register is rejected. */
    CHECK(testdev_write_reg(&dev, TESTDEV_REG_GAIN, 0x1000000u) == TESTDEV_ERR_ARG);

    /* 32-bit read is assembled little-endian. */
    bus.reply[0] = 0x78u;
    bus.reply[1] = 0x56u;
    bus.reply[2] = 0x34u;
    bus.reply[3] = 0x12u;
    CHECK(testdev_read_reg(&dev, TESTDEV_REG_ID, &value) == TESTDEV_OK);
    CHECK(value == 0x12345678uL);
    CHECK(bus.last_wdata[0] == 0x00u && bus.last_wdata[1] == 0x10u);

    /* Write-only register cannot be read; 8-bit register write sends one data byte. */
    CHECK(testdev_read_reg(&dev, TESTDEV_REG_CMD, &value) == TESTDEV_ERR_ACCESS);
    CHECK(testdev_write_reg(&dev, TESTDEV_REG_CMD, TESTDEV_CMD_OP_SET(TESTDEV_CMD_OP_RESET)) == TESTDEV_OK);
    CHECK(bus.last_write_len == 3u && bus.last_write[2] == 0xA0u);

    if (failures == 0) {
        printf("ok\n");
    }
    return failures == 0 ? 0 : 1;
}
