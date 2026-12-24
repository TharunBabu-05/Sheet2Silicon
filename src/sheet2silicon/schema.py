"""JSON schema that the model's register or command map must follow.

Most chips are controlled through registers. Display controllers such as the
SSD1306 are controlled through command bytes instead, so the same schema has an
optional-in-practice ``commands`` list. Both lists are required keys (a device
fills one and leaves the other empty), which keeps every property required.

The schema is sent to Amazon Bedrock as a structured-output format, so the
model can only answer with JSON of this shape. Every property is required and
every object sets ``additionalProperties`` to false. That keeps the schema
inside the structured-output limits of older Claude models as well (they cap
optional and union-typed properties), so ``BedrockModelId`` can be changed
without touching this file. Missing facts are encoded as "unknown" or 0
instead of null.
"""

import json

SCHEMA_NAME = "register_map"

ACCESS_VALUES = ["R", "W", "RW", "RC", "W1C", "other"]
BUS_VALUES = ["i2c", "spi", "i2c_spi", "other"]
BYTE_ORDER_VALUES = ["big", "little", "unknown"]

HEX_PATTERN = "^0x[0-9A-Fa-f]+$"
HEX_OR_UNKNOWN_PATTERN = "^(0x[0-9A-Fa-f]+|unknown)$"

_ACCESS = {
    "type": "string",
    "enum": ACCESS_VALUES,
    "description": "R read-only, W write-only, RW read/write, RC cleared on read, "
    "W1C write 1 to clear, other for anything else.",
}

_VALUE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["name", "value", "description"],
    "properties": {
        "name": {"type": "string", "description": "Short name for this setting, e.g. SPS_128."},
        "value": {"type": "string", "pattern": HEX_PATTERN, "description": "Raw field value in hex."},
        "description": {"type": "string"},
    },
}

_FIELD = {
    "type": "object",
    "additionalProperties": False,
    "required": ["name", "msb", "lsb", "access", "reset_value", "description", "values"],
    "properties": {
        "name": {"type": "string", "description": "Field name as printed in the datasheet."},
        "msb": {"type": "integer", "description": "Highest bit position of the field."},
        "lsb": {"type": "integer", "description": "Lowest bit position of the field."},
        "access": _ACCESS,
        "reset_value": {
            "type": "string",
            "pattern": HEX_OR_UNKNOWN_PATTERN,
            "description": "Field reset value in hex, right-aligned, or unknown.",
        },
        "description": {"type": "string"},
        "values": {
            "type": "array",
            "items": _VALUE,
            "description": "Named settings for this field. Empty for plain numeric fields.",
        },
    },
}

_REGISTER = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "name",
        "address",
        "width_bits",
        "access",
        "reset_value",
        "description",
        "source_page",
        "fields",
    ],
    "properties": {
        "name": {"type": "string"},
        "address": {"type": "string", "pattern": HEX_PATTERN},
        "width_bits": {
            "type": "integer",
            "description": "Bits transferred when the register is read or written.",
        },
        "access": _ACCESS,
        "reset_value": {"type": "string", "pattern": HEX_OR_UNKNOWN_PATTERN},
        "description": {"type": "string"},
        "source_page": {
            "type": "integer",
            "description": "Page number printed on the datasheet page, 0 if none is printed.",
        },
        "fields": {"type": "array", "items": _FIELD},
    },
}

_COMMAND_ARG = {
    "type": "object",
    "additionalProperties": False,
    "required": ["name", "description"],
    "properties": {
        "name": {"type": "string", "description": "Lower-case C-friendly name, e.g. contrast or start_column."},
        "description": {"type": "string"},
    },
}

_COMMAND = {
    "type": "object",
    "additionalProperties": False,
    "required": ["name", "opcode", "args", "description", "source_page"],
    "properties": {
        "name": {"type": "string", "description": "Command name, e.g. SET_CONTRAST."},
        "opcode": {"type": "string", "pattern": "^0x[0-9A-Fa-f]{1,2}$", "description": "Command byte in hex."},
        "args": {
            "type": "array",
            "items": _COMMAND_ARG,
            "description": "One entry per byte sent after the opcode. Empty if the command has none.",
        },
        "description": {"type": "string"},
        "source_page": {
            "type": "integer",
            "description": "Page number printed on the datasheet page, 0 if none is printed.",
        },
    },
}

_DEVICE = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "name",
        "manufacturer",
        "bus",
        "i2c_addresses",
        "register_address_bits",
        "byte_order",
        "control_byte_command",
        "control_byte_data",
    ],
    "properties": {
        "name": {"type": "string", "description": "Part number, e.g. ADS1115."},
        "manufacturer": {"type": "string"},
        "bus": {"type": "string", "enum": BUS_VALUES},
        "i2c_addresses": {
            "type": "array",
            "items": {"type": "string", "pattern": "^0x[0-9A-Fa-f]{1,2}$"},
            "description": "7-bit I2C addresses the device can use. Empty if not I2C.",
        },
        "register_address_bits": {
            "type": "integer",
            "description": "Size of the register address sent on the bus, usually 8 or 16.",
        },
        "byte_order": {
            "type": "string",
            "enum": BYTE_ORDER_VALUES,
            "description": "Byte order of multi-byte registers on the bus.",
        },
        "control_byte_command": {
            "type": "string",
            "pattern": HEX_OR_UNKNOWN_PATTERN,
            "description": "Command devices only: the I2C control byte that precedes a stream of "
            "command bytes. unknown for register devices.",
        },
        "control_byte_data": {
            "type": "string",
            "pattern": HEX_OR_UNKNOWN_PATTERN,
            "description": "Command devices only: the I2C control byte that precedes a stream of "
            "display data bytes. unknown for register devices.",
        },
    },
}

REGISTER_MAP_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["device", "registers", "commands", "uncertainties"],
    "properties": {
        "device": _DEVICE,
        "registers": {"type": "array", "items": _REGISTER, "description": "Empty for command devices."},
        "commands": {"type": "array", "items": _COMMAND, "description": "Empty for register devices."},
        "uncertainties": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Anything the pages leave unclear or that you had to infer.",
        },
    },
}


def schema_json() -> str:
    """Return the schema as the compact JSON string that Converse expects."""
    return json.dumps(REGISTER_MAP_SCHEMA, separators=(",", ":"))
