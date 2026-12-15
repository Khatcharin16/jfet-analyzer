# Validation Record — JFET Analyzer

**รายวิชา:** ENG29 2121 · Lab 05
**วันที่รัน:** 15 ธันวาคม 2026
**อ้างอิงสเปก:** `docs/design.md` §7 (Acceptance Criteria) และ §11 (แผนการตรวจสอบ)

## 1. วิธีบันทึก

ทุกแถวในตารางด้านล่างมาจากการรันคำสั่งจริงบนเครื่องของนักศึกษา แล้วคัดลอกตัวเลขจาก **stdout** (ไม่ใช่จากการอ่านกราฟ) พร้อมรหัสออกจริงจาก `$LASTEXITCODE`

- เกณฑ์ผ่าน: ผลต่างจากค่าคำนวณมือต้องไม่เกิน **±0.01 mA** (กระแส) และ **±0.01 V** (แรงดัน)
- ค่าเริ่มต้นของโปรแกรมคือ `IDSS = 8 mA, VP = -4 V, RS = 1 kOhm, RD = 2 kOhm, VDD = 15 V` (ตรงกับ J4)
- รันด้วย `--no-show` เพื่อไม่เปิดหน้าต่างกราฟ (โปรแกรมยังบันทึก PNG ตามปกติ)
- รหัสออก: `0` ปกติ, `2` มี WARNING, `1` อินพุต/แบบจำลองผิด

**สภาพแวดล้อมที่รัน:** Windows 10 (10.0.26200), Python 3.10.11, matplotlib 3.10.9

## 2. ตารางผลการตรวจสอบ

| Case | คำสั่ง (Input) | ค่าที่คำนวณมือ (Expected) | ค่าที่สังเกตได้ (Observed) | PASS/FAIL |
|---|---|---|---|---|
| **J1** | `python src/jfet_analyzer.py --vgs-at 0 --no-show` | ที่ `VGS = 0` ต้องได้ `ID = IDSS = 8.000 mA` | `VGS = 0.000 V -> ID = 8.000 mA`; ไม่มีกราฟ; exit 0 | **PASS** |
| **J2** | `python src/jfet_analyzer.py --vgs-at -4 --no-show` | ที่ `VGS = VP = -4.000 V` เป็น cutoff → `ID = 0.000 mA` | `VGS = -4.000 V -> ID = 0.000 mA`; ไม่มีกราฟ; exit 0 | **PASS** |
| **J3** | `python src/jfet_analyzer.py --vgs-at -2 --no-show` | `8*(1 - (-2)/(-4))^2 = 2.000 mA` | `VGS = -2.000 V -> ID = 2.000 mA`; ไม่มีกราฟ; exit 0 | **PASS** |
| **J4** | `python src/jfet_analyzer.py --no-show` | `IDQ = 2.000 mA`, `VGSQ = -2.000 V`, `VDSQ = 9.000 V`; รากที่ตัด `8.000 mA`; margin `7.000 V` | `IDQ = 2.000 mA \| VGSQ = -2.000 V \| VDSQ = 9.000 V`; `Quadratic: 0.500*ID^2 - 5.000*ID + 8.000 = 0`; roots `2.000` (valid) / `8.000` (rejected, `VGS = -8.000 V < VP`); `saturation ... margin 7.000 V`; exit 0 | **PASS** |
| **J5** | `python src/jfet_analyzer.py --vdd 6 --no-show` | `VDSQ = 6 - 2*(2+1) = 0.000 V`; `VGS - VP = 2.000 V`; ขาด `2.000 V`; ต้องมี WARNING; exit 2 | `VDSQ = 0.000 V`; `INVALID for the saturation model (... shortfall 2.000 V)`; `WARNING : VDS <= 0 V - no drain-source headroom ...`; `Status : WARNING (exit 2)`; exit 2 | **PASS** |
| **J6a** | `python src/jfet_analyzer.py --vp 4 --no-show` | ต้องปฏิเสธ `VP >= 0` พร้อมแนะนำค่าติดลบ; ไม่มี Q-point; exit 1 | `error: VP must be negative for an N-channel JFET (got 4); did you mean -4.000?`; ไม่มี Q-point/กราฟ; exit 1 | **PASS** |
| **J6b** | `python src/jfet_analyzer.py --vgs-at 0.5 --no-show` | `VGS > 0` อยู่นอกแบบจำลอง → error; exit 1 | `error: VGS = 0.500 V is outside the model (-4.000 <= VGS <= 0 V)`; exit 1 | **PASS** |
| **J7** | `python src/jfet_analyzer.py --vgs-min -6 --vgs-max 0 --no-show` | หน้าต่างถูก clamp เป็น `[-4.000, 0.000] V`; กราฟยังถูกเขียน; WARNING; exit 2 | `WARNING : view window clamped to [-4.000, 0.000] V (requested [-6.000, 0.000] V)`; `Plot : outputs/transfer_curve.png`; exit 2 | **PASS** |
| **J8** | `python src/jfet_analyzer.py --idss 10 --vp -4 --rs 4 --rd 2 --vdd 20 --no-show` | `IDQ = 0.730 mA`, `VGSQ = -2.919 V`, `VDSQ = 15.621 V`; รากที่ตัด `1.370 mA` (`VGS = -5.481 V < VP`); exit 0 | `0.730 mA (valid) \| 1.370 mA (rejected: VGS = -5.481 V < VP = -4.000 V, cutoff side)`; `IDQ = 0.730 mA \| VGSQ = -2.919 V \| VDSQ = 15.621 V`; `saturation ... margin 14.540 V`; exit 0 | **PASS** |

