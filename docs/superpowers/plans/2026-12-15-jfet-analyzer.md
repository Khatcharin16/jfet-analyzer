# JFET Analyzer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** สร้าง CLI Python ที่คำนวณ transfer characteristic และ self-bias Q-point ของ N-channel JFET พร้อมกราฟ หน่วยชัดเจน และคำเตือนเมื่อแบบจำลองใช้ไม่ได้

**Architecture:** แยกโมดูลคำนวณบริสุทธิ์ (`jfet_model.py`, `self_bias.py`) ออกจาก CLI/พล็อต (`jfet_analyzer.py`) โดย CLI ทำ parse → validate → compute → save PNG → print block ตามลำดับ

**Tech Stack:** Python 3.10.11, matplotlib 3.10.9, stdlib (`argparse`, `dataclasses`, `math`)

**Spec:** `docs/design.md` (อนุมัติโดย คัชรินทร์ ดวงนิล, 15/12/2026)

## Global Constraints

- หน่วยเดียวทั้งระบบ: กระแส mA, แรงดัน V, ความต้านทาน kΩ; ตัวเลขล้วน ไม่รับ suffix
- เอาต์พุตคอนโซลเป็น ASCII (`kOhm` ไม่ใช่ `Ω`); แสดงทศนิยม 3 ตำแหน่ง
- รหัสออก: `0` ปกติ, `2` มี WARNING, `1` อินพุต/แบบจำลองผิด; argparse error ต้อง exit 1
- บันทึก PNG ก่อนพิมพ์บล็อกผลลัพธ์ (E8 ต้องไม่มี `OK` หลุดออกมา)
- โหมด `--vgs-at` ไม่คำนวณ self-bias และไม่เขียนกราฟ
- ไม่ใช้ unit-test framework (ข้อกำหนดของแล็บ); การตรวจคือรันคำสั่งจริงตาม `docs/design.md` §7 และ §11
- ไฟล์คำนวณ import เฉพาะ `math`/`dataclasses`; matplotlib/argparse อยู่ใน CLI เท่านั้น

## Review Focus

1. ค่าติดลบของธง (`--vp -4`) ต้องไม่ถูก argparse มองเป็น option — ทดสอบใน Task 1
2. `VGS` ที่ขอบพอดี (`VP` และ `0`) ต้องไม่ผิดพลาดเรื่อง floating point — ทดสอบใน Task 1 (J1, J2)
3. `--vgs-at` หลายค่า ต้องพิมพ์ตามลำดับที่ขอและไม่ซ้ำ/ไม่สลับ — ทดสอบใน Task 1
4. หน้าต่างที่แตะขอบเดียว (`0..1`) ต้องได้ W4 fallback ไม่ใช่ E7 และไม่เกิดกราฟว่าง — ทดสอบใน Task 2
5. `--out` ที่เขียนไม่ได้ ต้อง exit 1 โดยไม่พิมพ์บรรทัดผลลัพธ์ — ทดสอบใน Task 2

---

### Task 1: Transfer model + `--vgs-at` query mode

**Files:**
- Create: `src/jfet_model.py`
- Create: `src/jfet_analyzer.py`

**Interfaces:**
- Consumes: ไม่มี
- Produces:
  - `shockley_id(vgs_v: float, idss_ma: float, vp_v: float) -> float`
  - `transfer_curve(idss_ma: float, vp_v: float, n_points: int = 201) -> tuple[list[float], list[float]]`
  - `build_parser() -> argparse.ArgumentParser`
  - `validate(ns: argparse.Namespace) -> list[str]`
  - `main(argv: list[str] | None = None) -> int`

- [ ] **Step 1: Verify red**

Run: `python src/jfet_analyzer.py --vgs-at 0`
Expected: Python error ว่าไม่พบไฟล์ `src/jfet_analyzer.py`

- [ ] **Step 2: Implement `src/jfet_model.py`**

`shockley_id`: คืน `0.0` เมื่อ `vgs_v <= vp_v`; โยน `ValueError("VGS > 0 is outside the model")` เมื่อ `vgs_v > 0`; มิฉะนั้นคืน `idss_ma * (1 - vgs_v/vp_v)**2`
`transfer_curve`: สุ่ม `n_points` ค่าในช่วง `[vp_v, 0.0]` (รวมขอบทั้งสอง) แล้วคืนลิสต์ VGS กับ ID

- [ ] **Step 3: Implement CLI skeleton ใน `src/jfet_analyzer.py`**

