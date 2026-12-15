# JFET Analyzer — N-channel JFET Transfer Curve + Self-Bias Q-point

เครื่องมือ CLI ภาษา Python สำหรับคำนวณ **คุณลักษณะถ่ายโอน (Transfer Characteristic)** ตามสมการ Shockley และหา **จุดทำงาน Self-Bias (Q-point)** ของ N-channel JFET แบบ DC พร้อมวาดกราฟที่มีหน่วยครบ และแจ้งเตือนเมื่อสภาวะที่ป้อนอยู่นอกขอบเขตของแบบจำลอง

**รายวิชา:** ENG29 2121 · Lab 05 (งานเดี่ยว)
**เอกสารออกแบบ:** [`docs/design.md`](docs/design.md) · **ผลตรวจสอบ:** [`docs/validation.md`](docs/validation.md) · **แนวคิด + AI review:** [`docs/ideas.md`](docs/ideas.md)

---

## 1. ขอบเขตและข้อจำกัดของแบบจำลอง

โปรแกรมนี้จำลอง **N-channel JFET ชนิดเดียว** ในย่าน **DC** ด้วยแบบจำลอง Shockley เท่านั้น

```
ID = IDSS * (1 - VGS/VP)^2      เมื่อ VP <= VGS <= 0
ID = 0                          เมื่อ VGS <= VP   (cutoff)
VGS > 0                         อยู่นอกแบบจำลอง (เกตไบแอสไปข้างหน้า) → error
```

- `VP` ต้อง **ติดลบ** (`VP = VGS(off) < 0`); ถ้าใส่ค่าบวกโปรแกรมจะปฏิเสธและแนะนำค่าติดลบ
- สมการ Shockley ข้างต้นใช้ได้เฉพาะย่าน **saturation** ของ JFET ซึ่งต้องมี `VDS >= VGS - VP` ด้วย โปรแกรมจึงตรวจเงื่อนไขนี้ทุกครั้ง และถ้าไม่ผ่านจะรายงาน WARNING (ไม่รายงาน `OK`)
- **ไม่รองรับ:** AC analysis, small-signal parameters, P-channel JFET, MOSFET, อุณหภูมิ/ความคลาดเคลื่อนของชิ้นส่วน, กระแสเกต, SPICE/ngspice, web UI, Triode-region solver

## 2. ระบบหน่วย

ใช้หน่วยชุดเดียวตลอดโปรแกรม — **กระแสเป็น mA, แรงดันเป็น V, ความต้านทานเป็น kΩ**

- ค่าที่ป้อนเป็น **ตัวเลขล้วน** ไม่รับ suffix เช่น `10mA` (พิมพ์ `--idss 10`)
- เอาต์พุตคอนโซลเป็น ASCII: `kOhm` (ไม่ใช่ `Ω`) เพื่อกันปัญหา encoding ของ Windows console
- เพราะใช้ mA กับ kΩ ค่า `VGS = -ID * RS` จึงออกมาเป็นโวลต์โดยตรง ไม่มีการแปลงหน่วยซ่อนอยู่

## 3. การติดตั้ง

ต้องมี Python 3.10 ขึ้นไป และ matplotlib

```bash
python -m pip install matplotlib
```

ไม่มีการพึ่งพาไลบรารีอื่นนอกเหนือจากมาตรฐาน (`argparse`, `math`, `dataclasses`) และ matplotlib

## 4. การใช้งาน

### 4.1 รันด้วยค่าเริ่มต้น (เคส J4 ของใบงาน)

```bash
python src/jfet_analyzer.py --no-show
```

ค่าเริ่มต้น: `IDSS = 8 mA`, `VP = -4 V`, `RS = 1 kOhm`, `RD = 2 kOhm`, `VDD = 15 V`

