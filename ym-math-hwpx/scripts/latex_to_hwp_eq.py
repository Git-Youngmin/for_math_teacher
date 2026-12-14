#!/usr/bin/env python3
"""LaTeX to Hancom HWP Equation Script converter, calibrated box estimator, and strict linter (v3.9)."""

import re
from typing import List, Tuple


def _find_matching_brace(s: str, open_idx: int) -> int:
    if open_idx >= len(s) or s[open_idx] != "{":
        return -1
    depth = 0
    i = open_idx
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s) and s[i + 1] in "{}":
            i += 2
            continue
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _replace_frac(s: str) -> str:
    """Recursively replace \\frac{a}{b} or \\dfrac{a}{b} with { a } over { b }."""
    pattern = re.compile(r"\\d?frac\s*\{")
    while True:
        m = pattern.search(s)
        if not m:
            break
        num_open = m.end() - 1
        num_close = _find_matching_brace(s, num_open)
        if num_close == -1:
            break
        rest = s[num_close + 1 :].lstrip()
        offset = len(s[num_close + 1 :]) - len(rest)
        den_open = num_close + 1 + offset
        den_close = _find_matching_brace(s, den_open)
        if den_close == -1:
            break
        num = _replace_frac(s[num_open + 1 : num_close])
        den = _replace_frac(s[den_open + 1 : den_close])
        replacement = f"{{ {num} }} over {{ {den} }}"
        s = s[: m.start()] + replacement + s[den_close + 1 :]
    return s


def _replace_unary_cmd(s: str, latex_cmd: str, hwp_cmd: str) -> str:
    pattern = re.compile(rf"\\{latex_cmd}\s*\{{")
    while True:
        m = pattern.search(s)
        if not m:
            break
        open_idx = m.end() - 1
        close_idx = _find_matching_brace(s, open_idx)
        if close_idx == -1:
            break
        inner = s[open_idx + 1 : close_idx]
        replacement = f" {hwp_cmd} {{{inner}}} "
        s = s[: m.start()] + replacement + s[close_idx + 1 :]
    return s


def _replace_environments(s: str) -> str:
    """Convert pmatrix, bmatrix, cases environments to native Hancom equation syntax.

    - cases  -> cases { row1 # row2 }  (native Hancom brace; NEVER use backslash \\{!)
    - pmatrix -> left ( matrix { c1 ~ & ~ c2 # c3 ~ & ~ c4 } right ) (generous column spacing)
    """
    def _matrix_sub(match: re.Match) -> str:
        env = match.group(1)
        body = match.group(2).strip()
        rows = [r.strip() for r in re.split(r"\\\\", body) if r.strip()]
        if env == "cases":
            inner = " # ".join(rows)
            return f" cases {{ {inner} }} "

        hwp_rows = []
        for r in rows:
            cols = [c.strip() for c in r.split("&")]
            hwp_rows.append(" ~ & ~ ".join(cols))
        inner = " # ".join(hwp_rows)
        if env == "pmatrix":
            return f" left ( matrix {{ {inner} }} right ) "
        if env == "bmatrix":
            return f" left [ matrix {{ {inner} }} right ] "
        return f" matrix {{ {inner} }} "

    env_pat = re.compile(
        r"\\begin\{(pmatrix|bmatrix|cases)\}(.*?)\\end\{\1\}",
        re.DOTALL,
    )
    return env_pat.sub(_matrix_sub, s)