- parser subclass ที่ override `error()` ให้พิมพ์ usage ทาง stderr แล้ว `SystemExit(1)`
- flags: `--idss` (float, default 8), `--vp` (float, default -4), `--vgs-at` (float, `action="append"`, default None)
- `validate`: E1 `idss <= 0`; E2 `vp >= 0` (ข้อความแนะนำ `-abs(vp)`); E6 `vgs_at` อยู่นอก `[vp, 0]`
- `main`: parse → validate (พิมพ์ทุก error ทาง stderr, คืน 1) → ถ้ามี `--vgs-at` พิมพ์บรรทัด `Transfer : ...` ตามด้วย `Query    : VGS = x.xxx V -> ID = y.yyy mA` ต่อจุด แล้วคืน 0 (ไม่แตะกราฟ)
- บรรทัด `Transfer :` ใช้รูปแบบ `ID = {idss:.3f}*(1 - VGS/({vp:.3f}))^2  [mA],  {vp:.3f} <= VGS <= 0 V`

- [ ] **Step 4: Verify green**

Run และต้องได้ผลตามนี้ (exit 0):
```
python src/jfet_analyzer.py --vgs-at 0
Query    : VGS = 0.000 V -> ID = 8.000 mA

python src/jfet_analyzer.py --vgs-at -4
Query    : VGS = -4.000 V -> ID = 0.000 mA

python src/jfet_analyzer.py --vgs-at -2
Query    : VGS = -2.000 V -> ID = 2.000 mA

python src/jfet_analyzer.py --vgs-at -2 --vgs-at 0
Query    : VGS = -2.000 V -> ID = 2.000 mA
Query    : VGS = 0.000 V -> ID = 8.000 mA

python src/jfet_analyzer.py --idss 12 --vgs-at 0
Query    : VGS = 0.000 V -> ID = 12.000 mA
```

Run และต้องได้ (exit 1, ไม่มีบรรทัด Query):
```
python src/jfet_analyzer.py --vp 4        # error แนะนำ -4.000
python src/jfet_analyzer.py --vgs-at 0.5  # error VGS > 0 อยู่นอกแบบจำลอง
```

- [ ] **Step 5: Commit**

```bash
git add src/jfet_model.py src/jfet_analyzer.py
git commit -m "feat: add JFET transfer model and --vgs-at query mode"
```

---

### Task 2: Transfer plot + view window

**Files:**
- Modify: `src/jfet_analyzer.py`

**Interfaces:**
- Consumes: `transfer_curve`, `build_parser`, `validate` จาก Task 1
- Produces: `plot_curve(idss_ma: float, vp_v: float, vgs_lo: float, vgs_hi: float, out_path: Path, show: bool, warning: str | None = None) -> Path`

- [ ] **Step 1: Verify red**

Run: `python src/jfet_analyzer.py --no-show` แล้วตรวจ `Test-Path outputs/transfer_curve.png`
Expected: ไม่มีไฟล์กราฟ (Task 1 ยังไม่สร้าง)

- [ ] **Step 2: Implement plot + window logic**

- flags เพิ่ม: `--vgs-min` (default None → ใช้ `vp`), `--vgs-max` (default None → ใช้ `0.0`), `--out` (default `outputs/transfer_curve.png`), `--no-show` (`action="store_true"`)
- ลำดับหน้าต่าง: E7 เมื่อค่าที่resolveได้ `lo >= hi` → clamp เข้า `[vp, 0]` → ถ้า `hi - lo <= 1e-12` เป็น W4 (fallback `[vp, 0]`) → มิฉะนั้น W1 ถ้าขอบถูกเลื่อน
- `plot_curve`: ถ้า `--no-show` เรียก `matplotlib.use("Agg")` ก่อน import pyplot; วาดเส้นโค้ง 201 จุด, แกน `VGS (V)` / `ID (mA)`, ylim `0..1.05*idss`, grid, legend, title ที่มี IDSS/VP, แถบแดงถ้ามี warning; `mkdir(parents=True)` แล้ว `savefig`; `show()` เมื่อไม่ใช่ `--no-show`
- `main` (โหมดปกติ): คำนวณหน้าต่าง → `plot_curve` (บันทึกก่อน) → พิมพ์ `Transfer : ...` และ `Plot     : <posix path>` → คืน 0 หรือ 2 ตาม warning
- ถ้า save ผิดพลาด: พิมพ์ `error: cannot write plot to <path>: <exc>` ทาง stderr, คืน 1, ไม่พิมพ์บรรทัด Transfer/Plot

- [ ] **Step 3: Verify green**

Run:
```
python src/jfet_analyzer.py --no-show
Test-Path outputs/transfer_curve.png        # True
python src/jfet_analyzer.py --vgs-min -6 --vgs-max 0 --no-show
# WARNING clamp + exit 2
python src/jfet_analyzer.py --vgs-min 0 --vgs-max 1 --no-show
# WARNING W4 fallback + exit 2
python src/jfet_analyzer.py --out docs/ideas.md/x.png --no-show
# error, exit 1, ไม่มีบรรทัด Transfer
```
ตรวจด้วยตาว่า PNG มีแกน `VGS (V)`, `ID (mA)` และเส้นโค้งจาก -4 ถึง 0 V

