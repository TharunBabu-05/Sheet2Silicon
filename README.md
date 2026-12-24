<div align="center">

<img src="assets/hero.svg" alt="Sheet2Silicon: datasheet PDF to checked C driver" width="100%">

<br><br>

[![CI](https://img.shields.io/github/actions/workflow/status/TharunBabu-05/Sheet2Silicon/ci.yml?branch=main&style=for-the-badge&label=CI&labelColor=0d1117)](https://github.com/TharunBabu-05/Sheet2Silicon/actions/workflows/ci.yml)
![Amazon Bedrock](https://img.shields.io/badge/Amazon%20Bedrock-structured%20outputs-01A88D?style=for-the-badge&labelColor=0d1117)
![AWS Lambda](https://img.shields.io/badge/AWS%20Lambda-arm64-ED7100?style=for-the-badge&labelColor=0d1117)
![Amazon S3](https://img.shields.io/badge/Amazon%20S3-private-7AA116?style=for-the-badge&labelColor=0d1117)
<br>
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white&labelColor=0d1117)
![C99](https://img.shields.io/badge/C99-gcc%20--Werror%20clean-A8B9CC?style=for-the-badge&logo=c&logoColor=white&labelColor=0d1117)
![AWS SAM](https://img.shields.io/badge/IaC-AWS%20SAM-a78bfa?style=for-the-badge&labelColor=0d1117)
[![License](https://img.shields.io/badge/License-MIT-22d3ee?style=for-the-badge&labelColor=0d1117)](LICENSE)

**Upload a sensor datasheet. Get back a C register header, a portable I2C driver,<br>and a report that lists everything you should check by hand.**

[Demo](#-demo) · [How it works](#-how-it-works) · [Architecture](#%EF%B8%8F-architecture) · [Quick start](#-quick-start) · [Deploy](#%EF%B8%8F-deploy-on-aws) · [Roadmap](#%EF%B8%8F-roadmap)

</div>

<img src="assets/divider.svg" width="100%" alt="">

## 🎬 Demo

<div align="center">
<img src="assets/demo.gif" alt="Terminal demo: a flawed register map is blocked, the hand-checked map is rendered to C, compiled with -Werror and tested" width="92%">
</div>

<sub>Every line above is real output, recorded by <code>tools/make_assets.py</code>. A copy of the ADS1115 map with three planted mistakes is blocked and scored. The hand-checked map then becomes C that compiles with <code>-Werror</code> and passes a test against a fake I2C bus.</sub>

## 💡 How it works

Writing register definitions from datasheet tables is slow, and one shifted bit
field gives you bugs that are hard to find on the bench. Sheet2Silicon splits
the job into three parts and only lets the model do the reading.

<table>
<tr>
<td width="33%" valign="top">

### 🤖 AI reads

Claude on **Amazon Bedrock** reads the register-map pages and answers with
JSON. Structured outputs force the answer to match
[`schema.py`](src/sheet2silicon/schema.py).

</td>
<td width="33%" valign="top">

### 🧪 Code checks

[`validate.py`](src/sheet2silicon/validate.py) rejects overlapping fields,
bits outside the register, conflicting reset values and clashing names.
Any error blocks code generation.

</td>
<td width="33%" valign="top">

### 🧱 Templates write

[`render.py`](src/sheet2silicon/render.py) fills fixed C99 templates.
The model never writes C, so every driver has the same tested shape.

</td>
</tr>
</table>

### From a datasheet table to macros

<img src="assets/register.svg" alt="ADS1115 CONFIG register bit fields at reset, with the macro generated for each field" width="100%">

The same register in the generated
[`ads1115_regs.h`](examples/ads1115/generated/ads1115_regs.h):

```c
#define ADS1115_REG_CONFIG       0x01u
#define ADS1115_REG_CONFIG_RESET 0x8583u

#define ADS1115_CONFIG_MUX_POS       12u
#define ADS1115_CONFIG_MUX_MSK       0x7000u
#define ADS1115_CONFIG_MUX_GET(reg) ((((uint32_t)(reg)) & ADS1115_CONFIG_MUX_MSK) >> ADS1115_CONFIG_MUX_POS)
#define ADS1115_CONFIG_MUX_SET(val) ((((uint32_t)(val)) << ADS1115_CONFIG_MUX_POS) & ADS1115_CONFIG_MUX_MSK)
#define ADS1115_CONFIG_MUX_AIN0_AIN1 0x0u  /* AINP = AIN0, AINN = AIN1 */
#define ADS1115_CONFIG_MUX_AIN0_GND  0x4u  /* AINP = AIN0, AINN = GND */
```

And using it from firmware:

```c
uint16_t cfg = ADS1115_CONFIG_OS_SET(ADS1115_CONFIG_OS_START_OR_IDLE)
             | ADS1115_CONFIG_MUX_SET(ADS1115_CONFIG_MUX_AIN0_GND)
             | ADS1115_CONFIG_PGA_SET(ADS1115_CONFIG_PGA_FSR_4_096V)
             | ADS1115_CONFIG_MODE_SET(ADS1115_CONFIG_MODE_SINGLE_SHOT)
             | ADS1115_CONFIG_DR_SET(ADS1115_CONFIG_DR_SPS_128)
             | ADS1115_CONFIG_COMP_QUE_SET(ADS1115_CONFIG_COMP_QUE_DISABLE);

ads1115_write_reg(&adc, ADS1115_REG_CONFIG, cfg);
```

<img src="assets/divider.svg" width="100%" alt="">

## 🏗️ Architecture

<img src="assets/architecture.svg" alt="Architecture: S3 upload triggers Lambda, which cuts pages, calls Bedrock, validates and renders C back to S3" width="100%">

```mermaid
sequenceDiagram
    autonumber
    actor Dev as You
    participant S3 as Amazon S3
    participant L as AWS Lambda
    participant B as Amazon Bedrock
    Dev->>S3: put incoming/ads1115.pdf (metadata pages=27-29, device=ADS1115)
    S3-)L: ObjectCreated event
    L->>S3: GetObject
    L->>L: keep pages 27-29 (pypdf)
    L->>B: Converse(PDF document, JSON schema)
    B-->>L: register map JSON
    L->>L: validate: errors block code
    L->>L: render C99 templates
    L->>S3: put generated/ads1115/*
    Dev->>S3: download driver and report.md
```

| Part | File | Job |
| --- | --- | --- |
| Page cutter | [`pdfpages.py`](src/sheet2silicon/pdfpages.py) | Keeps only the pages you name, so the request stays under the 4.5 MB Converse document limit and uses fewer input tokens |
| Extractor | [`bedrock.py`](src/sheet2silicon/bedrock.py) | Converse call with a PDF document block and `outputConfig.textFormat` (JSON schema) |
| Validator | [`validate.py`](src/sheet2silicon/validate.py) | Deterministic rules, listed below |
| Renderer | [`render.py`](src/sheet2silicon/render.py) | Register header plus I2C driver from fixed templates |
| Scorer | [`compare.py`](src/sheet2silicon/compare.py) | Recall and precision of an extraction against a hand-checked map |
| Lambda entry | [`handler.py`](src/sheet2silicon/handler.py) | S3 event in, files out, one model call per upload |
| Infrastructure | [`template.yaml`](template.yaml) | Bucket, function, scoped IAM policy, log group |

## ✅ What gets checked

Structured outputs guarantee the JSON **shape**. They do not make the values
right, so every map goes through these rules first. Hand-edited JSON gets the
same checks.

| Rule | Example | Result |
| --- | --- | --- |
| Fields must not overlap | `PGA [11:9]` overlaps `MUX [14:11]` | ⛔ error |
| Fields must fit the register | bit 16 in a 16-bit register | ⛔ error |
| Field resets must agree with the register reset | `DR` reset `0x5`, but `0x8583` gives `0x4` | ⛔ error |
| Named values must fit their field | `0x2` in a 1-bit field | ⛔ error |
| Addresses and names must be unique | two registers at `0x02` | ⛔ error |
| Addresses must fit the register address size | `0x103` with 8-bit addressing | ⛔ error |
| Generated macro names must not clash | field `MUX_AIN0` + value `GND` vs `MUX` + `AIN0_GND` | ⛔ error |
| Every bit should belong to a field | bit 2 not described | ⚠️ warning |
| Missing register reset is composed from field resets | `unknown` becomes `0x8583` | ⚠️ warning |
| Byte order not stated | big-endian assumed | ⚠️ warning |
| Repeated value names are made unique | `FSR_0_256V` ×3 | ⚠️ warning |

## 📦 What you get

| File | Contents |
| --- | --- |
| `<part>_regs.h` | Register addresses and resets. For every field: `_POS`, `_MSK`, `_GET()`, `_SET()` and named values |
| `<part>.h`, `<part>.c` | `read_reg`, `write_reg` and `update_reg`. Handles register address width, byte order, register size and read/write access |
| `regmap.json` | The checked map (registers or commands). Edit it and run `s2s render` again |
| `report.md` | Errors, warnings, the model's own uncertainty notes, a register table and token usage |
| `raw_extraction.json` | The model's answer before validation |
| `status.json` | Lambda only: `generated`, `blocked` or `failed` |

The driver has no platform code. You give it two bus functions:

```c
typedef int (*ads1115_write_fn)(void *ctx, uint8_t addr7, const uint8_t *data, size_t len);
typedef int (*ads1115_write_read_fn)(void *ctx, uint8_t addr7,
                                     const uint8_t *wdata, size_t wlen,
                                     uint8_t *rdata, size_t rlen);
```

[`examples/ads1115/esp32_demo`](examples/ads1115/esp32_demo/esp32_demo.ino)
implements them with the ESP32 Arduino `Wire` library.

### Chips with commands instead of registers

Display controllers such as the **SSD1306** (the chip on the common 0.96" OLED
modules) have no register map. You send command bytes, some followed by
argument bytes, then a stream of pixel data. For those chips the model fills a
`commands` list instead of `registers`, and the output is:

| File | Contents |
| --- | --- |
| `<part>_cmds.h` | I2C addresses, the two I2C control bytes and one `<PART>_CMD_<NAME>` opcode per command |
| `<part>.h`, `<part>.c` | `write_cmd`, `write_data` (splits long data into chunks) and one typed function per command |

```c
ssd1306_cmd_charge_pump(&oled, 0x14);
ssd1306_cmd_set_column_address(&oled, 0, 127);
ssd1306_cmd_set_page_address(&oled, 0, 7);
ssd1306_write_data(&oled, framebuffer, 1024);
```

The tests run the generated driver against an **emulator of the SSD1306's I2C
protocol** (`tests/c/test_ssd1306.c`). It rejects a transfer whose control byte,
opcode or argument count is wrong, and checks that a 1024-byte frame lands in
display memory in order, with 31-byte, 7-byte and 1-byte chunking.
[`examples/ssd1306/esp32_demo`](examples/ssd1306/esp32_demo/esp32_demo.ino)
draws text and a moving wave on a real module with it.

<img src="assets/divider.svg" width="100%" alt="">

## 🚀 Quick start

No AWS account needed. This renders the hand-checked ADS1115 map and runs the tests.

```powershell
git clone https://github.com/TharunBabu-05/Sheet2Silicon.git
cd Sheet2Silicon
python -m venv .venv
.venv\Scripts\python -m pip install -e . -r requirements-dev.txt
.venv\Scripts\s2s render examples\ads1115\regmap.json --out out\ads1115
.venv\Scripts\python -m pytest
```

<details>
<summary>Linux and macOS</summary>

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e . -r requirements-dev.txt
s2s render examples/ads1115/regmap.json --out out/ads1115
pytest
```

</details>

Try the validator on the flawed map from the demo:

```powershell
.venv\Scripts\s2s render examples\ads1115\flawed_regmap.json --out out\flawed
```

### Extract from a real datasheet

You need AWS credentials allowed to call `bedrock:InvokeModel`. Claude models
are sold through AWS Marketplace, so the first call in an account must come
from an identity with Marketplace subscribe permissions. Opening Claude Sonnet
5.6 once in the Bedrock console playground is the simplest way to do that.

```powershell
.venv\Scripts\s2s extract ads1115.pdf --pages 27-29 --device ADS1115 --region ap-south-1
.venv\Scripts\s2s compare examples\ads1115\regmap.json out\ads1115\regmap.json
```

Use the PDF page numbers of the register-map section in your copy of the
datasheet. To keep requests inside India, add
`--model-id in.anthropic.claude-sonnet-5-6`.

### Choosing a model

| Model | `--model-id` | Output format |
| --- | --- | --- |
| Claude Sonnet 5.6 (default) | `global.anthropic.claude-sonnet-5-6` | **Enforced** by Bedrock structured outputs |
| Amazon Nova 2 Lite | `global.amazon.nova-2-lite-v1:0` | **Prompted**: the schema is in the prompt and the reply is parsed leniently |

Nova has no structured-output support, so nothing guarantees the JSON shape.
The validator turns a missing or malformed field into a readable error instead
of a crash, and `report.md` says which mode ran. Amazon models are not sold
through AWS Marketplace, which matters for accounts on the AWS Free plan.
Claude models are Marketplace products and may be unavailable there.

```powershell
.venv\Scripts\s2s extract ads1115.pdf --pages 27-29 --device ADS1115 --region ap-south-1 --model-id global.amazon.nova-2-lite-v1:0
```

| `s2s` command | AWS needed | What it does |
| --- | --- | --- |
| `extract <pdf> --pages --device` | yes | Bedrock extraction, then validate and render |
| `render <regmap.json>` | no | Validate and render a register or command map you have |
| `compare <expected> <actual>` | no | Score one map against another |

Exit codes: `0` generated, `2` blocked by validation errors, `1` other failure.

## ☁️ Deploy on AWS

Needs the [AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html)
and the [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html).

```powershell
sam build
sam deploy --guided --stack-name sheet2silicon --region ap-south-1
```

Upload a datasheet with the page range and part number as S3 metadata, then collect the result:

```powershell
$bucket = aws cloudformation describe-stacks --stack-name sheet2silicon --region ap-south-1 `
  --query "Stacks[0].Outputs[?OutputKey=='BucketName'].OutputValue" --output text
aws s3 cp ads1115.pdf "s3://$bucket/incoming/ads1115.pdf" --metadata "pages=27-29,device=ADS1115"
aws logs tail /aws/lambda/sheet2silicon-extractor --follow --region ap-south-1
aws s3 cp "s3://$bucket/generated/ads1115/" out\ads1115 --recursive
```

Only keys under `incoming/` that end in lower-case `.pdf` start the function.
The bucket is named `sheet2silicon-<account id>-<region>` and the function
`<stack name>-extractor`.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `BedrockModelId` | `global.anthropic.claude-sonnet-5-6` | Inference profile. `in.anthropic.claude-sonnet-5-6` keeps requests in India. `global.amazon.nova-2-lite-v1:0` runs in prompted-JSON mode |
| `MaxOutputTokens` | `32000` | Output limit per datasheet, thinking plus JSON |
| `LogRetentionDays` | `14` | CloudWatch Logs retention |

<details>
<summary>Clean up</summary>

```powershell
aws s3 rm "s3://$bucket" --recursive
sam delete --stack-name sheet2silicon --region ap-south-1
```

</details>

### Security and cost

- The function can read `incoming/*`, write `generated/*` and invoke only the configured model.
- The bucket blocks public access, enforces bucket-owner object ownership, encrypts at rest and denies non-TLS requests.
- Async retries are off, so one upload costs at most one model call.
- The device hint is filtered before it reaches the prompt, the document gets a neutral name, and the system prompt tells the model to treat the PDF as data.
- Bedrock tokens are the main cost. Every `report.md` lists input and output tokens; prices are on the [Amazon Bedrock pricing page](https://aws.amazon.com/bedrock/pricing/). Set an [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-create.html) alert before you experiment.

<img src="assets/divider.svg" width="100%" alt="">

## 🧪 Tests

```powershell
.venv\Scripts\python -m pytest
```

CI runs the suite and `cfn-lint` on every push. The tests:

- compile the generated drivers with `gcc -std=c99 -Wall -Wextra -Wpedantic -Werror` and run them against fake I2C buses (big-endian with 8-bit addresses, little-endian with 16-bit addresses, 8/24/32-bit registers)
- run the SSD1306 driver against an emulator of the chip's I2C protocol, and show that the emulator catches a wrong argument count
- compile the headers as C++17, and both ESP32 demo sketches against a stub of the Arduino API
- check the Converse request against the real `bedrock-runtime` API model with botocore's `Stubber`, offline
- run the Lambda handler with fake S3 and Bedrock clients, including failures
- keep the JSON schema inside what Bedrock structured outputs accept
- fail if `examples/ads1115/generated/` no longer matches the code

## 🗺️ Roadmap

- [x] Register-map schema, validator and C templates
- [x] Serverless pipeline: S3 → Lambda → Bedrock, as a SAM template
- [x] ADS1115 example, flawed-map demo and ESP32 sketch
- [x] Prompted-JSON mode for models without structured outputs (Amazon Nova)
- [ ] Accuracy numbers from real datasheets (ADS1115, MPU6500), Claude against Nova
- [x] Command-based devices such as the SSD1306 OLED controller
- [ ] Opcode-embedded parameters (SSD1306 `0xB0` to `0xB7` page start) and scrolling commands
- [ ] SPI driver template
- [ ] Rendered page images for scanned datasheets

## ⚠️ Limitations

- The driver template covers I2C devices with 8- or 16-bit register addresses. SPI devices get the register header only, because SPI framing differs between parts.
- A device is either register-based or command-based. A map with both is rejected.
- Command devices: up to 8 argument bytes per command. Commands whose parameter is packed into the opcode (SSD1306 column start `0x00` to `0x1F`, start line `0x40` to `0x7F`, page start `0xB0` to `0xB7`) are left out and noted instead. Reading status back from a display is not generated.
- Registers up to 32 bits. Two registers at one address (a read-only status and a write-only command, for example) are reported as an error.
- Structured outputs cannot be combined with citations, and without citations the Converse document block works from the PDF's text layer. Register tables drawn as images and scanned datasheets will not be read well.
- The validator catches contradictions, not every wrong value. A wrong reset value that is consistent everywhere passes. Read `report.md` and keep the datasheet open.

## 📁 Project layout

```
src/sheet2silicon/
├── schema.py      JSON schema sent to Bedrock as the structured-output format
├── pdfpages.py    page selection
├── bedrock.py     Converse request and response parsing
├── validate.py    deterministic checks
├── render.py      C templates
├── compare.py     accuracy scoring
├── pipeline.py    validate, render, write report.md
├── handler.py     Lambda entry point
└── cli.py         s2s extract | render | compare
examples/ads1115/  register device: hand-checked map, flawed map, generated output, ESP32 sketch
examples/ssd1306/  command device: hand-checked map, generated output, ESP32 sketch with a small graphics library
tests/             pytest suite and C harnesses
tools/             make_assets.py regenerates the images in assets/
template.yaml      AWS SAM template
```

## 📄 License

[MIT](LICENSE) © 2026 Tharun Babu

<img src="assets/footer.svg" width="100%" alt="AI reads, code checks, templates write">
