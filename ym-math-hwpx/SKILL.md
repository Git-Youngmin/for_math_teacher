---
name: ym-math-hwpx
description: Convert math exam PDFs or problem images into editable native Hancom HWPX exam papers with CSAT 2-column layout, native Hancom equations, bordered condition boxes, recreated 300 DPI diagrams, SymPy-verified answers, and separated solutions. Use when the user asks to convert math PDFs or test papers into HWPX, replicate NOVA AI HWPX conversion, extract math problems into Hangul format, or generate verified math worksheets in HWPX.
---

# ym-math-hwpx

Convert scanned math problem PDFs or images into OWPML-compliant, CSAT-style editable Hancom HWPX exam papers with native `<hp:equation>` objects, recreated 300 DPI diagrams, SymPy-verified answers, and cleanly formatted solutions.

## When to Use

- The user uploads a math workbook or exam PDF/image and asks to convert selected problems into HWPX (Hancom Hangul).
- The user wants a NOVA AI style workflow: problem extraction, CSAT 2-column exam formatting, native editable Hancom equations, and verified answer/solution sheets.
- The user wants original problems preserved verbatim (default) or optionally adapted into variant problems before HWPX assembly.

## Steps

1. **Extract target pages (for scanned PDFs)**
   Run `scripts/extract_pdf_pages.py` to render the requested pages as high-resolution PNG images when full-page screenshots are not already clear in context:

   ```bash
   python3 scripts/extract_pdf_pages.py --pdf <input.pdf> --pages 8,9,10 --out work/pages
   ```

2. **Structure problems into JSON**
   Transcribe each target problem into a JSON file following `references/problem_schema.md`.
   - Wrap inline math in `$...$`. Use `\,` (thin space) between numbers and upright units (e.g. `$10\,\mathrm{cm}$`, `$19\,\mathrm{cm}^2$`) and `^\circ` for degrees (`$90^\circ$`).
   - Put long multi-step equations or matrix derivations on their own line wrapped in `$$...$$` so they render as clean indented display lines inside the 2-column lane without overflowing.

3. **Verify every answer mathematically with SymPy**
   Write and run a Python verification script using `sympy` to solve every problem independently and assert that every answer and multiple-choice index matches with zero ambiguity.

4. **Recreate diagrams at 300 DPI (if needed)**
   Generate clean textbook-style 300 DPI PNG diagrams with `matplotlib` inside `work/figures/`, then inspect each PNG visually before embedding.

5. **Run equation stress tests and build the CSAT 4-per-page HWPX (v3.9)**
   `scripts/build_hwpx.py` enforces:
   - Exact 4 problems per page (top 2 + dynamically aligned midpoint 2).
   - Explicit calibrated `HancomEQN` metrics (`height=975/1120`, `baseLine=86/88` for inline, `58` for fractions, `54` for matrices, tight `outMargin="20"`) with `vertical="BASELINE"` so equations align cleanly on both Desktop Hangul and Mobile Hancom Docs viewers (never use `baseLine="0"`, which drops equations downward on mobile viewers).
   - Korean word-level line wrapping (`breakNonLatinWord="BREAK_WORD"` in OWPML) and vertical center paragraph alignment (`<hh:align vertical="CENTER"/>` + `HancomEQN`) so inline equations sit dead-level with Korean text.
   - Symmetric `<보기>`/`<조건>` box padding, calibrated `scaMatrix` image scaling, and CSAT typography (`함초롬바탕` 10pt, ratio 96%, spacing -3%, line spacing 170%).

   Verify the equation converter with `scripts/test_equations.py`, then assemble the CSAT-style HWPX:

   ```bash
   python3 scripts/test_equations.py
   python3 scripts/build_hwpx.py --input work/problems.json --figures work/figures --output output/exam.hwpx
   ```

6. **Run strict automated HWPX validation**
   Run `scripts/validate_hwpx.py` and confirm `[PASS]` with 0 errors before delivering:

   ```bash
   python3 scripts/validate_hwpx.py output/exam.hwpx
   ```

   This enforces:
   - Uncompressed first-entry `mimetype` and complete OWPML XML well-formedness.
   - Zero `JUSTIFY` paragraph styles and `breakNonLatinWord="BREAK_WORD"` on every paragraph style.
   - Zero backslashes, zero unbraced `^` or `_`, and native auto-metric `baseLine="0" width="0" height="0"` on every `<hp:equation>`.
   - Estimated equation widths within the 2-column lane limit and exact `scaMatrix` scaling on every `<hp:pic>`.
   - 100% `BinData/` image manifest reference integrity.

## Gotchas

- Never use `JUSTIFY` alignment on math paragraphs; a wide inline `<hp:equation>` forces the preceding Korean line to stretch across the column.
- In Hancom OWPML, `breakNonLatinWord="BREAK_WORD"` means Korean word-wrap (어절 단위), while `KEEP_WORD` splits Korean mid-word by character.
- Never set `baseLine="0"` on `<hp:equation>` (mobile Hancom Docs viewers treat `baseLine="0"` literally and drop equations below the text baseline); always emit calibrated non-zero `width`, `height`, and `baseLine` (`86` plain, `88` superscript, `58` fraction, `54` matrix).
- Every `^` and `_` in Hancom `<hp:script>` must be braced (`x^{2} + ax`) and attached directly to its base without a preceding space (`rm {cm}^{2}`).
- Keep individual equations under 21,600 HWPUNIT wide; split long algebraic chains across consecutive `$$...$$` lines.
- Always clean `scripts/__pycache__` before packaging or updating the skill.
