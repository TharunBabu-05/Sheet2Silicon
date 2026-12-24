# ADS1115: generated

- Source: `regmap.json`

## Registers

| Address | Name | Bits | Access | Reset | Fields | Page |
| --- | --- | --- | --- | --- | --- | --- |
| 0x00 | CONVERSION | 16 | R | 0x0000 | D | - |
| 0x01 | CONFIG | 16 | RW | 0x8583 | OS, MUX, PGA, MODE, DR, COMP_MODE, COMP_POL, COMP_LAT, COMP_QUE | - |
| 0x02 | LO_THRESH | 16 | RW | 0x8000 | LO_THRESH | - |
| 0x03 | HI_THRESH | 16 | RW | 0x7FFF | HI_THRESH | - |

## Files

- `ads1115.c`
- `ads1115.h`
- `ads1115_regs.h`
- `regmap.json`
- `report.md`