def _brace_scripts(s: str) -> str:
    """Ensure EVERY ^ and _ operand is wrapped in {...} with no internal leading/trailing padding."""
    out = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch in ("^", "_"):
            op = ch
            j = i + 1
            while j < n and s[j] == " ":
                j += 1
            if j < n and s[j] == "{":
                close = _find_matching_brace(s, j)
                if close != -1:
                    inner = _brace_scripts(s[j + 1 : close]).strip()
                    out.append(f"{op}{{{inner}}} ")
                    i = close + 1
                    continue
            if j < n:
                if s[j] == "\\":
                    m = re.match(r"\\[A-Za-z]+", s[j:])
                    if m:
                        tok = m.group(0)
                        out.append(f"{op}{{{tok}}} ")
                        i = j + len(tok)
                        continue
                tok = s[j]
                out.append(f"{op}{{{tok}}} ")
                i = j + 1
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _space_operators(s: str) -> str:
    """Add clean spacing around binary operators so Hancom parser never merges tokens."""
    s = s.replace("<=", " __LE__ ").replace(">=", " __GE__ ").replace("!=", " __NE__ ")
    s = s.replace("+-", " __PM__ ").replace("-+", " __MP__ ")
    s = s.replace("left (", " __LP__ ").replace("right )", " __RP__ ")
    s = s.replace("left [", " __LB__ ").replace("right ]", " __RB__ ")
    s = s.replace("left lbrace", " __LCB__ ").replace("right rbrace", " __RCB__ ")
    s = s.replace("left |", " __LV__ ").replace("right |", " __RV__ ")
    s = s.replace("left .", " __LD__ ").replace("right .", " __RD__ ")

    s = re.sub(r"\s*([=+\-<>])\s*", r" \1 ", s)

    s = s.replace("__LE__", "<=").replace("__GE__", ">=").replace("__NE__", "!=")
    s = s.replace("__PM__", "+-").replace("__MP__", "-+")
    s = s.replace("__LP__", "left (").replace("__RP__", "right )")
    s = s.replace("__LB__", "left [").replace("__RB__", "right ]")
    s = s.replace("__LCB__", "left lbrace").replace("__RCB__", "right rbrace")
    s = s.replace("__LV__", "left |").replace("__RV__", "right |")
    s = s.replace("__LD__", "left .").replace("__RD__", "right .")

    return re.sub(r"\s+", " ", s).strip()


def latex_to_hwp(latex: str) -> str:
    """Convert LaTeX math into clean, native Hancom HWP Equation script (zero backslashes)."""
    s = latex.strip()
    if s.startswith("$$") and s.endswith("$$"):
        s = s[2:-2].strip()
    elif s.startswith("$") and s.endswith("$"):
        s = s[1:-1].strip()

    s = _replace_environments(s)
    s = _replace_frac(s)
    s = _brace_scripts(s)

    s = _replace_unary_cmd(s, "sqrt", "sqrt")
    s = _replace_unary_cmd(s, "overline", "bar")
    s = _replace_unary_cmd(s, "bar", "bar")
    s = _replace_unary_cmd(s, "mathrm", "rm")
    s = _replace_unary_cmd(s, "text", "rm")

    # Left/right delimiters (use lbrace/rbrace — NEVER backslash \{ in Hancom!)
    s = s.replace(r"\left(", " left ( ").replace(r"\right)", " right ) ")
    s = s.replace(r"\left[", " left [ ").replace(r"\right]", " right ] ")
    s = s.replace(r"\left\{", " left lbrace ").replace(r"\right\}", " right rbrace ")
    s = s.replace(r"\left|", " left | ").replace(r"\right|", " right | ")
    s = s.replace(r"\left.", " left . ").replace(r"\right.", " right . ")

    # Standalone literal braces
    s = s.replace(r"\{", " lbrace ").replace(r"\}", " rbrace ")

    replacements = [
        (r"\Leftrightarrow", " Leftrightarrow "),
        (r"\Rightarrow", " Rightarrow "),
        (r"\rightarrow", " rightarrow "),
        (r"\therefore", " therefore "),
        (r"\because", " because "),
        (r"\cdots", " cdots "),
        (r"\ldots", " ldots "),
        (r"\times", " times "),
        (r"\cdot", " cdot "),
        (r"\div", " div "),
        (r"\pm", " +- "),
        (r"\mp", " -+ "),
        (r"\leq", " <= "),
        (r"\geq", " >= "),
        (r"\neq", " != "),
        (r"\le", " <= "),
        (r"\ge", " >= "),
        (r"\ne", " != "),
        (r"\alpha", " alpha "),
        (r"\beta", " beta "),
        (r"\gamma", " gamma "),
        (r"\delta", " delta "),
        (r"\theta", " theta "),
        (r"\lambda", " lambda "),
        (r"\omega", " omega "),
        (r"\pi", " pi "),
        (r"\circ", " circ "),
        (r"\quad", " ~~ "),
        (r"\,", " ` "),
        (r"\;", " ~ "),
    ]
    for src, dst in replacements:
        s = re.sub(re.escape(src) + r"(?![A-Za-z])", dst, s)

    s = _space_operators(s)
    s = _brace_scripts(s)
    # Attach ^ and _ directly to their base (e.g., rm {cm}^{2} instead of rm {cm} ^{2})
    # so Hancom does not insert an unwanted gap before exponents or subscripts!
    s = re.sub(r"\s+([\^_])\{", r"\1{", s)
    return re.sub(r"\s+", " ", s).strip()


