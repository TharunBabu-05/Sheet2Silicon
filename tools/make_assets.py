"""Regenerate the README images in assets/.

  python tools/make_assets.py            hero.svg, register.svg and demo.gif
  python tools/make_assets.py --no-gif   SVGs only

register.svg is drawn from examples/ads1115/regmap.json, and demo.gif is
rendered from the real output of the commands it shows, so both stay true to
the code. The GIF needs Pillow (pip install -r tools/requirements.txt) and gcc.
architecture.svg, divider.svg and footer.svg are static and edited by hand.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
sys.path.insert(0, str(ROOT / "src"))

from sheet2silicon.validate import validate  # noqa: E402

MONO = "Consolas, 'SFMono-Regular', Menlo, 'DejaVu Sans Mono', monospace"
SANS = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
FIELD_COLORS = ["#a78bfa", "#818cf8", "#60a5fa", "#38bdf8", "#22d3ee",
                "#2dd4bf", "#4ade80", "#facc15", "#fb923c", "#f472b6"]

# Shared animated gradient: purple -> cyan -> AWS orange, sliding left to right.
GRADIENT_DEFS = """
    <linearGradient id="flow" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="700" y2="0" spreadMethod="reflect">
      <stop offset="0" stop-color="#a78bfa"/>
      <stop offset="0.5" stop-color="#22d3ee"/>
      <stop offset="1" stop-color="#ff9900"/>
      <animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="1400 0" dur="9s" repeatCount="indefinite"/>
    </linearGradient>"""


# --------------------------------------------------------------------------- hero


def hero_svg() -> str:
    code = [("#define ", "#ff7b72"), ("ADS1115_CONFIG_MUX_MSK ", "#79c0ff"), ("0x7000u", "#ffa657")]
    chars = sum(len(t) for t, _ in code)
    text_width = 440.0
    step = text_width / chars
    per_char, total = 0.09, 7.0
    widths = ";".join(f"{k * step:.1f}" for k in range(chars + 1))
    cursor_x = ";".join(f"{274 + k * step:.1f}" for k in range(chars + 1))
    key_times = ";".join(f"{k * per_char / total:.4f}" for k in range(chars + 1))
    tspans = "".join(f'<tspan fill="{color}">{escape(text)}</tspan>' for text, color in code)

    table = []
    for row in range(3):
        for col in range(4):
            color = FIELD_COLORS[(row * 4 + col) % len(FIELD_COLORS)]
            table.append(f'<rect x="{12 + col * 13}" y="{30 + row * 9}" width="11" height="6" rx="1.5" '
                         f'fill="{color}" opacity="0.85"/>')
    pins = []
    for i in range(4):
        y = 22 + i * 16
        x = 14 + i * 16
        pins += [f'<rect x="-10" y="{y}" width="10" height="4" rx="1"/>',
                 f'<rect x="76" y="{y}" width="10" height="4" rx="1"/>',
                 f'<rect x="{x}" y="0" width="4" height="10" rx="1"/>',
                 f'<rect x="{x}" y="86" width="4" height="10" rx="1"/>']

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="400" viewBox="0 0 1200 400" role="img" aria-labelledby="title desc">
  <title id="title">Sheet2Silicon</title>
  <desc id="desc">Datasheet PDF to checked C driver, built on Amazon Bedrock</desc>
  <defs>{GRADIENT_DEFS}
    <clipPath id="card"><rect width="1200" height="400" rx="28"/></clipPath>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#090d1c"/><stop offset="1" stop-color="#121a38"/>
    </linearGradient>
    <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
      <path d="M32 0H0V32" fill="none" stroke="#ffffff" stroke-opacity="0.045"/>
    </pattern>
    <radialGradient id="glowP"><stop offset="0" stop-color="#7c3aed" stop-opacity="0.55"/><stop offset="1" stop-color="#7c3aed" stop-opacity="0"/></radialGradient>
    <radialGradient id="glowC"><stop offset="0" stop-color="#06b6d4" stop-opacity="0.40"/><stop offset="1" stop-color="#06b6d4" stop-opacity="0"/></radialGradient>
    <radialGradient id="glowO"><stop offset="0" stop-color="#ff9900" stop-opacity="0.32"/><stop offset="1" stop-color="#ff9900" stop-opacity="0"/></radialGradient>
    <clipPath id="typed"><rect x="274" y="300" height="40" width="0">
      <animate attributeName="width" values="{widths}" keyTimes="{key_times}" dur="{total}s" calcMode="discrete" repeatCount="indefinite"/>
    </rect></clipPath>
  </defs>
  <g clip-path="url(#card)">
    <rect width="1200" height="400" fill="url(#bg)"/>
    <rect width="1200" height="400" fill="url(#grid)"/>
    <circle cx="180" cy="70" r="260" fill="url(#glowP)"><animate attributeName="cx" values="180;330;180" dur="14s" repeatCount="indefinite"/></circle>
    <circle cx="620" cy="420" r="260" fill="url(#glowC)"><animate attributeName="cy" values="420;360;420" dur="11s" repeatCount="indefinite"/></circle>
    <circle cx="1060" cy="90" r="240" fill="url(#glowO)"><animate attributeName="cx" values="1060;930;1060" dur="16s" repeatCount="indefinite"/></circle>
    <rect width="1200" height="5" fill="url(#flow)"/>

    <text x="600" y="132" text-anchor="middle" font-family="{SANS}" font-size="84" font-weight="800" letter-spacing="-1" fill="url(#flow)">Sheet2Silicon</text>
    <text x="600" y="186" text-anchor="middle" font-family="{SANS}" font-size="28" font-weight="600" fill="#e6edf3">Datasheet PDF  →  checked C driver</text>
    <text x="600" y="226" text-anchor="middle" font-family="{SANS}" font-size="14" font-weight="600" letter-spacing="3" fill="#8b949e">AMAZON BEDROCK  ·  AWS LAMBDA  ·  AMAZON S3  ·  AWS SAM  ·  C99</text>

    <!-- datasheet -->
    <g transform="translate(96 262)">
      <path d="M0 8Q0 0 8 0H52L74 22V88Q74 96 66 96H8Q0 96 0 88Z" fill="#161b22" stroke="#30363d" stroke-width="1.5"/>
      <path d="M52 0V16Q52 22 58 22H74" fill="#30363d"/>
      {''.join(table)}
      <rect x="-8" y="64" width="46" height="20" rx="5" fill="#f85149"/>
      <text x="15" y="78.5" text-anchor="middle" font-family="{SANS}" font-size="12" font-weight="700" fill="#ffffff">PDF</text>
    </g>

    <!-- traces with moving bits -->
    <g fill="none" stroke="#30363d" stroke-width="2">
      <path d="M182 310H250"/><path d="M950 310H1018"/>
    </g>
    <g font-family="{MONO}" font-size="12" font-weight="700">
      <text fill="#22d3ee">1<animateMotion dur="1.6s" repeatCount="indefinite" path="M182 305H242"/></text>
      <text fill="#a78bfa">0<animateMotion dur="1.6s" begin="0.8s" repeatCount="indefinite" path="M182 305H242"/></text>
      <text fill="#ff9900">1<animateMotion dur="1.6s" repeatCount="indefinite" path="M952 305H1010"/></text>
      <text fill="#22d3ee">0<animateMotion dur="1.6s" begin="0.8s" repeatCount="indefinite" path="M952 305H1010"/></text>
    </g>

    <!-- generated header -->
    <rect x="250" y="270" width="700" height="80" rx="14" fill="#0d1117" stroke="#30363d"/>
    <circle cx="272" cy="288" r="5" fill="#ff5f56"/><circle cx="290" cy="288" r="5" fill="#ffbd2e"/><circle cx="308" cy="288" r="5" fill="#27c93f"/>
    <text x="930" y="292" text-anchor="end" font-family="{MONO}" font-size="12" fill="#6e7681">ads1115_regs.h</text>
    <g clip-path="url(#typed)">
      <text x="274" y="330" font-family="{MONO}" font-size="21" textLength="{text_width:.0f}" lengthAdjust="spacingAndGlyphs">{tspans}</text>
    </g>
    <rect x="274" y="312" width="10" height="23" rx="1" fill="#e6edf3">
      <animate attributeName="x" values="{cursor_x}" keyTimes="{key_times}" dur="{total}s" calcMode="discrete" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="0.9s" repeatCount="indefinite"/>
    </rect>

    <!-- chip -->
    <g transform="translate(1028 262)">
      <g fill="#8b949e">{''.join(pins)}</g>
      <rect x="0" y="10" width="76" height="76" rx="10" fill="#0d1117" stroke="url(#flow)" stroke-width="2.5"/>
      <circle cx="13" cy="23" r="3" fill="#8b949e"/>
      <text x="38" y="52" text-anchor="middle" font-family="{MONO}" font-size="17" font-weight="700" fill="#e6edf3">I²C</text>
      <text x="38" y="70" text-anchor="middle" font-family="{MONO}" font-size="11" fill="#8b949e">C99</text>
    </g>
  </g>
</svg>
"""


