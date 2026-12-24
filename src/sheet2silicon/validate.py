"""Deterministic checks on a register map before any code is generated.

Structured outputs guarantee the shape of the model's JSON, not the facts in
it. These rules catch the mistakes that would turn into wrong C code: fields
that overlap or fall outside the register, values wider than their field,
reset values that contradict each other, and names that would produce
duplicate macros. Hand-edited JSON goes through the same checks.

Errors block code generation. Warnings are listed in the report for review.
"""

import re
from dataclasses import dataclass, field

from .schema import ACCESS_VALUES, BUS_VALUES, BYTE_ORDER_VALUES

# Argument names become C parameter names, so they must not be keywords or the driver's own names.
C_KEYWORDS = {
    "auto", "break", "case", "char", "const", "continue", "default", "do", "double", "else", "enum",
    "extern", "float", "for", "goto", "if", "inline", "int", "long", "register", "restrict", "return",
    "short", "signed", "sizeof", "static", "struct", "switch", "typedef", "union", "unsigned", "void",
    "volatile", "while", "dev", "args", "buf", "rc", "n",
}

READABLE = {"R", "RW", "RC", "W1C", "other"}
WRITABLE = {"W", "RW", "W1C", "other"}

# Field macros end in these words, so a field value with the same name would clash.
MACRO_SUFFIXES = {"POS", "MSK", "GET", "SET"}

_HEX = re.compile(r"0[xX][0-9A-Fa-f]+")
_INVALID = object()


def c_ident(text: str) -> str:
    """Upper-case C identifier fragment: "Lo_thresh" -> "LO_THRESH", "±0.256 V" -> "0_256_V"."""
    return re.sub(r"[^0-9A-Za-z]+", "_", text).strip("_").upper()


def bit_ranges(mask: int) -> str:
    """Describe the set bits of a mask, highest first: 0b11110010 -> "7:4, 1"."""
    ranges = []
    bit = mask.bit_length() - 1
    while bit >= 0:
        if mask >> bit & 1:
            top = bit
            while bit - 1 >= 0 and mask >> (bit - 1) & 1:
                bit -= 1
            ranges.append(str(top) if top == bit else f"{top}:{bit}")
        bit -= 1
    return ", ".join(ranges)


@dataclass
class EnumValue:
    name: str
    ident: str
    value: int
    description: str


@dataclass
class Field:
    name: str
    ident: str
    msb: int
    lsb: int
    access: str
    reset: int | None
    description: str
    values: list[EnumValue]

    @property
    def width(self) -> int:
        return self.msb - self.lsb + 1

    @property
    def mask(self) -> int:
        return ((1 << self.width) - 1) << self.lsb

    @property
    def reserved(self) -> bool:
        return self.ident.startswith("RESERVED") or self.ident == "RSVD"


@dataclass
class Register:
    name: str
    ident: str
    address: int
    width_bits: int
    access: str
    reset: int | None
    description: str
    source_page: int
    fields: list[Field]

    @property
    def size_bytes(self) -> int:
        return (self.width_bits + 7) // 8


@dataclass
class Device:
    name: str
    manufacturer: str
    bus: str
    i2c_addresses: list[int]
    register_address_bits: int
    byte_order: str
    control_command: int | None = None
    control_data: int | None = None


@dataclass
class CommandArg:
    name: str
    ident: str
    description: str


@dataclass
class Command:
    name: str
    ident: str
    opcode: int
    args: list[CommandArg]
    description: str
    source_page: int


@dataclass
class RegisterMap:
    device: Device
    registers: list[Register]
    uncertainties: list[str]
    commands: list[Command] = field(default_factory=list)

    @property
    def is_command_device(self) -> bool:
        return bool(self.commands) and not self.registers


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