def lint_hwp_equation(script: str) -> List[str]:
    """Strict linter: ZERO backslashes, ZERO unbraced scripts, balanced braces."""
    errors: List[str] = []

    if not script.strip():
        return ["Empty equation script"]

    if "\\" in script:
        errors.append(f"Backslash found in Hancom script (causes literal '\\' artifact): {script}")

    if re.search(r"[\^_]\s*[^{]", script):
        errors.append("Unbraced '^' or '_' detected (causes superscript/subscript runaway)")

    depth = 0
    for ch in script:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                errors.append("Unmatched closing brace '}'")
                break
    if depth > 0:
        errors.append(f"Unclosed opening brace(s): depth={depth}")

    return errors


def _measure_linear_width(expr: str, unit: int) -> int:
    """Calibrated HYhwpEQ width estimator in HWPUNIT (used for column overflow & choice grid checks)."""
    scale = unit / 1000.0
    s = expr.strip()
    if not s:
        return 0

    w = 0.0
    s = re.sub(r"\b(left|right|rm|bar)\b", "", s)

    # 1. Measure superscript/subscript groups FIRST so symbols inside ^{circ} are never double-counted!
    def _script_sub(m: re.Match) -> str:
        nonlocal w
        inner = m.group(1).strip()
        if not inner:
            return ""
        if inner == "circ":
            w += 300 * scale
            return ""
        # Count named symbols inside script as 1 symbol each
        sym_pat = r"\b(alpha|beta|gamma|delta|theta|lambda|omega|pi|circ|cdot|times|pm)\b"
        sym_cnt = len(re.findall(sym_pat, inner))
        rem = re.sub(sym_pat, "", inner)
        rem_chars = len(re.sub(r"[\s{}]", "", rem))
        w += (sym_cnt * 400 + rem_chars * 360) * scale + 60 * scale
        return ""

    s = re.sub(r"[\^_]\{([^{}]*)\}", _script_sub, s)

    # 2. Radicals
    sqrt_count = len(re.findall(r"\bsqrt\b", s))
    w += sqrt_count * 1180 * scale
    s = re.sub(r"\bsqrt\b", "", s)

    # 3. Wide operators
    wide_ops = ["Leftrightarrow", "Rightarrow", "rightarrow", "cdots", "ldots", "times", "therefore", "because"]
    for op in wide_ops:
        cnt = len(re.findall(rf"\b{op}\b", s))
        w += cnt * 880 * scale
        s = re.sub(rf"\b{op}\b", "", s)

    # 4. Medium symbols
    med_syms = ["alpha", "beta", "gamma", "delta", "theta", "lambda", "omega", "pi", "lbrace", "rbrace", "cdot", "div"]
    for sym in med_syms:
        cnt = len(re.findall(rf"\b{sym}\b", s))
        w += cnt * 580 * scale
        s = re.sub(rf"\b{sym}\b", "", s)

    circ_cnt = len(re.findall(r"\bcirc\b", s))
    w += circ_cnt * 340 * scale
    s = re.sub(r"\bcirc\b", "", s)

    for op2 in ("<=", ">=", "!=", "+-", "-+"):
        cnt = s.count(op2)
        w += cnt * 980 * scale
        s = s.replace(op2, "")

    prev_nonspace = ""
    for ch in s:
        if ch in " {}":
            continue
        elif ch in "+-=<>":
            if ch in "+-" and prev_nonspace in ("", "(", "[", "=", "<", ">", ","):
                w += 560 * scale
            else:
                w += 890 * scale
        elif ch in "()[]|.,;:":
            w += 420 * scale
        elif ch == "~":
            w += 260 * scale
        elif ch == "`":
            w += 160 * scale
        elif ch in "il1I":
            w += 420 * scale
        elif ch in "MW":
            w += 840 * scale
        elif ch in "mw":
            w += 720 * scale
        elif "A" <= ch <= "Z":
            w += 700 * scale
        else:
            w += 560 * scale
        prev_nonspace = ch

    return int(round(w))