# ----------------------------------------------------------------------- register


def register_svg(raw: dict, register_name: str = "CONFIG") -> str:
    reg_map, report = validate(raw)
    if reg_map is None or report.errors:
        raise SystemExit(f"register map is not clean: {report.errors}")
    prefix = reg_map.device.name.upper()
    reg = next(r for r in reg_map.registers if r.name == register_name)
    fields = [f for f in reg.fields if not f.reserved]
    width = reg.width_bits
    cell = 1056 / width
    x0 = 72.0
    slot = 1.5
    cycle = slot * len(fields)

    def bit_x(bit: int) -> float:
        return x0 + (width - 1 - bit) * cell

    color_of = {}
    for i, fld in enumerate(fields):
        color_of[fld.name] = FIELD_COLORS[i % len(FIELD_COLORS)]

    def field_at(bit: int):
        return next((f for f in fields if f.lsb <= bit <= f.msb), None)

    parts = []
    for bit in range(width - 1, -1, -1):
        x = bit_x(bit)
        fld = field_at(bit)
        color = color_of[fld.name] if fld else "#6e7681"
        value = (reg.reset >> bit) & 1 if reg.reset is not None else "?"
        parts.append(f'<text x="{x + cell / 2:.1f}" y="124" text-anchor="middle" font-family="{MONO}" font-size="12" fill="#6e7681">{bit}</text>')
        parts.append(f'<rect x="{x + 1.5:.1f}" y="134" width="{cell - 3:.1f}" height="62" rx="7" fill="{color}" fill-opacity="0.13" stroke="{color}" stroke-opacity="0.55"/>')
        parts.append(f'<text x="{x + cell / 2:.1f}" y="176" text-anchor="middle" font-family="{MONO}" font-size="26" font-weight="700" fill="{color}">{value}</text>')

    for fld in fields:
        color = color_of[fld.name]
        left = bit_x(fld.msb) + 1.5
        span = (fld.msb - fld.lsb + 1) * cell - 3
        size = min(13.0, (span - 8) / (0.6 * len(fld.name)))
        parts.append(f'<rect x="{left:.1f}" y="206" width="{span:.1f}" height="30" rx="8" fill="{color}" fill-opacity="0.22" stroke="{color}"/>')
        parts.append(f'<text x="{left + span / 2:.1f}" y="225.5" text-anchor="middle" font-family="{MONO}" font-size="{size:.1f}" font-weight="700" fill="#e6edf3">{escape(fld.name)}</text>')

    spots = []
    for i, fld in enumerate(fields):
        color = color_of[fld.name]
        left = bit_x(fld.msb) - 2
        span = (fld.msb - fld.lsb + 1) * cell + 4
        macro = f"{prefix}_{reg.ident}_{fld.ident}_MSK"
        bits = f"bit {fld.lsb}" if fld.msb == fld.lsb else f"bits {fld.msb}:{fld.lsb}"
        meaning = ""
        if fld.reset is not None:
            meaning = f"reset 0x{fld.reset:X}"
            named = next((v for v in fld.values if v.value == fld.reset), None)
            if named:
                meaning += f" = {prefix}_{reg.ident}_{fld.ident}_{named.ident}"
                if named.description:
                    meaning += f"  ({named.description})"
        detail = escape(f"{bits}  ·  {meaning}" if meaning else bits)
        spots.append(f"""
    <g class="s" style="animation-delay:{i * slot:.1f}s">
      <rect x="{left:.1f}" y="128" width="{span:.1f}" height="114" rx="11" fill="none" stroke="{color}" stroke-width="2.5"/>
      <text x="80" y="300" font-family="{MONO}" font-size="18"><tspan fill="#ff7b72">#define</tspan><tspan fill="#79c0ff" dx="11">{escape(macro)}</tspan></text>
      <text x="1120" y="300" text-anchor="end" font-family="{MONO}" font-size="18" fill="#ffa657">0x{fld.mask:0{(width + 3) // 4}X}u</text>
      <text x="80" y="332" font-family="{MONO}" font-size="14" fill="#8b949e">{detail}</text>
    </g>""")

    reset = "unknown" if reg.reset is None else f"0x{reg.reset:0{(width + 3) // 4}X}"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="380" viewBox="0 0 1200 380" role="img" aria-labelledby="title desc">
  <title id="title">{escape(prefix)} {escape(reg.name)} register</title>
  <desc id="desc">Bit fields of the {escape(reg.name)} register at reset, and the C macros generated for each field</desc>
  <style>
    .s {{ opacity: 0; animation: spot {cycle:.1f}s infinite; }}
    @keyframes spot {{ 0% {{ opacity: 0 }} 1.5% {{ opacity: 1 }} {100 / len(fields) - 1.5:.2f}% {{ opacity: 1 }} {100 / len(fields):.2f}% {{ opacity: 0 }} 100% {{ opacity: 0 }} }}
  </style>
  <defs>{GRADIENT_DEFS}
    <clipPath id="card"><rect width="1200" height="380" rx="24"/></clipPath>
  </defs>
  <g clip-path="url(#card)">
    <rect width="1200" height="380" fill="#0d1117"/>
    <rect width="1200" height="4" fill="url(#flow)"/>
    <text x="48" y="58" font-family="{SANS}" font-size="24" font-weight="700" fill="#e6edf3">{escape(reg.name)}<tspan fill="#6e7681" font-weight="400">  ·  </tspan><tspan font-family="{MONO}" fill="#79c0ff">0x{reg.address:02X}</tspan><tspan fill="#6e7681" font-weight="400">  ·  {reg.width_bits}-bit  ·  reset </tspan><tspan font-family="{MONO}" fill="#ffa657">{reset}</tspan></text>
    <text x="48" y="86" font-family="{SANS}" font-size="13.5" fill="#8b949e">{escape(prefix)}, drawn from examples/ads1115/regmap.json. Every field becomes POS, MSK, GET, SET and named-value macros.</text>
    {''.join(parts)}
    <rect x="48" y="260" width="1104" height="96" rx="14" fill="#161b22" stroke="#30363d"/>
    {''.join(spots)}
  </g>
  <rect x="0.5" y="0.5" width="1199" height="379" rx="24" fill="none" stroke="#30363d"/>