class _Checker:
    def __init__(self) -> None:
        self.report = Report()

    def error(self, where: str, message: str) -> None:
        self.report.errors.append(f"{where}: {message}")

    def warn(self, where: str, message: str) -> None:
        self.report.warnings.append(f"{where}: {message}")

    # Basic types -----------------------------------------------------------

    def string(self, obj: dict, key: str, where: str, *, required: bool = True) -> str:
        value = obj.get(key)
        if isinstance(value, str):
            return value.strip()
        if value is not None or required:
            self.error(f"{where}.{key}", "expected a string")
        return ""

    def integer(self, obj: dict, key: str, where: str) -> int | None:
        value = obj.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        self.error(f"{where}.{key}", f"expected an integer, got {value!r}")
        return None

    def hex_value(self, value, where: str, *, allow_unknown: bool = False):
        # Models without structured outputs sometimes write null for "not stated".
        if allow_unknown and (value is None or (isinstance(value, str) and value.strip().lower() == "unknown")):
            return None
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
        if isinstance(value, str) and _HEX.fullmatch(value.strip()):
            return int(value.strip(), 16)
        self.error(where, f"expected a hex string like 0x1F, got {value!r}")
        return _INVALID

    def access(self, value, where: str) -> str | None:
        if value in ACCESS_VALUES:
            if value == "other":
                self.warn(where, "access type 'other'; the driver allows both reads and writes")
            return value
        self.error(where, f"expected one of {', '.join(ACCESS_VALUES)}, got {value!r}")
        return None

    # Device ----------------------------------------------------------------

    def device(self, raw) -> Device | None:
        if not isinstance(raw, dict):
            self.error("device", "missing or not an object")
            return None

        name = self.string(raw, "name", "device")
        if not c_ident(name):
            self.error("device.name", "needs at least one letter or digit")
        manufacturer = self.string(raw, "manufacturer", "device", required=False)

        bus = raw.get("bus")
        if bus not in BUS_VALUES:
            self.error("device.bus", f"expected one of {', '.join(BUS_VALUES)}, got {bus!r}")
            bus = "other"

        addresses: list[int] = []
        raw_addresses = raw.get("i2c_addresses", [])
        if not isinstance(raw_addresses, list):
            self.error("device.i2c_addresses", "expected a list")
            raw_addresses = []
        for i, item in enumerate(raw_addresses):
            where = f"device.i2c_addresses[{i}]"
            value = self.hex_value(item, where)
            if value is _INVALID:
                continue
            if value > 0x7F:
                self.error(where, f"0x{value:X} is not a 7-bit I2C address")
            elif value in addresses:
                self.warn(where, f"0x{value:02X} is listed twice")
            else:
                addresses.append(value)
        if bus in ("i2c", "i2c_spi") and not addresses:
            self.warn("device.i2c_addresses", "no I2C address found; set addr7 in the driver yourself")

        address_bits = self.integer(raw, "register_address_bits", "device")
        if address_bits is not None and address_bits not in (8, 16):
            self.error("device.register_address_bits", f"{address_bits} is not supported; use 8 or 16")
            address_bits = None

        byte_order = raw.get("byte_order", "unknown")
        if byte_order not in BYTE_ORDER_VALUES:
            self.error("device.byte_order", f"expected one of {', '.join(BYTE_ORDER_VALUES)}, got {byte_order!r}")
            byte_order = "unknown"

        control: dict[str, int | None] = {}
        for key in ("control_byte_command", "control_byte_data"):
            value = self.hex_value(raw.get(key), f"device.{key}", allow_unknown=True)
            if value is _INVALID:
                value = None
            elif value is not None and value > 0xFF:
                self.error(f"device.{key}", f"0x{value:X} does not fit in one byte")
                value = None
            control[key] = value

        if not c_ident(name) or address_bits is None:
            return None
        return Device(name, manufacturer, bus, addresses, address_bits, byte_order,
                      control["control_byte_command"], control["control_byte_data"])

    # Commands --------------------------------------------------------------

    MAX_ARGS = 8

    def commands(self, raw) -> list[Command]:
        if not isinstance(raw, list):
            self.error("commands", "expected a list")
            return []
        out: list[Command] = []
        by_ident: dict[str, str] = {}
        by_opcode: dict[int, str] = {}
        for i, item in enumerate(raw):
            cmd = self.command(item, f"commands[{i}]")
            if cmd is None:
                continue
            if cmd.ident in by_ident:
                self.error(cmd.name, f"command name is used twice (also {by_ident[cmd.ident]})")
            by_ident.setdefault(cmd.ident, cmd.name)
            if cmd.opcode in by_opcode:
                self.error(cmd.name, f"opcode 0x{cmd.opcode:02X} is also used by {by_opcode[cmd.opcode]}")
            by_opcode.setdefault(cmd.opcode, cmd.name)
            out.append(cmd)
        out.sort(key=lambda c: c.opcode)
        return out

    def command(self, raw, where: str) -> Command | None:
        if not isinstance(raw, dict):
            self.error(where, "expected an object")
            return None
        name = self.string(raw, "name", where)
        ident = c_ident(name)
        if not ident:
            self.error(f"{where}.name", "needs at least one letter or digit")
            return None
        where = name

        opcode = self.hex_value(raw.get("opcode"), f"{where}.opcode")
        description = self.string(raw, "description", where, required=False)
        page = raw.get("source_page", 0)
        if isinstance(page, bool) or not isinstance(page, int) or page < 0:
            self.warn(f"{where}.source_page", f"ignored invalid page {page!r}")
            page = 0
        if opcode is _INVALID:
            return None
        if opcode > 0xFF:
            self.error(f"{where}.opcode", f"0x{opcode:X} does not fit in one byte")
            return None

        raw_args = raw.get("args", [])
        if not isinstance(raw_args, list):
            self.error(f"{where}.args", "expected a list")
            raw_args = []
        if len(raw_args) > self.MAX_ARGS:
            self.error(f"{where}.args", f"{len(raw_args)} arguments; the driver supports up to {self.MAX_ARGS}")
            raw_args = raw_args[: self.MAX_ARGS]

        args: list[CommandArg] = []
        used: set[str] = set()
        for j, arg in enumerate(raw_args):
            if not isinstance(arg, dict):
                self.error(f"{where}.args[{j}]", "expected an object")
                continue
            arg_name = self.string(arg, "name", f"{where}.args[{j}]", required=False)
            arg_ident = c_ident(arg_name).lower() or f"arg{j + 1}"
            if arg_ident[0].isdigit():
                arg_ident = f"a_{arg_ident}"
            while arg_ident in C_KEYWORDS or arg_ident in used:
                arg_ident += "_"
            used.add(arg_ident)
            args.append(CommandArg(arg_name or f"arg{j + 1}", arg_ident,
                                   self.string(arg, "description", f"{where}.args[{j}]", required=False)))
        return Command(name, ident, opcode, args, description, page)

    # Registers -------------------------------------------------------------

    def registers(self, raw, device: Device) -> list[Register] | None:
        if not isinstance(raw, list):
            self.error("registers", "expected a list")
            return None

        out: list[Register] = []
        by_ident: dict[str, str] = {}
        by_address: dict[int, str] = {}
        for i, item in enumerate(raw):
            reg = self.register(item, f"registers[{i}]", device)
            if reg is None:
                continue
            if reg.ident in by_ident:
                self.error(reg.name, f"register name is used twice (also {by_ident[reg.ident]})")
            by_ident.setdefault(reg.ident, reg.name)
            if reg.address in by_address:
                self.error(reg.name, f"address 0x{reg.address:02X} is also used by {by_address[reg.address]}")
            by_address.setdefault(reg.address, reg.name)
            out.append(reg)
        out.sort(key=lambda r: r.address)
        return out

    def register(self, raw, where: str, device: Device) -> Register | None:
        if not isinstance(raw, dict):
            self.error(where, "expected an object")
            return None
        name = self.string(raw, "name", where)
        ident = c_ident(name)
        if not ident:
            self.error(f"{where}.name", "needs at least one letter or digit")
            return None
        where = name

        address = self.hex_value(raw.get("address"), f"{where}.address")
        width = self.integer(raw, "width_bits", where)
        access = self.access(raw.get("access"), f"{where}.access")
        reset = self.hex_value(raw.get("reset_value", "unknown"), f"{where}.reset_value", allow_unknown=True)
        description = self.string(raw, "description", where, required=False)
        page = raw.get("source_page", 0)
        if isinstance(page, bool) or not isinstance(page, int) or page < 0:
            self.warn(f"{where}.source_page", f"ignored invalid page {page!r}")
            page = 0
        if address is _INVALID or width is None or access is None or reset is _INVALID:
            return None

        if address >> device.register_address_bits:
            self.error(f"{where}.address", f"0x{address:X} does not fit in {device.register_address_bits}-bit register addresses")
            return None
        if not 1 <= width <= 32:
            self.error(f"{where}.width_bits", f"{width} bits is not supported (1 to 32)")
            return None
        if width % 8:
            self.warn(f"{where}.width_bits", f"{width} bits is not a whole number of bytes; the driver transfers {(width + 7) // 8} bytes")
        if reset is not None and reset >> width:
            self.error(f"{where}.reset_value", f"0x{reset:X} does not fit in {width} bits")
            reset = None

        fields = self.fields(raw.get("fields", []), where, width)
        reg = Register(name, ident, address, width, access, reset, description, page, fields)
        self.layout(reg)
        return reg

    # Fields ----------------------------------------------------------------

    def fields(self, raw, reg_name: str, width: int) -> list[Field]:
        if not isinstance(raw, list):
            self.error(f"{reg_name}.fields", "expected a list")
            return []

        out: list[Field] = []
        names: set[str] = set()
        for i, item in enumerate(raw):
            fld = self.field(item, reg_name, i, width)
            if fld is None:
                continue
            where = f"{reg_name}.{fld.name}"
            for other in out:
                if other.mask & fld.mask:
                    self.error(where, f"bits {fld.msb}:{fld.lsb} overlap {other.name} ({other.msb}:{other.lsb})")
            if not fld.reserved:
                if fld.ident in names:
                    self.error(where, "field name is used twice in this register")
                names.add(fld.ident)
            out.append(fld)
        out.sort(key=lambda f: f.msb, reverse=True)
        return out

    def field(self, raw, reg_name: str, index: int, width: int) -> Field | None:
        where = f"{reg_name}.fields[{index}]"
        if not isinstance(raw, dict):
            self.error(where, "expected an object")
            return None
        name = self.string(raw, "name", where)
        ident = c_ident(name)
        if not ident:
            self.error(f"{where}.name", "needs at least one letter or digit")
            return None
        where = f"{reg_name}.{name}"

        msb = self.integer(raw, "msb", where)
        lsb = self.integer(raw, "lsb", where)
        access = self.access(raw.get("access"), f"{where}.access")
        reset = self.hex_value(raw.get("reset_value", "unknown"), f"{where}.reset_value", allow_unknown=True)
        description = self.string(raw, "description", where, required=False)
        if msb is None or lsb is None or access is None or reset is _INVALID:
            return None

        if lsb < 0 or msb < lsb:
            self.error(where, f"bit range {msb}:{lsb} is invalid (msb must be >= lsb >= 0)")
            return None
        if msb >= width:
            self.error(where, f"bit {msb} is outside a {width}-bit register")
            return None
        field_width = msb - lsb + 1
        if reset is not None and reset >> field_width:
            self.error(f"{where}.reset_value", f"0x{reset:X} does not fit in {field_width} bits")
            reset = None

        values = self.values(raw.get("values", []), where, field_width)
        return Field(name, ident, msb, lsb, access, reset, description, values)

    def values(self, raw, where: str, field_width: int) -> list[EnumValue]:
        if not isinstance(raw, list):
            self.error(f"{where}.values", "expected a list")
            return []

        out: list[EnumValue] = []
        idents: set[str] = set()
        names_by_value: dict[int, str] = {}
        for i, item in enumerate(raw):
            item_where = f"{where}.values[{i}]"
            if not isinstance(item, dict):
                self.error(item_where, "expected an object")
                continue
            name = self.string(item, "name", item_where)
            ident = c_ident(name)
            if not ident:
                self.error(f"{item_where}.name", "needs at least one letter or digit")
                continue
            value = self.hex_value(item.get("value"), f"{item_where}.value")
            if value is _INVALID:
                continue
            if value >> field_width:
                self.error(f"{where}.{name}", f"value 0x{value:X} does not fit in the {field_width}-bit field")
                continue

            if ident in MACRO_SUFFIXES:
                self.warn(f"{where}.{name}", f"renamed to {ident}_V so it does not clash with the field's _{ident} macro")
                ident = f"{ident}_V"
            if ident in idents:
                new = f"{ident}_{value:X}"
                while new in idents:
                    new += "_"
                self.warn(f"{where}.{name}", f"name repeats; using {new} for value 0x{value:X}")
                ident = new
            if value in names_by_value:
                self.warn(f"{where}.{name}", f"value 0x{value:X} is also named {names_by_value[value]}")
            idents.add(ident)
            names_by_value.setdefault(value, name)
            out.append(EnumValue(name, ident, value, self.string(item, "description", item_where, required=False)))
        return out

    # Register layout -------------------------------------------------------

    def layout(self, reg: Register) -> None:
        if not reg.fields:
            return
        full = (1 << reg.width_bits) - 1
        covered = 0
        for fld in reg.fields:
            covered |= fld.mask
        if covered != full:
            missing = full & ~covered
            what = f"bit {bit_ranges(missing)} is" if missing & (missing - 1) == 0 else f"bits {bit_ranges(missing)} are"
            self.warn(reg.name, f"{what} not described by any field")

        if reg.reset is not None:
            for fld in reg.fields:
                implied = (reg.reset & fld.mask) >> fld.lsb
                if fld.reset is not None and fld.reset != implied:
                    self.error(
                        f"{reg.name}.{fld.name}",
                        f"field reset 0x{fld.reset:X} disagrees with register reset 0x{reg.reset:X}, "
                        f"which gives 0x{implied:X} for bits {fld.msb}:{fld.lsb}",
                    )
        elif covered == full and all(fld.reset is not None for fld in reg.fields):
            reg.reset = sum(fld.reset << fld.lsb for fld in reg.fields)
            self.warn(reg.name, f"register reset not stated; composed 0x{reg.reset:X} from the field resets")


