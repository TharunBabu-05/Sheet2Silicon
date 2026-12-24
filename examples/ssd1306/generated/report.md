# SSD1306: generated

- Source: `regmap.json`

## Notes from the model

- A subset: the commands needed to initialise the panel and write the whole screen in horizontal addressing mode.
- Commands that carry a parameter inside the opcode are not listed: lower column start 0x00-0x0F, higher column start 0x10-0x1F, display start line 0x40-0x7F and page start 0xB0-0xB7.
- Scrolling commands (0x26, 0x27, 0x29, 0x2A, 0x2E, 0x2F, 0xA3) are not listed.

## Commands

| Opcode | Name | Arguments | Page |
| --- | --- | --- | --- |
| 0x20 | SET_MEMORY_ADDRESSING_MODE | mode | - |
| 0x21 | SET_COLUMN_ADDRESS | start, end | - |
| 0x22 | SET_PAGE_ADDRESS | start, end | - |
| 0x81 | SET_CONTRAST | contrast | - |
| 0x8D | CHARGE_PUMP | setting | - |
| 0xA0 | SET_SEGMENT_REMAP_NORMAL | - | - |
| 0xA1 | SET_SEGMENT_REMAP_FLIPPED | - | - |
| 0xA4 | DISPLAY_RESUME_RAM | - | - |
| 0xA5 | DISPLAY_ALL_ON | - | - |
| 0xA6 | SET_NORMAL_DISPLAY | - | - |
| 0xA7 | SET_INVERSE_DISPLAY | - | - |
| 0xA8 | SET_MULTIPLEX_RATIO | ratio | - |
| 0xAE | DISPLAY_OFF | - | - |
| 0xAF | DISPLAY_ON | - | - |
| 0xC0 | SET_COM_SCAN_NORMAL | - | - |
| 0xC8 | SET_COM_SCAN_REMAPPED | - | - |
| 0xD3 | SET_DISPLAY_OFFSET | offset | - |
| 0xD5 | SET_CLOCK_DIVIDE | setting | - |
| 0xD9 | SET_PRECHARGE_PERIOD | period | - |
| 0xDA | SET_COM_PINS_CONFIG | config | - |
| 0xDB | SET_VCOMH_DESELECT_LEVEL | level | - |
| 0xE3 | NOP | - | - |

## Files

- `regmap.json`
- `ssd1306.c`
- `ssd1306.h`
- `ssd1306_cmds.h`
- `report.md`
