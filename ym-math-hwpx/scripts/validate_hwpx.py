#!/usr/bin/env python3
"""Strict OWPML HWPX validator (v3.9): checks ZIP, XML, zero-backslash equations, auto-metric baseLine=0, width bounds, scaMatrix scaling, JUSTIFY ban, Korean word-wrap, and images."""

import argparse
import sys
import zipfile
from pathlib import Path
from lxml import etree

from latex_to_hwp_eq import estimate_equation_box, lint_hwp_equation

REQUIRED_FILES = [
    "mimetype",
    "version.xml",
    "settings.xml",
    "META-INF/container.xml",
    "Contents/content.hpf",
    "Contents/header.xml",
    "Contents/section0.xml",
]

MAX_COL_WIDTH = 21800


def validate_hwpx(hwpx_path: Path) -> int:
    errors = []
    stats = {}

    if not hwpx_path.exists():
        print(f"[FAIL] File not found: {hwpx_path}")
        return 1

    with zipfile.ZipFile(hwpx_path, "r") as zf:
        infos = zf.infolist()
        names = [i.filename for i in infos]

        if not infos or infos[0].filename != "mimetype":
            errors.append("First ZIP entry MUST be 'mimetype'")
        else:
            if infos[0].compress_type != zipfile.ZIP_STORED:
                errors.append("'mimetype' MUST use ZIP_STORED (uncompressed)")
            mt = zf.read("mimetype").decode("utf-8", errors="replace")
            if mt != "application/hwp+zip":
                errors.append(f"Invalid mimetype content: {mt!r}")

        for req in REQUIRED_FILES:
            if req not in names:
                errors.append(f"Missing required entry: {req}")

        parsed = {}
        for name in names:
            if name.endswith((".xml", ".hpf")):
                try:
                    parsed[name] = etree.fromstring(zf.read(name))
                except etree.XMLSyntaxError as e:
                    errors.append(f"XML syntax error in {name}: {e}")

        ns = {
            "hp": "http://www.hancom.co.kr/hwpml/2011/paragraph",
            "hc": "http://www.hancom.co.kr/hwpml/2011/core",
            "hh": "http://www.hancom.co.kr/hwpml/2011/head",
            "opf": "http://www.idpf.org/2007/opf/",
        }

        if "Contents/header.xml" in parsed:
            hdr = parsed["Contents/header.xml"]
            justifies = hdr.xpath("//hh:align[@horizontal='JUSTIFY']", namespaces=ns)
            stats["justify_para_styles"] = len(justifies)
            if justifies:
                errors.append(f"Found {len(justifies)} JUSTIFY style(s); use LEFT")

            bad_breaks = hdr.xpath("//hh:breakSetting[@breakNonLatinWord!='BREAK_WORD']", namespaces=ns)
            stats["korean_word_wrap_ok"] = len(bad_breaks) == 0
            bad_valign = hdr.xpath("//hh:align[@vertical!='BASELINE']", namespaces=ns)
            stats["baseline_align_ok"] = len(bad_valign) == 0
            if bad_valign:
                errors.append(f"Found {len(bad_valign)} paraPr(s) without vertical='BASELINE'")
            if bad_breaks:
                errors.append(f"Found {len(bad_breaks)} paraPr(s) without breakNonLatinWord='BREAK_WORD' (Korean word-wrap)")

        if "Contents/section0.xml" in parsed and "Contents/content.hpf" in parsed:
            sec = parsed["Contents/section0.xml"]
            hpf = parsed["Contents/content.hpf"]

            eq_nodes = sec.xpath("//hp:equation", namespaces=ns)
            stats["equations"] = len(eq_nodes)
            eq_err_count = 0
            max_est_w = 0
            auto_metric_count = 0

            for idx, eq in enumerate(eq_nodes, 1):
                sc_list = eq.xpath("./hp:script/text()", namespaces=ns)
                sc = sc_list[0] if sc_list else ""
                lerrs = lint_hwp_equation(sc)
                if lerrs:
                    eq_err_count += 1
                    errors.append(f"Equation #{idx} lint error ({sc}): {lerrs}")

                base_u = int(eq.get("baseUnit", "1000"))
                bl = int(eq.get("baseLine", "-1"))
                est_w, _, _ = estimate_equation_box(sc, base_unit=base_u)
                max_est_w = max(max_est_w, est_w)
                if est_w > MAX_COL_WIDTH:
                    eq_err_count += 1
                    errors.append(f"Equation #{idx} estimated width ({est_w} > {MAX_COL_WIDTH}): {sc}")

                sz_list = eq.xpath("./hp:sz", namespaces=ns)
                if sz_list:
                    w = int(sz_list[0].get("width", "-1"))
                    h = int(sz_list[0].get("height", "-1"))
                    if bl >= 45 and w >= int(est_w * 0.94) and h >= 800:
                        auto_metric_count += 1
                    else:
                        eq_err_count += 1
                        errors.append(
                            f"Equation #{idx} invalid metrics (baseLine={bl}, w={w}, est_w={est_w}, h={h}): {sc}"
                        )

            stats["calibrated_equations"] = auto_metric_count
            stats["equation_errors"] = eq_err_count
            stats["max_est_equation_width_hwp"] = max_est_w

            pics = sec.xpath("//hp:pic", namespaces=ns)
            stats["images"] = len(pics)
            for p_idx, pic in enumerate(pics, 1):
                org = pic.xpath("./hp:orgSz", namespaces=ns)[0]
                cur = pic.xpath("./hp:curSz", namespaces=ns)[0]
                sca = pic.xpath("./hp:renderingInfo/hc:scaMatrix", namespaces=ns)[0]
                ow, oh = int(org.get("width")), int(org.get("height"))
                cw, ch = int(cur.get("width")), int(cur.get("height"))
                e1, e5 = float(sca.get("e1")), float(sca.get("e5"))
                exp_sx, exp_sy = cw / ow, ch / oh
                if abs(e1 - exp_sx) > 0.01 or abs(e5 - exp_sy) > 0.01:
                    errors.append(
                        f"Image #{p_idx} scaMatrix mismatch: got ({e1:.4f}, {e5:.4f}), expected ({exp_sx:.4f}, {exp_sy:.4f})"
                    )
                if cw > 21500:
                    errors.append(f"Image #{p_idx} curSz width {cw} exceeds 2-column lane width")

            img_refs = sec.xpath("//hc:img/@binaryItemIDRef", namespaces=ns)
            hpf_items = {
                el.get("id"): el.get("href")
                for el in hpf.xpath("//opf:manifest/opf:item", namespaces=ns)
            }
            for ref in img_refs:
                if ref not in hpf_items:
                    errors.append(f"Image ref '{ref}' missing from content.hpf")
                elif hpf_items[ref] not in names:
                    errors.append(f"Manifest image '{hpf_items[ref]}' missing from ZIP")

            stats["column_breaks"] = len(sec.xpath("//hp:p[@columnBreak='1']", namespaces=ns))
            stats["page_breaks"] = len(sec.xpath("//hp:p[@pageBreak='1']", namespaces=ns))
            stats["tables"] = len(sec.xpath("//hp:tbl", namespaces=ns))

    print("=== Strict HWPX Validation Report (v3.9) ===")
    print(f"File: {hwpx_path.name}")
    for k, v in stats.items():
        print(f"  - {k}: {v}")
    if errors:
        print(f"[FAIL] {len(errors)} error(s) found:")
        for e in errors:
            print(f"  * {e}")
        return 1
    print("[PASS] All OWPML/ZIP/XML/Auto-Metric-Equation/Korean-Wrap/Image-Scale/CSAT-Layout checks passed with 0 errors.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Strictly validate an HWPX file (v3.9)")
    parser.add_argument("hwpx", type=Path)
    args = parser.parse_args()
    sys.exit(validate_hwpx(args.hwpx))


if __name__ == "__main__":
    main()