## 3. การคำนวณมือ — Transfer Model (J3)

สมการ Shockley ของ N-channel JFET (`VP < 0`):

```
ID = IDSS * (1 - VGS/VP)^2
```

แทนค่า `IDSS = 8 mA`, `VP = -4 V`, `VGS = -2 V`:

```
ID = 8 * (1 - (-2)/(-4))^2
   = 8 * (1 - 0.5)^2
   = 8 * 0.25
   = 2.000 mA
```

โปรแกรมพิมพ์ `VGS = -2.000 V -> ID = 2.000 mA` → ตรงกับมือ (ผลต่าง 0.000 mA)

ตรวจที่ขอบทั้งสอง: `VGS = 0` → `8 * (1 - 0)^2 = 8.000 mA` (J1) และ `VGS = -4 = VP` → `8 * (1 - 1)^2 = 0.000 mA` (J2) โดยโปรแกรมใช้เงื่อนไข `VGS <= VP` เป็น cutoff

## 4. การคำนวณมือ — Self-Bias Q-point (J4) และการเลือกราก

วงจร self-bias กำหนด `VGS = -ID * RS` แทนลงใน Shockley:

```
ID = 8 * (1 - (-ID*1)/(-4))^2
   = 8 * (1 - ID/4)^2
```

กระจาย:

```
ID = 8 * (1 - 0.5*ID + ID^2/16)
ID = 8 - 4*ID + 0.5*ID^2
0.5*ID^2 - 5*ID + 8 = 0
```

แก้สมการกำลังสอง:

```
ID = [5 ± sqrt(25 - 4*0.5*8)] / (2*0.5)
   = [5 ± sqrt(9)] / 1
   = 5 ± 3
ID = 2.000 mA  หรือ  ID = 8.000 mA
```

**การเลือกรากทางฟิสิกส์:** รากใช้ได้ต้องทำให้ `VGS` อยู่ในย่านแบบจำลอง `VP < VGS < 0` นั่นคือ `0 < ID < |VP|/RS = 4 mA`

- ราก `2.000 mA` → `VGS = -(2.000)(1) = -2.000 V` อยู่ใน `(-4, 0)` → **รับ**
- ราก `8.000 mA` → `VGS = -(8.000)(1) = -8.000 V` ซึ่ง `< VP = -4 V` (ฝั่ง cutoff) → **ตัด**

จากนั้นคำนวณแรงดันเดรน-ซอร์สและช่วงการทำงาน:

```
VDSQ = VDD - IDQ*(RD + RS) = 15 - 2.000*(2 + 1) = 9.000 V
VGS - VP = -2.000 - (-4.000) = 2.000 V
VDSQ = 9.000 V >= 2.000 V  →  saturation, margin = 9.000 - 2.000 = 7.000 V
```

โปรแกรมรายงาน `2.000 mA / -2.000 V / 9.000 V`, margin `7.000 V`, `Status : OK`, exit 0 → ตรงกับมือทุกค่า

## 5. J8 — ทำไมเกณฑ์ "รากที่ถูกตัดต้องมี ID > IDSS" ใช้ไม่ได้