def estimate_equation_box(script: str, base_unit: int = 1000) -> Tuple[int, int, int]:
    """Calibrated (width, height, baseLine) estimator for layout validation & choice-grid sizing."""
    scale = base_unit / 1000.0
    residual = script
    extra_w = 0
    max_h = int(975 * scale)
    baseline = 86

    # 1. Extract every matrix { ... } independently
    while True:
        m = re.search(r"\bmatrix\s*\{", residual)
        if not m:
            break
        open_idx = m.end() - 1
        close_idx = _find_matching_brace(residual, open_idx)
        if close_idx == -1:
            break
        body = residual[open_idx + 1 : close_idx]
        rows = [r.strip() for r in body.split("#") if r.strip()]
        col_widths: List[int] = []
        for r in rows:
            for idx, c in enumerate(r.split("&")):
                cw = _measure_linear_width(c.strip(), base_unit)
                if idx >= len(col_widths):
                    col_widths.append(cw)
                else:
                    col_widths[idx] = max(col_widths[idx], cw)
        mat_w = sum(col_widths) + max(len(col_widths) - 1, 0) * int(520 * scale) + int(760 * scale)
        extra_w += mat_w
        max_h = max(max_h, int((len(rows) * 1120 + 420) * scale))
        baseline = 54
        residual = residual[: m.start()] + " " + residual[close_idx + 1 :]

    # 2. Extract every cases { ... } or pile { ... } independently
    while True:
        m = re.search(r"\b(cases|pile)\s*\{", residual)
        if not m:
            break
        open_idx = m.end() - 1
        close_idx = _find_matching_brace(residual, open_idx)
        if close_idx == -1:
            break
        body = residual[open_idx + 1 : close_idx]
        rows = [r.strip() for r in body.split("#") if r.strip()]
        pile_w = max((_measure_linear_width(r, base_unit) for r in rows), default=2400) + int(840 * scale)
        extra_w += pile_w
        max_h = max(max_h, int((len(rows) * 1160 + 400) * scale))
        baseline = 54
        residual = residual[: m.start()] + " " + residual[close_idx + 1 :]

    # 3. Extract every { num } over { den } independently
    while " over " in residual:
        idx = residual.find(" over ")
        num_close = residual.rfind("}", 0, idx)
        if num_close == -1:
            break
        depth = 0
        num_open = -1
        for k in range(num_close, -1, -1):
            if residual[k] == "}":
                depth += 1
            elif residual[k] == "{":
                depth -= 1
                if depth == 0:
                    num_open = k
                    break
        den_open = residual.find("{", idx + 6)
        if num_open == -1 or den_open == -1:
            break
        den_close = _find_matching_brace(residual, den_open)
        if den_close == -1:
            break
        num_str = residual[num_open + 1 : num_close]
        den_str = residual[den_open + 1 : den_close]
        frac_w = max(_measure_linear_width(num_str, base_unit), _measure_linear_width(den_str, base_unit)) + int(320 * scale)
        extra_w += frac_w
        max_h = max(max_h, int(2180 * scale))
        if baseline == 86:
            baseline = 58
        residual = residual[:num_open] + " " + residual[den_close + 1 :]

    # 4. Measure remaining linear text with exact real-Hangul 10pt height & baseline
    res_w = _measure_linear_width(residual, base_unit)
    if max_h == int(975 * scale):
        has_sup = any(k in script for k in ("^", "sqrt", "bar"))
        has_sub = "_" in script
        if has_sup and not has_sub:
            max_h = int(1120 * scale)
            baseline = 88  # extra height goes UPWARD; keeps bottom at exact ~135 HWPUNIT
        elif has_sub and not has_sup:
            max_h = int(1120 * scale)
            baseline = 78
        elif has_sup and has_sub:
            max_h = int(1240 * scale)
            baseline = 80

    raw_w = extra_w + res_w
    has_binop = any(op in script for op in ("=", "+", "-", "<", ">", "sqrt", "over", "matrix", "cases"))
    if raw_w <= int(900 * scale):
        total_w = raw_w + int(90 * scale)
    elif not has_binop:
        # Tight box for standalone units/angles like 90^{circ}, 10 ` rm {cm}, 19 ` rm {cm}^{2}
        total_w = int(raw_w * 1.03) + int(100 * scale)
    else:
        # Generous box for multi-operator/radical expressions like alpha = 2 - 3i, y = ax^{2} + bx + c
        total_w = int(raw_w * 1.05) + int(190 * scale)

    return max(total_w, int(480 * scale)), max_h, baseline
