#!/usr/bin/env python3
"""Comprehensive 36-case stress test suite for latex_to_hwp_eq v3.9."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from latex_to_hwp_eq import estimate_equation_box, latex_to_hwp, lint_hwp_equation

STRESS_CASES = [
    r"x^2+ax-2",
    r"x^3y^2+3xy-2x^2",
    r"a^3-b^3=(a-b)^3+3ab(a-b)",
    r"x^3-\frac{1}{x^3}=\left(x-\frac{1}{x}\right)^3+3\left(x-\frac{1}{x}\right)",
    r"\frac{a^4+a^2b^2+b^4}{a^2+ab+b^2}=4",
    r"\overline{z+zi}=3+i",
    r"\overline{z_1}-\overline{z_2}=2+5i",
    r"x^2+(\sqrt{2}-\sqrt{3})x-\sqrt{6}=0",
    r"\frac{-b\pm\sqrt{b^2-4ac}}{2a}",
    r"\alpha<\gamma<\delta<\beta",
    r"\begin{cases} x^2+4xy+y^2=16 \\ x-y=2 \end{cases}",
    r"\begin{cases} 2x+1<a-x \\ x+4<3x+2a \end{cases}",
    r"A=\begin{pmatrix} 2 & 1 \\ 1 & 2 \end{pmatrix}",
    r"-\begin{pmatrix} 2 & 1 \\ 1 & 2 \end{pmatrix}-\begin{pmatrix} 1 & 0 \\ 0 & 1 \end{pmatrix}=\begin{pmatrix} -3 & -1 \\ -1 & -3 \end{pmatrix}",
    r"L(t)=2\{2(t-3)+(-t^2+6t)\}",
    r"a_{1}^2+a_{2}^2+\cdots+a_{10}^2=6-4i",
    r"\frac{x^6+x^5+x^4+x^3-x^2+x-1}{x^3}=a+b\sqrt{5}",
    r"P(x)=(x-1)^2Q_1(x)+R_1(x)",
    r"2\leq x\leq 5",
    r"x\neq 0",
    r"f(-2)=4a-2b+c<0",
    r"y=-x^2+6x=-(x-3)^2+9",
    r"3\cdot _{n}\mathrm{C}_{3}=4\cdot _{n}\mathrm{C}_{2}",
    r"\left(\frac{z}{5}\right)^{10}",
    r"x-4-\frac{1}{x}=0 \quad \therefore \; x-\frac{1}{x}=4",
    r"|x-1|+|x-2|<a",
    r"A^3-2A^2-6A+5E=(A+2E)(A^2-4A+3E)-A-E",
    r"\{(-1)^n\cdot\frac{a+b}{2}+(-1)^{n+1}\cdot\frac{a-b}{2}\}",
    r"B=\begin{bmatrix} 1 & -1 \\ 0 & 1 \end{bmatrix}",
    r"\omega^2+\omega+1=0",
    r"90^\circ",
    r"10\,\mathrm{cm}",
    r"19\,\mathrm{cm}^2",
    r"\alpha=2-3i",
    r"y=ax^2+bx+c",
    r"\mathrm{ABCD}",
]



EMPIRICAL_BOUNDS = [
    (r"90^\circ", 1000, 1400, 1700),
    (r"10\,\mathrm{cm}", 1000, 2450, 2750),
    (r"\mathrm{ABCD}", 1000, 2850, 3200),
    (r"\alpha=2-3i", 1000, 4200, 4800),
    (r"y=ax^2+bx+c", 1000, 6700, 7500),
    (r"x^2+(\sqrt{2}-\sqrt{3})x-\sqrt{6}=0", 1000, 12200, 13400),
    (r"(\sqrt{2}+1)x^2-x-(2+\sqrt{2})=0", 1000, 12600, 14000),
    (r"\alpha+\beta=(2+p)+(-3+q)i", 950, 9600, 10900),
    (r"y=-x^2+6x=-(x-3)^2+9", 950, 10400, 11800),
]

def main():
    failures = 0
    for idx, expr in enumerate(STRESS_CASES, 1):
        hwp = latex_to_hwp(expr)
        errs = lint_hwp_equation(hwp)
        w, h, bl = estimate_equation_box(hwp)
        if errs or w <= 0 or h <= 0:
            failures += 1
            print(f"[FAIL #{idx:02d}] {expr}\n  HWP: {hwp}\n  ERR: {errs}")
        else:
            if idx == 14 and h > 3200:
                failures += 1
                print(f"[FAIL #{idx:02d}] Multi-matrix height inflated: h={h}")
            if idx == 4 and w < 10000:
                failures += 1
                print(f"[FAIL #{idx:02d}] Multi-fraction width underestimated: w={w}")
            if idx == 31 and w > 1800:
                failures += 1
                print(f"[FAIL #{idx:02d}] 90^circ width inflated (double-counted): w={w}, hwp={hwp}")
            if idx == 34 and w < 3800:
                failures += 1
                print(f"[FAIL #{idx:02d}] alpha=2-3i too narrow (risks overlap): w={w}")
            if idx == 36 and w < 2850:
                failures += 1
                print(f"[FAIL #{idx:02d}] ABCD uppercase width too narrow: w={w}")
            if idx == 35 and w < 6200:
                failures += 1
                print(f"[FAIL #{idx:02d}] y=ax^2+bx+c too narrow (risks overlap): w={w}")
            if idx == 33 and " ^{" in hwp:
                failures += 1
                print(f"[FAIL #{idx:02d}] Unwanted space before superscript in unit: hwp={hwp}")
    for expr, unit, lo, hi in EMPIRICAL_BOUNDS:
        hwp = latex_to_hwp(expr)
        w, _, _ = estimate_equation_box(hwp, base_unit=unit)
        if not (lo <= w <= hi):
            failures += 1
            print(f"[FAIL EMPIRICAL] {expr} (@{unit}): w={w} outside [{lo}, {hi}]")
    if failures:
        print(f"\n[FAIL] {failures}/{len(STRESS_CASES)} stress tests failed.")
        sys.exit(1)
    print(f"[PASS] All {len(STRESS_CASES)}/{len(STRESS_CASES)} equation stress tests passed with 0 errors!")


if __name__ == "__main__":
    main()