def validate(raw) -> tuple[RegisterMap | None, Report]:
    """Check a register map dict. The map is None only when its structure is unusable."""
    checker = _Checker()
    if not isinstance(raw, dict):
        checker.error("$", "expected a JSON object")
        return None, checker.report

    device = checker.device(raw.get("device"))
    if device is None:
        return None, checker.report
    registers = checker.registers(raw.get("registers", []), device)
    if registers is None:
        return None, checker.report
    commands = checker.commands(raw.get("commands", []))
    if not registers and not commands:
        checker.error("$", "the map has no registers and no commands")
        return None, checker.report
    if registers and commands:
        checker.error("$", "a device with both registers and commands is not supported yet; "
                           "list only one kind")
    if commands and device.bus in ("i2c", "i2c_spi"):
        if device.control_command is None:
            device.control_command = 0x00
            checker.warn("device.control_byte_command", "not stated; assuming 0x00 (Co=0, D/C#=0)")
        if device.control_data is None:
            device.control_data = 0x40
            checker.warn("device.control_byte_data", "not stated; assuming 0x40 (Co=0, D/C#=1)")

    if device.byte_order == "unknown":
        if any(reg.width_bits > 8 for reg in registers):
            checker.warn("device.byte_order", "not stated; assuming big-endian (most significant byte first)")
        device.byte_order = "big"

    raw_notes = raw.get("uncertainties", [])
    if not isinstance(raw_notes, list):
        checker.warn("uncertainties", "expected a list of strings; ignored")
        raw_notes = []
    notes = [note.strip() for note in raw_notes if isinstance(note, str) and note.strip()]
    return RegisterMap(device, registers, notes, commands), checker.report