- [ ] **Step 4: Commit**

```bash
git add src/jfet_analyzer.py outputs/transfer_curve.png
git commit -m "feat: add labeled transfer curve plot with view window"
```

---

### Task 3: Self-bias solver + region check

**Files:**
- Create: `src/self_bias.py`
- Modify: `src/jfet_analyzer.py`

**Interfaces:**
- Consumes: `shockley_id`, `plot_curve`
- Produces:
  - `SelfBiasSolution(k_per_ma, a, b, c, roots_ma, id_ma, vgs_v, rejected_ma, rejected_vgs_v)`
  - `RegionCheck(is_saturation, vgs_minus_vp_v, margin_v, vds_v)`
  - `solve_self_bias(idss_ma, vp_v, rs_kohm) -> SelfBiasSolution`
  - `drain_source_voltage(vdd_v, id_ma, rd_kohm, rs_kohm) -> float`
  - `check_saturation(vgs_v, vds_v, vp_v) -> RegionCheck`

- [ ] **Step 1: Implement quadratic + root rule**

`k = rs/abs(vp)`, `a = idss*k^2`, `b = -(2*idss*k + 1)`, `c = idss`; รากจากสูตร; เลือกรากที่ `0 <= ID <= min(idss, abs(vp)/rs)` (tolerance `1e-9`); อีกรากคือรากที่ถูกตัด พร้อม `VGS = -ID*rs`

- [ ] **Step 2: Implement region check + output block**

`VDS = VDD - IDQ*(RD+RS)`; `VGS - VP = abs(VP) - IDQ*RS`; margin = `VDS - (VGS-VP)`; W2/W3 รวมเป็น WARNING เดียว; พิมพ์บล็อกตาม `docs/design.md` §4.1/§4.2 (Inputs, Transfer, Quadratic, Roots, Q-point, Region, WARNING, Status, Plot)

- [ ] **Step 3: Add Q marker + load line to plot**

เส้นโหลด `VGS = -ID*RS` (เส้นประ) และจุด Q พร้อมคำกำกับเมื่ออยู่ในหน้าต่าง

- [ ] **Step 4: Verify green (J4, J5, J6a, J8)**

```
python src/jfet_analyzer.py                    # 2.000 / -2.000 / 9.000, exit 0
python src/jfet_analyzer.py --vdd 6            # VDSQ 0.000, WARNING, exit 2
python src/jfet_analyzer.py --vp 4             # error, exit 1
python src/jfet_analyzer.py --idss 10 --vp -4 --rs 4 --rd 2 --vdd 20
# 0.730 / -2.919 / 15.621, rejected 1.370 mA, exit 0
```

- [ ] **Step 5: Commit**

```bash
git add src/self_bias.py src/jfet_analyzer.py outputs/transfer_curve.png
git commit -m "feat: add self-bias Q-point solver and region warnings"
```

---

### Task 4: Validation record + README

**Files:**
- Create: `docs/validation.md`
- Create: `README.md`
- Create: `.gitignore`

**Interfaces:**
- Consumes: ผลรันจริงจาก Task 1–3
- Produces: ตาราง J1–J8 (Case/Command/Expected/Observed/PASS-FAIL), วิธีติดตั้ง/รัน, รหัสออก, ขอบเขตแบบจำลอง

- [ ] **Step 1: รันทุกเคสและคัดลอกผลจริงลง `docs/validation.md`**

ห้ามคัดค่าจากกราฟหรือจากแผน; ต้องเป็น stdout จริง พร้อม exit code และค่าความคลาดเคลื่อน ±0.01 mA / ±0.01 V

- [ ] **Step 2: เขียน README + .gitignore**

README: วิธีติดตั้ง (`python -m pip install matplotlib`), คำสั่งรันตัวอย่าง, ตัวอย่าง output, ตารางรหัสออก, ขอบเขต/ข้อจำกัดแบบจำลอง
`.gitignore`: `__pycache__/`, `*.pyc`

- [ ] **Step 3: ตรวจ Definition of Done ของใบงาน**

`git status` สะอาด, `python src/jfet_analyzer.py --no-show` รันได้, `docs/validation.md` ≥ 4 แถว (มี J1–J8), กราฟมีหน่วย

- [ ] **Step 4: Commit (ขั้นสุดท้ายสำหรับส่ง)**

```bash
git add .
git commit -m "lab5: jfet analyzer with validation record"
git rev-parse HEAD
```

Push และส่ง URL + SHA ตาม Step 8 ของใบงาน (ผู้เรียนเป็นผู้ทำ)