```
=== N-channel JFET self-bias analysis ===
Inputs   : IDSS = 8.000 mA | VP = -4.000 V | RS = 1.000 kOhm | RD = 2.000 kOhm | VDD = 15.000 V
Transfer : ID = 8.000*(1 - VGS/(-4.000))^2  [mA],  -4.000 <= VGS <= 0 V
Quadratic: 0.500*ID^2 - 5.000*ID + 8.000 = 0  (ID in mA)
Roots    : 2.000 mA (valid) | 8.000 mA (rejected: VGS = -8.000 V < VP = -4.000 V, cutoff side)
Q-point  : IDQ = 2.000 mA | VGSQ = -2.000 V | VDSQ = 9.000 V
Region   : saturation (VDS = 9.000 V >= VGS - VP = 2.000 V, margin 7.000 V)
Status   : OK
Plot     : outputs/transfer_curve.png
```

กราฟถูกบันทึกที่ `outputs/transfer_curve.png` (สร้างโฟลเดอร์ให้อัตโนมัติ) มีเส้นโค้ง Shockley, เส้นโหลด self-bias `VGS = -ID*RS`, จุด Q และป้ายแกน `VGS (V)` / `ID (mA)`

### 4.2 โหมดสอบถามค่า `ID` ที่ `VGS` ที่กำหนด (Transfer only)

```bash
python src/jfet_analyzer.py --vgs-at 0 --no-show
python src/jfet_analyzer.py --vgs-at -4 --no-show
python src/jfet_analyzer.py --vgs-at -2 --no-show
```

```
Transfer : ID = 8.000*(1 - VGS/(-4.000))^2  [mA],  -4.000 <= VGS <= 0 V
Query    : VGS = -2.000 V -> ID = 2.000 mA
```

ในโหมดนี้โปรแกรม **ไม่คำนวณ self-bias และไม่เขียนกราฟ** (จึงไม่ทับ PNG เดิม) ระบุ `--vgs-at` ซ้ำได้หลายค่า และพิมพ์ตามลำดับที่ขอ

### 4.3 ตัวอย่างกรณีมีคำเตือน (J5: ลด `VDD` เหลือ 6 V)

```bash
python src/jfet_analyzer.py --vdd 6 --no-show
```

```
Q-point  : IDQ = 2.000 mA | VGSQ = -2.000 V | VDSQ = 0.000 V
Region   : INVALID for the saturation model (VDS = 0.000 V < VGS - VP = 2.000 V, shortfall 2.000 V)
WARNING  : VDS <= 0 V - no drain-source headroom. The triple above is the saturation-model
           solution only; it is not a physical Q-point.
Status   : WARNING (exit 2)
```

ค่าสามค่ายังพิมพ์ออกมาเพื่อเทียบกับงานมือ แต่ `Status` ไม่ใช่ `OK` และกราฟมีแถบเตือนสีแดง

### 4.4 ตัวอย่างการเลือกช่วงที่พล็อต และเปลี่ยนที่อยู่ไฟล์กราฟ

```bash
python src/jfet_analyzer.py --no-show --out outputs/j5_vdd6.png
python src/jfet_analyzer.py --vgs-min -1 --vgs-max 0 --no-show
python src/jfet_analyzer.py --vgs-min -6 --vgs-max 0 --no-show     # ถูก clamp + WARNING
```

`--vgs-min/--vgs-max` เปลี่ยนเฉพาะ **หน้าต่างที่มองเห็นในกราฟ** ไม่เปลี่ยนผลคำนวณ และไม่เปลี่ยนขอบเขตแบบจำลอง (เส้นโค้งยังคำนวณบน `[VP, 0]` เต็มช่วงเสมอ) จุด Q จะถูกวาดเมื่ออยู่ในหน้าต่างเท่านั้น

### 4.5 ตัวอย่างกราฟที่โปรแกรมบันทึก (ไฟล์จริงใน `outputs/`)

![กราฟค่าเริ่มต้น J4](outputs/transfer_curve.png)

*J4 (ค่าเริ่มต้น): เส้นโค้ง Shockley (เขียว), เส้นโหลด self-bias `VGS = -ID*RS` (เส้นประ) และจุด Q ที่ `(2.000 mA, -2.000 V)` — แกน `VGS (V)` / `ID (mA)`*