def to_json(reg_map: RegisterMap) -> dict:
    """Write a checked map back in the schema's format, with normalized hex."""
    dev = reg_map.device
    address_digits = dev.register_address_bits // 4

    def reset_text(value: int | None, bits: int) -> str:
        return "unknown" if value is None else f"0x{value:0{(bits + 3) // 4}X}"

    return {
        "device": {
            "name": dev.name,
            "manufacturer": dev.manufacturer,
            "bus": dev.bus,
            "i2c_addresses": [f"0x{a:02X}" for a in dev.i2c_addresses],
            "register_address_bits": dev.register_address_bits,
            "byte_order": dev.byte_order,
            "control_byte_command": "unknown" if dev.control_command is None else f"0x{dev.control_command:02X}",
            "control_byte_data": "unknown" if dev.control_data is None else f"0x{dev.control_data:02X}",
        },
        "registers": [
            {
                "name": reg.name,
                "address": f"0x{reg.address:0{address_digits}X}",
                "width_bits": reg.width_bits,
                "access": reg.access,
                "reset_value": reset_text(reg.reset, reg.width_bits),
                "description": reg.description,
                "source_page": reg.source_page,
                "fields": [
                    {
                        "name": fld.name,
                        "msb": fld.msb,
                        "lsb": fld.lsb,
                        "access": fld.access,
                        "reset_value": reset_text(fld.reset, fld.width),
                        "description": fld.description,
                        "values": [
                            {"name": v.name, "value": f"0x{v.value:X}", "description": v.description}
                            for v in fld.values
                        ],
                    }
                    for fld in reg.fields
                ],
            }
            for reg in reg_map.registers
        ],
        "commands": [
            {
                "name": cmd.name,
                "opcode": f"0x{cmd.opcode:02X}",
                "args": [{"name": a.name, "description": a.description} for a in cmd.args],
                "description": cmd.description,
                "source_page": cmd.source_page,
            }
            for cmd in reg_map.commands
        ],
        "uncertainties": list(reg_map.uncertainties),
    }