เคส J8 (`IDSS = 10 mA`, `VP = -4 V`, `RS = 4 kOhm`) ให้ `k = RS/|VP| = 1`:

```
10*ID^2 - 21*ID + 10 = 0
ID = [21 ± sqrt(441 - 400)] / 20 = [21 ± 6.403] / 20
ID = 0.730 mA  หรือ  ID = 1.370 mA
```

ขีดจำกัดทางฟิสิกส์คือ `|VP|/RS = 1.000 mA`

- `0.730 mA` ให้ `VGS = -2.919 V` อยู่ใน `(-4, 0)` → **รับ**
- `1.370 mA` ให้ `VGS = -5.481 V < VP` → **ตัด**

ทั้งสองรากมีค่าต่ำกว่า `IDSS = 10 mA` ทั้งคู่ ดังนั้นเกณฑ์ "ตัดรากที่มี `ID > IDSS`" จะไม่ตัดรากใดเลยและเลือกผิด เกณฑ์ที่ถูกต้องคือ **ตำแหน่งของ `VGS` เทียบกับ `VP`** ตามที่โปรแกรมใช้ (`VGS < VP` = ฝั่ง cutoff)

```
VDSQ = 20 - 0.730*(2 + 4) = 15.621 V
VGS - VP = -2.919 + 4.000 = 1.081 V <= 15.621 V → saturation
```

## 6. J5 — ตรวจว่าสมการ Shockley ใช้ได้หรือไม่

เปลี่ยนเฉพาะ `VDD = 6 V` จาก J4: สมการกำลังสองและรากยังเหมือนเดิม (`IDQ = 2.000 mA`, `VGSQ = -2.000 V`) แต่

```
VDSQ = 6 - 2.000*(2 + 1) = 0.000 V
VGS - VP = 2.000 V
VDSQ = 0.000 V < 2.000 V → อยู่ในย่านโอห์มมิก (ส่วนที่ขาด 2.000 V)
```

โปรแกรมยังพิมพ์ค่าสามค่าให้เทียบกับมือ แต่ระบุชัดว่า `INVALID for the saturation model`, ขึ้น WARNING ว่าไม่มี headroom ระบาย-ซอร์ส, ใส่แถบเตือนสีแดงในกราฟ และออกด้วยรหัส 2 (ไม่ใช่ `OK`)

## 7. หลักฐานกราฟ

| ไฟล์ | มาจากคำสั่ง | สิ่งที่เห็น |
|---|---|---|
| `outputs/transfer_curve.png` | `python src/jfet_analyzer.py --no-show` (J4) | เส้นโค้ง Shockley, เส้นโหลด `VGS = -ID*RS`, จุด Q ที่ `(2.000 mA, -2.000 V)`, แกน `VGS (V)` / `ID (mA)` |
| `outputs/j5_vdd6.png` | `python src/jfet_analyzer.py --vdd 6 --no-show --out outputs/j5_vdd6.png` | เหมือน J4 แต่มีแถบ WARNING สีแดง (VDS <= 0) |
| `outputs/j7_clamped.png` | `python src/jfet_analyzer.py --vgs-min -6 --vgs-max 0 --no-show --out outputs/j7_clamped.png` | หน้าต่างถูก clamp และแถบ WARNING เรื่อง view window |
| `outputs/j8_root_rule.png` | `python src/jfet_analyzer.py --idss 10 --vp -4 --rs 4 --rd 2 --vdd 20 --no-show --out outputs/j8_root_rule.png` | จุด Q ที่ `(0.730 mA, -2.919 V)` ซึ่งเป็นรากฝั่ง `VGS > VP` |

กราฟเป็นภาพประกอบเท่านั้น ตัวเลขในตาราง §2 มาจาก stdout ทุกค่า

## 8. สรุป

- ผ่านครบ 9 แถว (J1–J8 รวม J6 แยกเป็น 2 กรณี) ตามเกณฑ์ ±0.01
- มี Transfer 1 เคส (J3) และ Self-Bias 1 เคส (J4) ที่แสดงการแทนค่าในสมการด้วยมือ พร้อมอธิบายการเลือกราก
- ไม่มีกรณี FAIL จึงไม่มีรอบแก้ไข
- รันซ้ำด้วยคำสั่งเดิมให้ผลเหมือนเดิมทุกครั้ง (ไม่มี timestamp หรือค่าสุ่มในเอาต์พุต)