![กรณี VDD = 6 V](outputs/j5_vdd6.png)

*J5 (`--vdd 6`): `VDSQ = 0.000 V` จึงไม่มี headroom ระบาย-ซอร์ส กราฟมีแถบ WARNING สีแดง ค่าสามค่าที่พิมพ์เป็นเพียงคำตอบของแบบจำลองอิ่มตัว*

![การ clamp หน้าต่างมุมมอง](outputs/j7_clamped.png)

*J7 (`--vgs-min -6 --vgs-max 0`): หน้าต่างถูก clamp เหลือ `[-4, 0] V` พร้อม WARNING แต่ตัวเลข Q-point ไม่เปลี่ยน*

![กฎการเลือกราก](outputs/j8_root_rule.png)

*J8 (`IDSS = 10 mA, RS = 4 kOhm`): ราก 0.730 และ 1.370 mA ต่ำกว่า `IDSS` ทั้งคู่ แต่ Q คือรากที่ให้ `VGS > VP` คือ `(0.730 mA, -2.919 V)`*

## 5. ธงคำสั่ง (Flags)

| ธง | ความหมาย | หน่วย | ค่าเริ่มต้น | เงื่อนไข |
|---|---|---|---|---|
| `--idss` | กระแสเดรนอิ่มตัว `IDSS` | mA | `8` | `> 0` |
| `--vp` | `VP = VGS(off)` | V | `-4` | `< 0` (ต้องติดลบ) |
| `--rs` | ความต้านทานซอร์ส `RS` | kOhm | `1` | `> 0` |
| `--rd` | ความต้านทานเดรน `RD` | kOhm | `2` | `>= 0` |
| `--vdd` | แหล่งจ่าย `VDD` | V | `15` | `> 0` |
| `--vgs-at` | พิมพ์ `ID` ที่ `VGS` นี้แล้วจบ (ระบุซ้ำได้) | V | — | `VP <= VGS <= 0` |
| `--vgs-min` | ขอบล่างของหน้าต่างที่พล็อต | V | `VP` | ถูก clamp เข้า `[VP, 0]` |
| `--vgs-max` | ขอบบนของหน้าต่างที่พล็อต | V | `0` | ถูก clamp เข้า `[VP, 0]` |
| `--out` | ที่อยู่ไฟล์กราฟ | path | `outputs/transfer_curve.png` | เขียนได้ |
| `--no-show` | บันทึกอย่างเดียว ไม่เปิดหน้าต่างกราฟ | — | ปิด | — |

ค่าติดลบเขียนได้ทั้ง `--vp -4` และ `--vp=-4` ดูรายละเอียดทั้งหมดด้วย `python src/jfet_analyzer.py --help`

## 6. รหัสออก (Exit codes)

| รหัส | ความหมาย |
|---|---|
| `0` | รันสำเร็จ ผ่านการตรวจของแบบจำลองทุกข้อ |
| `2` | รันได้แต่มี WARNING อย่างน้อยหนึ่งข้อ (ช่วงการทำงานไม่ถูกต้อง หรือ view window ถูก clamp) |
| `1` | อินพุตผิด หรือเขียนกราฟไม่ได้ — ไม่มี Q-point และไม่มีกราฟ |

หมายเหตุ: `argparse` ปกติออกด้วยรหัส 2 เมื่อ syntax ผิด ซึ่งจะชนกับรหัส WARNING โปรแกรมนี้จึงใช้ parser subclass ที่ให้รหัส 1 แทน

## 7. คำเตือนและข้อผิดพลาด