</svg>
"""


# --------------------------------------------------------------------------- GIF

GIF_W, GIF_H = 1000, 580
FRAME_PAD = 18
BAR_H = 38
TEXT_PAD = 20
FONT_SIZE = 15
LINE_H = 21
PROMPT = "PS Sheet2Silicon> "

C_BG = (13, 17, 23)
C_BAR = (22, 27, 34)
C_TEXT = (230, 237, 243)
C_DIM = (139, 148, 158)
C_PROMPT = (126, 231, 135)
C_CMD = (121, 192, 255)
C_FLAG = (210, 168, 255)
C_GREEN = (63, 185, 80)
C_RED = (255, 123, 114)
C_YELLOW = (227, 179, 65)
C_CYAN = (86, 212, 221)

SCENES = [
    ("# A copy of the ADS1115 map with three planted mistakes",
     "s2s render examples/ads1115/flawed_regmap.json --out out/flawed"),
    ("# Score it against the hand-checked map",
     "s2s compare examples/ads1115/regmap.json examples/ads1115/flawed_regmap.json"),
    ("# The hand-checked map passes and becomes C",
     "s2s render examples/ads1115/regmap.json --out out/ads1115"),
    ("# Compile with -Werror, then run against a fake I2C bus",
     "gcc -std=c99 -Wall -Wextra -Werror -Iout/ads1115 tests/c/test_ads1115.c out/ads1115/ads1115.c -o out/t.exe"),
    (None, "./out/t.exe"),
]


def _run(command: str) -> str:
    args = command.split()
    if args[0] == "s2s":
        args = [sys.executable, "-m", "sheet2silicon", *args[1:]]
    elif args[0] == "gcc":
        if shutil.which("gcc") is None:
            raise SystemExit("gcc is needed to record the demo")
    else:
        args = [str(ROOT / args[0])]
    (ROOT / "out").mkdir(exist_ok=True)
    run = subprocess.run(args, cwd=ROOT, capture_output=True, text=True)
    output = (run.stdout + run.stderr).rstrip("\n")
    if args[0] != sys.executable and run.returncode != 0:
        raise SystemExit(f"{command} failed:\n{output}")
    return output


def _output_color(line: str):
    stripped = line.strip()
    if stripped.startswith("generated:") or stripped == "ok" or stripped == "No differences.":
        return C_GREEN
    if stripped.startswith(("blocked:", "error:", "failed")):
        return C_RED
    if stripped.startswith(("warning:", "note:")):
        return C_YELLOW
    if stripped.startswith(("Registers", "Fields", "Values", "Attributes")):
        return C_CYAN
    if stripped.startswith(("files written", "Differences:")):
        return C_DIM
    return C_TEXT


def _command_segments(command: str) -> list:
    if command.startswith("#"):
        return [(command, C_DIM)]
    segments = []
    for i, word in enumerate(command.split(" ")):
        color = C_CMD if i == 0 else C_FLAG if word.startswith("-") else C_TEXT
        segments.append(((" " if i else "") + word, color))
    return segments


class Terminal:
    def __init__(self, font):
        from PIL import Image, ImageDraw

        self.Image, self.ImageDraw = Image, ImageDraw
        self.font = font
        self.char_w = font.getlength("M")
        self.cols = int((GIF_W - 2 * FRAME_PAD - 2 * TEXT_PAD) // self.char_w)
        self.top = FRAME_PAD + BAR_H + 14
        self.rows = (GIF_H - FRAME_PAD - 12 - self.top) // LINE_H
        self.lines: list[list] = [[]]
        self.frames: list = []
        self.durations: list[int] = []
        self.base = self._base()

    def _base(self):
        img = self.Image.new("RGB", (GIF_W, GIF_H))
        stops = [(167, 139, 250), (34, 211, 238), (255, 153, 0)]
        px = img.load()
        for x in range(GIF_W):
            t = x / (GIF_W - 1) * 2
            a, b = (stops[0], stops[1]) if t < 1 else (stops[1], stops[2])
            f = t if t < 1 else t - 1
            color = tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))
            for y in range(GIF_H):
                px[x, y] = color
        draw = self.ImageDraw.Draw(img)
        box = (FRAME_PAD, FRAME_PAD, GIF_W - FRAME_PAD, GIF_H - FRAME_PAD)
        draw.rounded_rectangle(box, radius=14, fill=C_BG)
        draw.rounded_rectangle((box[0], box[1], box[2], box[1] + BAR_H), radius=14, fill=C_BAR)
        draw.rectangle((box[0], box[1] + BAR_H - 14, box[2], box[1] + BAR_H), fill=C_BAR)
        for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
            cx, cy = box[0] + 22 + i * 20, box[1] + BAR_H // 2
            draw.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=color)
        title = "Sheet2Silicon  ·  s2s"
        draw.text((GIF_W / 2 - self.font.getlength(title) / 2, box[1] + 10), title, font=self.font, fill=C_DIM)
        return img

    # text model ---------------------------------------------------------

    def write(self, text: str, color) -> None:
        for ch in text:
            if ch == "\n":
                self.lines.append([])
                continue
            if sum(len(t) for t, _ in self.lines[-1]) >= self.cols:
                self.lines.append([])
            line = self.lines[-1]
            if line and line[-1][1] == color:
                line[-1] = (line[-1][0] + ch, color)
            else:
                line.append((ch, color))

    def render(self, cursor: bool):
        img = self.base.copy()
        draw = self.ImageDraw.Draw(img)
        visible = self.lines[-self.rows:]
        for row, line in enumerate(visible):
            x = FRAME_PAD + TEXT_PAD
            y = self.top + row * LINE_H
            for text, color in line:
                draw.text((x, y), text, font=self.font, fill=color)
                x += self.font.getlength(text)
            if cursor and row == len(visible) - 1:
                draw.rectangle((x + 1, y + 2, x + self.char_w - 1, y + LINE_H - 3), fill=C_TEXT)
        return img

    def snap(self, ms: int, cursor: bool = True) -> None:
        self.frames.append(self.render(cursor))
        self.durations.append(ms)

    # scripted actions ---------------------------------------------------

    def prompt(self) -> None:
        self.write(PROMPT, C_PROMPT)

    def type(self, segments: list, chars_per_frame: int, ms: int) -> None:
        for text, color in segments:
            for i in range(0, len(text), chars_per_frame):
                self.write(text[i:i + chars_per_frame], color)
                self.snap(ms)

    def output(self, text: str) -> None:
        self.write("\n", C_TEXT)
        for line in text.splitlines():
            self.write(line + "\n", _output_color(line))
            self.snap(55, cursor=False)


def _load_font():
    from PIL import ImageFont

    for path in ["C:/Windows/Fonts/consola.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
                 "/System/Library/Fonts/Menlo.ttc"]:
        if Path(path).exists():
            return ImageFont.truetype(path, FONT_SIZE)
    return ImageFont.load_default(size=FONT_SIZE)


def demo_gif(path: Path) -> None:
    from PIL import Image

    outputs = [_run(command) for _, command in SCENES]
    term = Terminal(_load_font())
    term.prompt()
    term.snap(700)
    for (comment, command), output in zip(SCENES, outputs):
        if comment:
            term.type(_command_segments(comment), 4, 28)
            term.write("\n", C_TEXT)
            term.prompt()
            term.snap(250)
        term.type(_command_segments(command), 3, 30)
        term.snap(350)
        if output:
            term.output(output)
        else:
            term.write("\n", C_TEXT)
        term.prompt()
        term.snap(1700)
    term.durations[-1] = 4000

    # One shared palette keeps colors stable between frames and the file small.
    sample = Image.new("RGB", (GIF_W, GIF_H * 2))
    sample.paste(term.frames[len(term.frames) // 2], (0, 0))
    sample.paste(term.frames[-1], (0, GIF_H))
    palette = sample.quantize(colors=200, method=Image.Quantize.MEDIANCUT)
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in term.frames]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=term.durations,
                   loop=0, optimize=False, disposal=1)
    print(f"{path.name}: {len(frames)} frames, {path.stat().st_size / 1024:.0f} KB")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--no-gif", action="store_true", help="skip demo.gif")
    args = parser.parse_args()
    ASSETS.mkdir(exist_ok=True)

    (ASSETS / "hero.svg").write_text(hero_svg(), encoding="utf-8", newline="\n")
    raw = json.loads((ROOT / "examples" / "ads1115" / "regmap.json").read_text(encoding="utf-8"))
    (ASSETS / "register.svg").write_text(register_svg(raw), encoding="utf-8", newline="\n")
    print("hero.svg, register.svg written")
    if not args.no_gif:
        demo_gif(ASSETS / "demo.gif")


if __name__ == "__main__":
    main()
