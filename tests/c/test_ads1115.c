/* Runs the generated ADS1115 driver against a fake I2C bus. Built by tests/test_render.py. */
#include <stdio.h>
#include <string.h>

#include "ads1115.h"

typedef struct {
    uint8_t regs[4][2];       /* register contents, MSB first as on the wire */
    uint8_t last_write[8];
    size_t last_write_len;
    uint8_t last_addr7;
    int fail;
} fake_bus_t;

static int fake_write(void *ctx, uint8_t addr7, const uint8_t *data, size_t len)
{
    fake_bus_t *bus = (fake_bus_t *)ctx;
    if (bus->fail) {
        return 1;
    }
    bus->last_addr7 = addr7;
    memcpy(bus->last_write, data, len);
    bus->last_write_len = len;
    if (len == 3u && data[0] < 4u) {
        bus->regs[data[0]][0] = data[1];
        bus->regs[data[0]][1] = data[2];
    }
    return 0;
}

static int fake_write_read(void *ctx, uint8_t addr7, const uint8_t *wdata, size_t wlen,
                           uint8_t *rdata, size_t rlen)
{
    fake_bus_t *bus = (fake_bus_t *)ctx;
    if (bus->fail || wlen != 1u || rlen != 2u || wdata[0] >= 4u) {
        return 1;
    }
    bus->last_addr7 = addr7;
    rdata[0] = bus->regs[wdata[0]][0];
    rdata[1] = bus->regs[wdata[0]][1];
    return 0;
}

static int failures;

#define CHECK(cond) do { if (!(cond)) { printf("FAIL line %d: %s\n", __LINE__, #cond); failures++; } } while (0)

int main(void)
{
    fake_bus_t bus;
    ads1115_dev_t dev;
    ads1115_reg_t value = 0;
    uint16_t config;

    memset(&bus, 0, sizeof bus);
    dev.addr7 = ADS1115_I2C_ADDR_0;
    dev.write = fake_write;
    dev.write_read = fake_write_read;
    dev.ctx = &bus;

    /* Writes go out as pointer byte, then MSB, then LSB. */
    CHECK(ads1115_write_reg(&dev, ADS1115_REG_CONFIG, ADS1115_REG_CONFIG_RESET) == ADS1115_OK);
    CHECK(bus.last_addr7 == 0x48u);
    CHECK(bus.last_write_len == 3u);
    CHECK(bus.last_write[0] == 0x01u && bus.last_write[1] == 0x85u && bus.last_write[2] == 0x83u);

    /* Reads are assembled MSB first. */
    bus.regs[0][0] = 0x12u;
    bus.regs[0][1] = 0x34u;
    CHECK(ads1115_read_reg(&dev, ADS1115_REG_CONVERSION, &value) == ADS1115_OK);
    CHECK(value == 0x1234u);

    /* Field macros reproduce the documented reset value. */
    config = (uint16_t)(ADS1115_CONFIG_OS_SET(ADS1115_CONFIG_OS_START_OR_IDLE)
                      | ADS1115_CONFIG_MUX_SET(ADS1115_CONFIG_MUX_AIN0_AIN1)
                      | ADS1115_CONFIG_PGA_SET(ADS1115_CONFIG_PGA_FSR_2_048V)
                      | ADS1115_CONFIG_MODE_SET(ADS1115_CONFIG_MODE_SINGLE_SHOT)
                      | ADS1115_CONFIG_DR_SET(ADS1115_CONFIG_DR_SPS_128)
                      | ADS1115_CONFIG_COMP_QUE_SET(ADS1115_CONFIG_COMP_QUE_DISABLE));
    CHECK(config == ADS1115_REG_CONFIG_RESET);
    CHECK(ADS1115_CONFIG_PGA_GET(config) == ADS1115_CONFIG_PGA_FSR_2_048V);
    CHECK(ADS1115_CONFIG_DR_GET(0xFFFFu) == 0x7u);

    /* Read-modify-write changes only the masked bits: switch to AIN0 vs GND. */
    CHECK(ads1115_update_reg(&dev, ADS1115_REG_CONFIG, ADS1115_CONFIG_MUX_MSK,
                             (ads1115_reg_t)ADS1115_CONFIG_MUX_SET(ADS1115_CONFIG_MUX_AIN0_GND)) == ADS1115_OK);
    CHECK(ads1115_read_reg(&dev, ADS1115_REG_CONFIG, &value) == ADS1115_OK);
    CHECK(value == 0xC583u);

    /* Access rules and argument checks. */
    CHECK(ads1115_write_reg(&dev, ADS1115_REG_CONVERSION, 0u) == ADS1115_ERR_ACCESS);
    CHECK(ads1115_read_reg(&dev, 0x7u, &value) == ADS1115_ERR_ARG);
    CHECK(ads1115_read_reg(NULL, ADS1115_REG_CONFIG, &value) == ADS1115_ERR_ARG);
    CHECK(ads1115_read_reg(&dev, ADS1115_REG_CONFIG, NULL) == ADS1115_ERR_ARG);

    /* Bus errors are reported, not hidden. */
    bus.fail = 1;
    CHECK(ads1115_read_reg(&dev, ADS1115_REG_CONFIG, &value) == ADS1115_ERR_BUS);
    CHECK(ads1115_write_reg(&dev, ADS1115_REG_CONFIG, 0u) == ADS1115_ERR_BUS);

    if (failures == 0) {
        printf("ok\n");
    }
    return failures == 0 ? 0 : 1;
}