| รหัส | เงื่อนไข | ผลลัพธ์ |
|---|---|---|
| W1 | หน้าต่างที่ขอหลุดออกนอก `[VP, 0]` | clamp แล้วเตือน พร้อมบอกช่วงที่ขอ/ที่ใช้จริง (exit 2) |
| W2 | `VDS <= 0` | ไม่มี headroom ระบาย-ซอร์ส; ค่าสามค่าเป็นเพียงคำตอบของแบบจำลอง (exit 2) |
| W3 | `VDS < VGS - VP` (แต่ `VDS > 0`) | อุปกรณ์อยู่ในย่านโอห์มมิก พร้อมส่วนที่ขาดเป็นโวลต์ (exit 2) |
| W4 | หน้าต่างว่างหลัง clamp (เช่น `0..1`) | ถอยไปใช้ช่วงเต็ม `[VP, 0]` (exit 2) |
| E1–E5 | `IDSS <= 0`, `VP >= 0`, `RS <= 0`, `RD < 0`, `VDD <= 0` | error รายบรรทัดพร้อมค่าที่ผิดและวิธีแก้ (exit 1) |
| E6 | `--vgs-at` อยู่นอก `[VP, 0]` | error ว่านอกแบบจำลอง (exit 1) |
| E7 | `--vgs-min >= --vgs-max` | error หน้าต่างว่าง (exit 1) |
| E8 | เขียนไฟล์กราฟไม่ได้ | error พร้อม path และ OS error (exit 1) — บันทึกกราฟเกิด **ก่อน** พิมพ์ผล จึงไม่มี `OK` หลอก |
| E9 | อาร์กิวเมนต์ไม่ใช่ตัวเลข | parser error (exit 1) |

## 8. โครงสร้างโปรเจกต์

```
jfet-analyzer/
├── README.md
├── .gitignore
├── src/
│   ├── jfet_model.py      # สมการ Shockley + สุ่มเส้นโค้ง (import math เท่านั้น)
│   ├── self_bias.py       # สมการกำลังสอง, กฎการเลือกราก, VDS, ตรวจ saturation
│   └── jfet_analyzer.py   # CLI, ตรวจอินพุต, พิมพ์ผล, พล็อต, รหัสออก
├── docs/
│   ├── ideas.md           # แนวคิดก่อนใช้ AI + AI review
│   ├── design.md          # สเปกที่ได้รับอนุมัติ (Requirements, AC, Contract, Diagram)
│   └── validation.md      # ผลรันจริง J1–J8 เทียบค่ามือ
└── outputs/
    ├── transfer_curve.png # กราฟค่าเริ่มต้น (J4)
    ├── j5_vdd6.png        # ตัวอย่างกรณี WARNING
    ├── j7_clamped.png     # ตัวอย่างการ clamp หน้าต่าง
    └── j8_root_rule.png   # ตัวอย่างการเลือกรากเมื่อทั้งสองรากต่ำกว่า IDSS
```

โมดูลคำนวณ (`jfet_model.py`, `self_bias.py`) เป็นฟังก์ชันบริสุทธิ์ ไม่ทำ I/O ไม่มี global state และไม่ import matplotlib/argparse

## 9. การตรวจสอบ (Validation)

`docs/validation.md` บันทึกการรันจริง 9 แถว (J1–J8 โดย J6 แยกเป็น 2 กรณี) ในรูปแบบ Input → Expected → Observed → PASS/FAIL ด้วยเกณฑ์ ±0.01 mA / ±0.01 V พร้อมการแทนค่าในสมการด้วยมือ 1 กรณี Transfer (J3) และ 1 กรณี Self-Bias (J4)

คำสั่งที่ใช้ตรวจซ้ำได้ทันที:

```bash
python src/jfet_analyzer.py --vgs-at 0 --no-show
python src/jfet_analyzer.py --vgs-at -4 --no-show
python src/jfet_analyzer.py --vgs-at -2 --no-show
python src/jfet_analyzer.py --no-show
python src/jfet_analyzer.py --vdd 6 --no-show
python src/jfet_analyzer.py --vp 4 --no-show
python src/jfet_analyzer.py --vgs-at 0.5 --no-show
python src/jfet_analyzer.py --vgs-min -6 --vgs-max 0 --no-show
python src/jfet_analyzer.py --idss 10 --vp -4 --rs 4 --rd 2 --vdd 20 --no-show
```

เอาต์พุตไม่มี timestamp และไม่มีค่าสุ่ม (เส้นโค้งคำนวณแบบกำหนดได้ 201 จุด) การรันด้วยอินพุตเดิมจึงได้ผลและไฟล์เดิมทุกครั้ง

## 10. ทบทวนตัวเองก่อนส่ง (Self-review)

**1) ข้อเสนอใดของโปรเจกต์ที่นักศึกษาคิดเองก่อนใช้ AI?**

ก่อนเปิด AI ผมเขียน `docs/ideas.md` หัวข้อ *Before AI* เอง: ระบุผู้ใช้ (นักศึกษาที่ตรวจวงจร/คำนวณมือ JFET), ปัญหา (แก้สมการกำลังสองคู่กับ `VGS = -ID*RS` และตรวจขอบเขตฟิสิกส์หลายจุด ทำให้พลาดเครื่องหมายลบของ `VP`, หน่วยปนกัน หรือเลือกรากผิด), ขอบเขตงาน (Transfer Curve + Self-Bias Q-point แบบ DC), รายการฟีเจอร์ขั้นต่ำ 4 ข้อ (ตรวจอินพุต, พล็อต Transfer พร้อมหน่วย, หา Q-point พร้อมตรวจ `VDS >= VGS - VP`, บันทึกผลลง `validation.md`) และ Out-of-Scope (AC, MOSFET, P-channel, web app, ngspice) สิ่งที่ AI เสนอเพิ่มภายหลังและผมเลือกเองคือ CLI flags + ค่าเริ่มต้น + `--no-show`, การแสดงสมการกำลังสอง/รากทั้งสอง, และเคสตรวจ J7–J8 (บันทึกไว้ในหัวข้อ *AI Review* ของไฟล์เดียวกัน)

**2) ฟังก์ชัน Python ใดรับพารามิเตอร์ JFET และคืนผลอะไร?**

| ฟังก์ชัน | รับ | คืน |
|---|---|---|
| `jfet_model.shockley_id(vgs_v, idss_ma, vp_v)` | `VGS`, `IDSS`, `VP` | `ID` (mA); `0.0` เมื่อ `VGS <= VP`; โยน `ValueError` เมื่อ `VGS > 0` |
| `jfet_model.transfer_curve(idss_ma, vp_v, n_points=201)` | `IDSS`, `VP`, จำนวนจุด | ลิสต์ `VGS` และลิสต์ `ID` บน `[VP, 0]` |
| `self_bias.solve_self_bias(idss_ma, vp_v, rs_kohm)` | `IDSS`, `VP`, `RS` | `SelfBiasSolution` (สัมประสิทธิ์ `a,b,c`, รากทั้งสอง, รากที่ใช้, รากที่ตัด, `VGSQ`) |
| `self_bias.drain_source_voltage(vdd_v, id_ma, rd_kohm, rs_kohm)` | `VDD`, `IDQ`, `RD`, `RS` | `VDSQ` (V) |
| `self_bias.check_saturation(vgs_v, vds_v, vp_v)` | `VGSQ`, `VDSQ`, `VP` | `RegionCheck` (`is_saturation`, `VGS-VP`, margin/ส่วนที่ขาด, `VDS`) |

**3) เพราะเหตุใดจึงใช้สมการ Shockley ไม่ได้ในทุกสภาวะ?**

เพราะ Shockley เป็นแบบจำลองย่าน **saturation** เท่านั้น ต้องมี `VDS >= VGS - VP` ด้วย ถ้า `VDS` ต่ำกว่านั้นอุปกรณ์อยู่ในย่าน **โอห์มมิก (triode)** ซึ่งกระแสถูกจำกัดด้วย `VDS` ไม่ใช่แค่ `VGS` สมการกำลังสองจึงให้ค่าที่ไม่ใช่ Q-point จริง (J5: `VDD = 6 V` ให้ `VDSQ = 0.000 V` และขาดอยู่ `2.000 V`) นอกจากนี้ยังมีสภาวะที่แบบจำลองไม่ครอบคลุมเลย: `VGS <= VP` (cutoff, `ID = 0`) และ `VGS > 0` (เกตไบแอสไปข้างหน้า) โปรแกรมจึงแยก cutoff ออกเป็นกรณีพิเศษ ปฏิเสธ `VGS > 0` และบังคับตรวจเงื่อนไข saturation ทุกครั้ง โดยปิดไม่ได้

**4) รู้ได้อย่างไรว่าคำตอบ Self-Bias เป็น Physical Root?**

เพราะเลือกรากจาก **ช่วงฟิสิกส์** ไม่ใช่จากค่าที่คำนวณได้ ให้ `f(ID) = IDSS*(1 - k*ID)^2 - ID` โดย `k = RS/|VP|`

- `f(0) = IDSS > 0`
- `f(1/k) = -1/k < 0`
- `f` เป็นพาราโบลาคว่ำ (`IDSS*k^2 > 0`)

ดังนั้นมีรากเดียวในช่วง `(0, 1/k)` และอีกรากอยู่เหนือ `1/k` เสมอ เนื่องจาก `VGS = -ID*RS` ช่วง `(0, |VP|/RS)` จึงเท่ากับ `(VP, 0)` พอดี — รากที่อยู่ในช่วงนี้คือรากที่ทำให้ `VGS` อยู่ในย่านแบบจำลอง และอีกรากให้ `VGS < VP` (ฝั่ง cutoff) ตัวอย่าง J8 ยืนยันว่าการเทียบกับ `IDSS` ใช้ไม่ได้: ราก 0.730 mA และ 1.370 mA ต่ำกว่า `IDSS = 10 mA` ทั้งคู่ แต่ราก 1.370 mA ให้ `VGS = -5.481 V < VP = -4 V` จึงถูกตัด โปรแกรมจึงพิมพ์เหตุผลเป็น `VGS < VP, cutoff side`

**5) Acceptance Criteria ข้อไหนตรวจได้จากหลักฐานใด?**

| AC | สิ่งที่ตรวจ | หลักฐาน |
|---|---|---|
| AC-01 | `--vgs-at 0` → `8.000 mA`, ไม่มีกราฟ, exit 0 | `validation.md` แถว J1 (stdout จริง) |
| AC-02 | `--vgs-at -4` → `0.000 mA` (cutoff), exit 0 | แถว J2 |
| AC-03 | `--vgs-at -2` → `2.000 mA`, exit 0 | แถว J3 + การแทนค่าในสมการ §3 |
| AC-04 | ค่าเริ่มต้น → `2.000 mA / -2.000 V / 9.000 V`, margin `7.000 V`, exit 0 | แถว J4 + `outputs/transfer_curve.png` (จุด Q บนเส้นโหลด) |
| AC-05 | `--vdd 6` → `VDSQ = 0.000 V`, ขาด `2.000 V`, WARNING, exit 2 | แถว J5 + `outputs/j5_vdd6.png` (แถบเตือนสีแดง) |
| AC-06 | `--vp 4` → error แนะนำ `-4`, exit 1 | แถว J6a |
| AC-07 | `--vgs-at 0.5` → error นอกแบบจำลอง, exit 1 | แถว J6b |
| AC-08 | `--vgs-min -6 --vgs-max 0` → clamp `[-4, 0]` + W1, exit 2 | แถว J7 + `outputs/j7_clamped.png` |
| AC-09 | `--idss 10 --vp -4 --rs 4 --rd 2 --vdd 20` → `0.730 / -2.919 / 15.621`, รากที่ตัด `1.370 mA`, exit 0 | แถว J8 + `outputs/j8_root_rule.png` + เหตุผลการเลือกรากใน §5 ของ `validation.md` |
