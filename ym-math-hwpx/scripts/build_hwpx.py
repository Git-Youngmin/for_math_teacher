#!/usr/bin/env python3
"""Build an OWPML-compliant CSAT-format native HWPX math exam (exact 4 problems/page) & solutions (v3.9)."""

import argparse
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

from PIL import Image
from latex_to_hwp_eq import estimate_equation_box, latex_to_hwp, lint_hwp_equation

CIRCLED = ["①", "②", "③", "④", "⑤"]
MAX_COL_EQ_WIDTH = 21600  # Safe max equation width inside a 22961 HWPUNIT A4 2-column lane

NS_HEADER = (
    'xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app" '
    'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph" '
    'xmlns:hp10="http://www.hancom.co.kr/hwpml/2016/paragraph" '
    'xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" '
    'xmlns:hc="http://www.hancom.co.kr/hwpml/2011/core" '
    'xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head" '
    'xmlns:hhs="http://www.hancom.co.kr/hwpml/2011/history" '
    'xmlns:hm="http://www.hancom.co.kr/hwpml/2011/master-page" '
    'xmlns:hpf="http://www.hancom.co.kr/schema/2011/hpf" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/" '
    'xmlns:opf="http://www.idpf.org/2007/opf/" '
    'xmlns:ooxmlchart="http://www.hancom.co.kr/hwpml/2016/ooxmlchart" '
    'xmlns:hwpunitchar="http://www.hancom.co.kr/hwpml/2016/HwpUnitChar" '
    'xmlns:epub="http://www.idpf.org/2007/ops" '
    'xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0"'
)


class IdGen:
    def __init__(self, start: int = 100000):
        self._n = start

    def next(self) -> str:
        self._n += 1
        return str(self._n)


def parse_rich_segments(text: str) -> List[Tuple[str, str]]:
    tokens: List[Tuple[str, str]] = []
    pos = 0
    for m in re.finditer(r"\$(.+?)\$", text, re.DOTALL):
        if m.start() > pos:
            tokens.append(("text", text[pos : m.start()]))
        tokens.append(("math", m.group(1)))
        pos = m.end()
    if pos < len(text):
        tokens.append(("text", text[pos:]))
    return tokens


def render_runs(
    text: str,
    char_pr_id: int,
    idgen: IdGen,
    base_unit: int = 1000,
    max_width: int = MAX_COL_EQ_WIDTH,
) -> str:
    """Render mixed Korean text and inline $...$ math as <hp:run> XML.

    Uses Hancom's official auto-metric trigger (baseLine="0", width="0", height="0")
    so Hangul's native HYhwpEQ engine computes pixel-exact width, height, and vertical baseline!
    """
    parts: List[str] = []
    for kind, val in parse_rich_segments(text):
        if kind == "text":
            if val:
                parts.append(
                    f'<hp:run charPrIDRef="{char_pr_id}">'
                    f"<hp:t>{xml_escape(val)}</hp:t></hp:run>"
                )
        else:
            hwp_script = latex_to_hwp(val)
            errs = lint_hwp_equation(hwp_script)
            if errs:
                raise ValueError(f"Equation lint error for '{val}': {errs}")
            w, h, bl = estimate_equation_box(hwp_script, base_unit=base_unit)
            if w > max_width:
                raise ValueError(
                    f"Equation width ({w} HWPUNIT) exceeds column limit ({max_width}) for: {val}"
                )
            eq_id = idgen.next()
            parts.append(
                f'<hp:run charPrIDRef="{char_pr_id}">'
                f'<hp:equation id="{eq_id}" zOrder="0" numberingType="EQUATION" '
                f'textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" '
                f'dropcapstyle="None" version="Equation Version 60" '
                f'baseLine="{bl}" textColor="#000000" baseUnit="{base_unit}" '
                f'lineMode="CHAR" font="HancomEQN">'
                f'<hp:sz width="{w}" widthRelTo="ABSOLUTE" height="{h}" '
                f'heightRelTo="ABSOLUTE" protect="0"/>'
                f'<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" '
                f'allowOverlap="0" holdAnchorAndSO="0" vertRelTo="PARA" '
                f'horzRelTo="PARA" vertAlign="TOP" horzAlign="LEFT" '
                f'vertOffset="0" horzOffset="0"/>'
                f'<hp:outMargin left="25" right="35" top="0" bottom="0"/>'
                f"<hp:shapeComment>수식입니다.</hp:shapeComment>"
                f"<hp:script>{xml_escape(hwp_script)}</hp:script>"
                f"</hp:equation>"
                f"</hp:run>"
            )
    if not parts:
        parts.append(f'<hp:run charPrIDRef="{char_pr_id}"><hp:t/></hp:run>')
    return "".join(parts)


def make_para(
    runs_xml: str,
    para_pr_id: int,
    idgen: IdGen,
    page_break: int = 0,
    column_break: int = 0,
) -> str:
    pid = idgen.next()
    return (
        f'<hp:p id="{pid}" paraPrIDRef="{para_pr_id}" styleIDRef="0" '
        f'pageBreak="{page_break}" columnBreak="{column_break}" merged="0">'
        f"{runs_xml}</hp:p>"
    )


def make_csat_banner_table(
    title: str,
    subtitle: str,
    idgen: IdGen,
    width: int = 48190,
) -> str:
    """Create a full-width CSAT-style exam header banner (top of Page 1)."""
    tbl_id = idgen.next()
    sub_id_1 = idgen.next()
    sub_id_2 = idgen.next()
    p_title = make_para(
        f'<hp:run charPrIDRef="2"><hp:t>{xml_escape(title)}</hp:t></hp:run>',
        para_pr_id=2,
        idgen=idgen,
    )
    p_sub = make_para(
        f'<hp:run charPrIDRef="3"><hp:t>{xml_escape(subtitle)}</hp:t></hp:run>',
        para_pr_id=2,
        idgen=idgen,
    )
    p_meta = make_para(
        '<hp:run charPrIDRef="4"><hp:t>제 2 교시    |    수학 영역 (공통수학1)    |    성명: ______________    번호: ________</hp:t></hp:run>',
        para_pr_id=2,
        idgen=idgen,
    )
    return (
        f'<hp:run charPrIDRef="0">'
        f'<hp:tbl id="{tbl_id}" zOrder="0" numberingType="TABLE" '
        f'textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" '
        f'dropcapstyle="None" pageBreak="CELL" repeatHeader="0" '
        f'rowCnt="2" colCnt="1" cellSpacing="0" borderFillIDRef="6" noAdjust="0">'
        f'<hp:sz width="{width}" widthRelTo="ABSOLUTE" height="3200" heightRelTo="ABSOLUTE" protect="0"/>'
        f'<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" '
        f'holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" '
        f'horzAlign="CENTER" vertOffset="0" horzOffset="0"/>'
        f'<hp:outMargin left="0" right="0" top="0" bottom="180"/>'
        f'<hp:inMargin left="220" right="220" top="140" bottom="140"/>'
        f"<hp:tr>"
        f'<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="6">'
        f'<hp:subList id="{sub_id_1}" textDirection="HORIZONTAL" lineWrap="BREAK" '
        f'vertAlign="CENTER" linkListIDRef="0" linkListNextIDRef="0" textWidth="0" '
        f'textHeight="0" hasTextRef="0" hasNumRef="0">{p_title}{p_sub}</hp:subList>'
        f'<hp:cellAddr colAddr="0" rowAddr="0"/>'
        f'<hp:cellSpan colSpan="1" rowSpan="1"/>'
        f'<hp:cellSz width="{width}" height="2150"/>'
        f'<hp:cellMargin left="220" right="220" top="160" bottom="120"/>'
        f"</hp:tc>"
        f"</hp:tr>"
        f"<hp:tr>"
        f'<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="4">'
        f'<hp:subList id="{sub_id_2}" textDirection="HORIZONTAL" lineWrap="BREAK" '
        f'vertAlign="CENTER" linkListIDRef="0" linkListNextIDRef="0" textWidth="0" '
        f'textHeight="0" hasTextRef="0" hasNumRef="0">{p_meta}</hp:subList>'
        f'<hp:cellAddr colAddr="0" rowAddr="1"/>'
        f'<hp:cellSpan colSpan="1" rowSpan="1"/>'
        f'<hp:cellSz width="{width}" height="980"/>'
        f'<hp:cellMargin left="220" right="220" top="100" bottom="100"/>'
        f"</hp:tc>"
        f"</hp:tr>"
        f"</hp:tbl>"
        f"</hp:run>"
    )


def make_box_table(
    title: Optional[str],
    lines: List[str],
    idgen: IdGen,
    width: int = 20400,
) -> str:
    """Create a clean CSAT-style bordered <보기> or <조건> box with balanced 4-side padding."""
    tbl_id = idgen.next()
    inner_paras: List[str] = []
    if title:
        inner_paras.append(
            make_para(
                f'<hp:run charPrIDRef="4"><hp:t>{xml_escape(title)}</hp:t></hp:run>',
                para_pr_id=11,
                idgen=idgen,
            )
        )
    for l_idx, line in enumerate(lines):
        p_id = 12 if l_idx == len(lines) - 1 else 4
        inner_paras.append(
            make_para(
                render_runs(line, char_pr_id=0, idgen=idgen, base_unit=980, max_width=width - 900),
                para_pr_id=p_id,
                idgen=idgen,
            )
        )
    sublist_id = idgen.next()
    return (
        f'<hp:run charPrIDRef="0">'
        f'<hp:tbl id="{tbl_id}" zOrder="0" numberingType="TABLE" '
        f'textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" '
        f'dropcapstyle="None" pageBreak="CELL" repeatHeader="0" '
        f'rowCnt="1" colCnt="1" cellSpacing="0" borderFillIDRef="3" noAdjust="0">'
        f'<hp:sz width="{width}" widthRelTo="ABSOLUTE" height="1400" heightRelTo="ABSOLUTE" protect="0"/>'
        f'<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" '
        f'holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" '
        f'horzAlign="LEFT" vertOffset="0" horzOffset="0"/>'
        f'<hp:outMargin left="0" right="0" top="120" bottom="120"/>'
        f'<hp:inMargin left="360" right="360" top="340" bottom="340"/>'
        f"<hp:tr>"
        f'<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="3">'
        f'<hp:subList id="{sublist_id}" textDirection="HORIZONTAL" lineWrap="BREAK" '
        f'vertAlign="CENTER" linkListIDRef="0" linkListNextIDRef="0" textWidth="0" '
        f'textHeight="0" hasTextRef="0" hasNumRef="0">'
        f'{"".join(inner_paras)}'
        f"</hp:subList>"
        f'<hp:cellAddr colAddr="0" rowAddr="0"/>'
        f'<hp:cellSpan colSpan="1" rowSpan="1"/>'
        f'<hp:cellSz width="{width}" height="1400"/>'
        f'<hp:cellMargin left="360" right="360" top="340" bottom="340"/>'
        f"</hp:tc>"
        f"</hp:tr>"
        f"</hp:tbl>"
        f"</hp:run>"
    )


def make_choices_table(
    choices: List[str],
    idgen: IdGen,
    width: int = 21200,
) -> str:
    """Create a borderless grid table for 5 multiple-choice options."""
    max_choice_w = 0
    for c in choices:
        cw = 760
        for kind, val in parse_rich_segments(c):
            if kind == "math":
                ew, _, _ = estimate_equation_box(latex_to_hwp(val), base_unit=1000)
                cw += ew
            else:
                cw += len(val) * 520
        max_choice_w = max(max_choice_w, cw)

    has_matrix = any("pmatrix" in c or "bmatrix" in c for c in choices)

    if not has_matrix and max_choice_w <= 2550:
        layout = [[0, 1, 2, 3, 4]]
        ncols = 5
    elif has_matrix or max_choice_w > 5400:
        layout = [[0, 1], [2, 3], [4, None]]
        ncols = 2
    else:
        layout = [[0, 1, 2], [3, 4, None]]
        ncols = 3

    col_w = width // ncols
    nrows = len(layout)
    row_h = 2950 if has_matrix else 1300
    tbl_id = idgen.next()

    rows_xml: List[str] = []
    for r_idx, row in enumerate(layout):
        cells_xml: List[str] = []
        for c_idx, opt_idx in enumerate(row):
            sub_id = idgen.next()
            if opt_idx is not None:
                label = f"{CIRCLED[opt_idx]} {choices[opt_idx]}"
                p_xml = make_para(
                    render_runs(label, char_pr_id=0, idgen=idgen, base_unit=1000, max_width=col_w + 500),
                    para_pr_id=0,
                    idgen=idgen,
                )
            else:
                p_xml = make_para('<hp:run charPrIDRef="0"><hp:t/></hp:run>', 0, idgen)
            cells_xml.append(
                f'<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="1">'
                f'<hp:subList id="{sub_id}" textDirection="HORIZONTAL" lineWrap="BREAK" '
                f'vertAlign="CENTER" linkListIDRef="0" linkListNextIDRef="0" textWidth="0" '
                f'textHeight="0" hasTextRef="0" hasNumRef="0">{p_xml}</hp:subList>'
                f'<hp:cellAddr colAddr="{c_idx}" rowAddr="{r_idx}"/>'
                f'<hp:cellSpan colSpan="1" rowSpan="1"/>'
                f'<hp:cellSz width="{col_w}" height="{row_h}"/>'
                f'<hp:cellMargin left="50" right="50" top="120" bottom="120"/>'
                f"</hp:tc>"
            )
        rows_xml.append(f"<hp:tr>{''.join(cells_xml)}</hp:tr>")

    return (
        f'<hp:run charPrIDRef="0">'
        f'<hp:tbl id="{tbl_id}" zOrder="0" numberingType="TABLE" '
        f'textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" '
        f'dropcapstyle="None" pageBreak="CELL" repeatHeader="0" '
        f'rowCnt="{nrows}" colCnt="{ncols}" cellSpacing="0" borderFillIDRef="1" noAdjust="0">'
        f'<hp:sz width="{width}" widthRelTo="ABSOLUTE" height="{nrows * row_h}" heightRelTo="ABSOLUTE" protect="0"/>'
        f'<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" '
        f'holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" '
        f'horzAlign="LEFT" vertOffset="0" horzOffset="0"/>'
        f'<hp:outMargin left="0" right="0" top="80" bottom="60"/>'
        f'<hp:inMargin left="40" right="40" top="40" bottom="40"/>'
        f'{"".join(rows_xml)}'
        f"</hp:tbl>"
        f"</hp:run>"
    )


def make_image_run(
    bin_id: str,
    img_path: Path,
    idgen: IdGen,
    target_width_hwp: int = 12800,
) -> str:
    """Create an inline <hp:pic> with EXACT scaMatrix scaling so Hangul never blows up image size."""
    with Image.open(img_path) as im:
        px_w, px_h = im.size
    hwp_w = target_width_hwp
    hwp_h = int(round(target_width_hwp * (px_h / px_w)))
    org_w = px_w * 75
    org_h = px_h * 75
    sx = hwp_w / org_w
    sy = hwp_h / org_h

    pic_id = idgen.next()
    inst_id = idgen.next()
    return (
        f'<hp:run charPrIDRef="0">'
        f'<hp:pic id="{pic_id}" zOrder="0" numberingType="PICTURE" '
        f'textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" '
        f'dropcapstyle="None" href="" groupLevel="0" instid="{inst_id}" reverse="0">'
        f'<hp:offset x="0" y="0"/>'
        f'<hp:orgSz width="{org_w}" height="{org_h}"/>'
        f'<hp:curSz width="{hwp_w}" height="{hwp_h}"/>'
        f'<hp:flip horizontal="0" vertical="0"/>'
        f'<hp:rotationInfo angle="0" centerX="{hwp_w // 2}" centerY="{hwp_h // 2}" rotateimage="1"/>'
        f"<hp:renderingInfo>"
        f'<hc:transMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/>'
        f'<hc:scaMatrix e1="{sx:.6f}" e2="0" e3="0" e4="0" e5="{sy:.6f}" e6="0"/>'
        f'<hc:rotMatrix e1="1" e2="0" e3="0" e4="0" e5="1" e6="0"/>'
        f"</hp:renderingInfo>"
        f'<hc:img binaryItemIDRef="{bin_id}" bright="0" contrast="0" effect="REAL_PIC" alpha="0"/>'
        f'<hp:imgRect>'
        f'<hc:pt0 x="0" y="0"/>'
        f'<hc:pt1 x="{org_w}" y="0"/>'
        f'<hc:pt2 x="{org_w}" y="{org_h}"/>'
        f'<hc:pt3 x="0" y="{org_h}"/>'
        f"</hp:imgRect>"
        f'<hp:imgClip left="0" right="{org_w}" top="0" bottom="{org_h}"/>'
        f'<hp:inMargin left="0" right="0" top="0" bottom="0"/>'
        f'<hp:imgDim dimwidth="{org_w}" dimheight="{org_h}"/>'
        f"<hp:effects/>"
        f'<hp:sz width="{hwp_w}" widthRelTo="ABSOLUTE" height="{hwp_h}" heightRelTo="ABSOLUTE" protect="0"/>'
        f'<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" '
        f'holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" '
        f'horzAlign="CENTER" vertOffset="0" horzOffset="0"/>'
        f'<hp:outMargin left="0" right="0" top="120" bottom="120"/>'
        f"</hp:pic>"
        f"</hp:run>"
    )


def make_answer_summary_table(
    problems: List[Dict[str, Any]],
    idgen: IdGen,
    width: int = 21200,
) -> str:
    tbl_id = idgen.next()
    ncols = 5
    col_w = width // ncols
    rows_xml: List[str] = []
    row_cursor = 0

    for chunk_start in range(0, len(problems), ncols):
        chunk = problems[chunk_start : chunk_start + ncols]
        h_cells = []
        for c_idx in range(ncols):
            sub_id = idgen.next()
            txt = f"{chunk[c_idx]['number']}번" if c_idx < len(chunk) else ""
            p_xml = make_para(
                f'<hp:run charPrIDRef="4"><hp:t>{xml_escape(txt)}</hp:t></hp:run>',
                para_pr_id=2,
                idgen=idgen,
            )
            h_cells.append(
                f'<hp:tc name="" header="1" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="4">'
                f'<hp:subList id="{sub_id}" textDirection="HORIZONTAL" lineWrap="BREAK" '
                f'vertAlign="CENTER" linkListIDRef="0" linkListNextIDRef="0" textWidth="0" '
                f'textHeight="0" hasTextRef="0" hasNumRef="0">{p_xml}</hp:subList>'
                f'<hp:cellAddr colAddr="{c_idx}" rowAddr="{row_cursor}"/>'
                f'<hp:cellSpan colSpan="1" rowSpan="1"/>'
                f'<hp:cellSz width="{col_w}" height="760"/>'
                f'<hp:cellMargin left="60" right="60" top="60" bottom="60"/>'
                f"</hp:tc>"
            )
        rows_xml.append(f"<hp:tr>{''.join(h_cells)}</hp:tr>")
        row_cursor += 1

        v_cells = []
        for c_idx in range(ncols):
            sub_id = idgen.next()
            ans = chunk[c_idx]["answer_display"] if c_idx < len(chunk) else ""
            p_xml = make_para(
                render_runs(ans, char_pr_id=5, idgen=idgen, base_unit=960, max_width=col_w + 400),
                para_pr_id=2,
                idgen=idgen,
            )
            v_cells.append(
                f'<hp:tc name="" header="0" hasMargin="0" protect="0" editable="0" dirty="0" borderFillIDRef="5">'
                f'<hp:subList id="{sub_id}" textDirection="HORIZONTAL" lineWrap="BREAK" '
                f'vertAlign="CENTER" linkListIDRef="0" linkListNextIDRef="0" textWidth="0" '
                f'textHeight="0" hasTextRef="0" hasNumRef="0">{p_xml}</hp:subList>'
                f'<hp:cellAddr colAddr="{c_idx}" rowAddr="{row_cursor}"/>'
                f'<hp:cellSpan colSpan="1" rowSpan="1"/>'
                f'<hp:cellSz width="{col_w}" height="860"/>'
                f'<hp:cellMargin left="60" right="60" top="60" bottom="60"/>'
                f"</hp:tc>"
            )
        rows_xml.append(f"<hp:tr>{''.join(v_cells)}</hp:tr>")
        row_cursor += 1

    return (
        f'<hp:run charPrIDRef="0">'
        f'<hp:tbl id="{tbl_id}" zOrder="0" numberingType="TABLE" '
        f'textWrap="TOP_AND_BOTTOM" textFlow="BOTH_SIDES" lock="0" '
        f'dropcapstyle="None" pageBreak="CELL" repeatHeader="0" '
        f'rowCnt="{row_cursor}" colCnt="{ncols}" cellSpacing="0" borderFillIDRef="5" noAdjust="0">'
        f'<hp:sz width="{width}" widthRelTo="ABSOLUTE" height="{row_cursor * 810}" heightRelTo="ABSOLUTE" protect="0"/>'
        f'<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" '
        f'holdAnchorAndSO="0" vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" '
        f'horzAlign="CENTER" vertOffset="0" horzOffset="0"/>'
        f'<hp:outMargin left="0" right="0" top="100" bottom="200"/>'
        f'<hp:inMargin left="50" right="50" top="50" bottom="50"/>'
        f'{"".join(rows_xml)}'
        f"</hp:tbl>"
        f"</hp:run>"
    )


def build_header_xml() -> str:
    langs = ["HANGUL", "LATIN", "HANJA", "JAPANESE", "OTHER", "SYMBOL", "USER"]
    fontfaces_xml = []
    for lang in langs:
        fontfaces_xml.append(
            f'<hh:fontface lang="{lang}" fontCnt="2">'
            f'<hh:font id="0" face="함초롬바탕" type="TTF" isEmbedded="0"/>'
            f'<hh:font id="1" face="함초롬돋움" type="TTF" isEmbedded="0"/>'
            f"</hh:fontface>"
        )

    def char_pr(
        cid: int,
        height: int,
        font_id: int,
        color: str,
        bold: bool = False,
        ratio: int = 96,
        spacing: int = -3,
    ) -> str:
        """CSAT typography: ratio=96% (장평), spacing=-3% (자간)."""
        b_tag = "<hh:bold/>" if bold else ""
        return (
            f'<hh:charPr id="{cid}" height="{height}" textColor="{color}" '
            f'shadeColor="none" useFontSpace="0" useKerning="1" symMark="NONE" borderFillIDRef="2">'
            f'<hh:fontRef hangul="{font_id}" latin="{font_id}" hanja="{font_id}" '
            f'japanese="{font_id}" other="{font_id}" symbol="{font_id}" user="{font_id}"/>'
            f'<hh:ratio hangul="{ratio}" latin="{ratio}" hanja="{ratio}" japanese="{ratio}" other="{ratio}" symbol="{ratio}" user="{ratio}"/>'
            f'<hh:spacing hangul="{spacing}" latin="{spacing}" hanja="{spacing}" japanese="{spacing}" other="{spacing}" symbol="{spacing}" user="{spacing}"/>'
            f'<hh:relSz hangul="100" latin="100" hanja="100" japanese="100" other="100" symbol="100" user="100"/>'
            f'<hh:offset hangul="0" latin="0" hanja="0" japanese="0" other="0" symbol="0" user="0"/>'
            f"{b_tag}"
            f'<hh:underline type="NONE" shape="SOLID" color="#000000"/>'
            f'<hh:strikeout shape="NONE" color="#000000"/>'
            f'<hh:outline type="NONE"/>'
            f'<hh:shadow type="NONE" color="#C0C0C0" offsetX="10" offsetY="10"/>'
            f"</hh:charPr>"
        )

    char_prs = "".join([
        char_pr(0, 1000, 0, "#000000", False, 96, -3),  # 0: 수능 본문 10pt 함초롬바탕 (장평96, 자간-3)
        char_pr(1, 1000, 1, "#000000", True, 96, -2),   # 1: 수능 문항번호 10pt 굵게 (본문과 높이 완벽 일치)
        char_pr(2, 1650, 1, "#111827", True, 98, -2),   # 2: 시험지 대제목 16.5pt 굵게
        char_pr(3, 940, 1, "#374151", False, 96, -2),   # 3: 부제목 9.4pt
        char_pr(4, 940, 1, "#111827", True, 96, -2),    # 4: 박스/표 헤더 9.4pt 굵게
        char_pr(5, 980, 1, "#1D4ED8", True, 96, -2),    # 5: 정답/해설 강조 파랑
        char_pr(6, 950, 0, "#111111", False, 96, -3),   # 6: 해설 본문 9.5pt
        char_pr(7, 840, 1, "#6B7280", False, 96, -2),   # 7: 출처 태그 8.4pt (해설지용)
    ])

    def para_pr(
        pid: int,
        align: str = "LEFT",
        intent: int = 0,
        left: int = 0,
        prev: int = 0,
        nxt: int = 160,
        line_sp: int = 170,
        keep_next: int = 0,
    ) -> str:
        # IMPORTANT (OWPML Hangul quirk): breakNonLatinWord="BREAK_WORD" is Korean 어절(word) wrap,
        # whereas KEEP_WORD splits Korean mid-word by character!
        return (
            f'<hh:paraPr id="{pid}" tabPrIDRef="0" condense="0" fontLineHeight="0" '
            f'snapToGrid="1" suppressLineNumbers="0" checked="0">'
            f'<hh:align horizontal="{align}" vertical="BASELINE"/>'
            f'<hh:heading type="NONE" idRef="0" level="0"/>'
            f'<hh:breakSetting breakLatinWord="KEEP_WORD" breakNonLatinWord="BREAK_WORD" '
            f'widowOrphan="1" keepWithNext="{keep_next}" keepLines="1" '
            f'pageBreakBefore="0" lineWrap="BREAK"/>'
            f'<hh:autoSpacing eAsianEng="0" eAsianNum="0"/>'
            f"<hh:margin>"
            f'<hc:intent value="{intent}" unit="HWPUNIT"/>'
            f'<hc:left value="{left}" unit="HWPUNIT"/>'
            f'<hc:right value="0" unit="HWPUNIT"/>'
            f'<hc:prev value="{prev}" unit="HWPUNIT"/>'
            f'<hc:next value="{nxt}" unit="HWPUNIT"/>'
            f"</hh:margin>"
            f'<hh:lineSpacing type="PERCENT" value="{line_sp}" unit="HWPUNIT"/>'
            f'<hh:border borderFillIDRef="2" offsetLeft="0" offsetRight="0" offsetTop="0" offsetBottom="0" connect="0" ignoreMargin="0"/>'
            f"</hh:paraPr>"
        )

    para_prs = "".join([
        para_pr(0, "LEFT", 0, 0, 0, 120, 170, 0),              # 0: 기본 좌측정렬
        para_pr(1, "LEFT", -1150, 1150, 100, 140, 170, 1),     # 1: 수능 문항 첫 줄 (내어쓰기 + keepWithNext)
        para_pr(2, "CENTER", 0, 0, 80, 120, 155, 0),           # 2: 중앙정렬 (배너/그림/정답표)
        para_pr(3, "LEFT", 0, 900, 100, 400, 160, 0),          # 3: 상단 문항 끝
        para_pr(4, "LEFT", 0, 100, 50, 120, 168, 0),           # 4: <보기>/<조건> 박스 내부 일반 줄
        para_pr(5, "LEFT", 0, 0, 380, 100, 165, 1),            # 5: 해설 문항 헤더
        para_pr(6, "LEFT", 0, 240, 40, 120, 168, 0),           # 6: 해설 본문
        para_pr(7, "LEFT", 0, 680, 70, 130, 168, 0),           # 7: 독립 수식 줄
        para_pr(8, "LEFT", 0, 1150, 40, 120, 170, 1),          # 8: 문항 중간 요소 (keepWithNext)
        para_pr(9, "LEFT", 0, 900, 100, 400, 160, 0),          # 9: 단 하단 문항 끝 (뒤에 단/쪽 나누기 옴)
        para_pr(10, "LEFT", 0, 900, 100, 400, 160, 0),         # 10: 2페이지+ 상단 문항 끝
        para_pr(11, "CENTER", 0, 0, 60, 180, 150, 0),          # 11: <보기>/<조건> 박스 제목
        para_pr(12, "LEFT", 0, 100, 50, 60, 168, 0),           # 12: <보기>/<조건> 박스 마지막 줄 (상하 여백 400 대칭)
    ])

    def border_fill(bid: int, line_type: str, fill_color: Optional[str] = None, width_mm: str = "0.12 mm") -> str:
        fill_xml = (
            f'<hc:fillBrush><hc:winBrush faceColor="{fill_color}" hatchColor="#000000" alpha="0"/></hc:fillBrush>'
            if fill_color
            else ""
        )
        return (
            f'<hh:borderFill id="{bid}" threeD="0" shadow="0" centerLine="NONE" breakCellSeparateLine="0">'
            f'<hh:slash type="NONE" Crooked="0" isCounter="0"/>'
            f'<hh:backSlash type="NONE" Crooked="0" isCounter="0"/>'
            f'<hh:leftBorder type="{line_type}" width="{width_mm}" color="#222222"/>'
            f'<hh:rightBorder type="{line_type}" width="{width_mm}" color="#222222"/>'
            f'<hh:topBorder type="{line_type}" width="{width_mm}" color="#222222"/>'
            f'<hh:bottomBorder type="{line_type}" width="{width_mm}" color="#222222"/>'
            f'<hh:diagonal type="NONE" width="0.1 mm" color="#000000"/>'
            f"{fill_xml}"
            f"</hh:borderFill>"
        )

    border_fills = "".join([
        border_fill(1, "NONE", None),
        border_fill(2, "NONE", None),
        border_fill(3, "SOLID", "#FFFFFF", "0.15 mm"),  # 수능 <보기>/<조건> 깔끔한 흰 배경 실선 박스
        border_fill(4, "SOLID", "#F3F4F6", "0.15 mm"),  # 배너 메타 / 정답표 헤더
        border_fill(5, "SOLID", "#FFFFFF", "0.12 mm"),  # 정답표 셀
        border_fill(6, "SOLID", "#FFFFFF", "0.4 mm"),   # 수능 상단 배너 테두리
    ])

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'
        f'<hh:head {NS_HEADER} version="1.4" secCnt="1">'
        '<hh:beginNum page="1" footnote="1" endnote="1" pic="1" tbl="1" equation="1"/>'
        "<hh:refList>"
        f'<hh:fontfaces itemCnt="7">{"".join(fontfaces_xml)}</hh:fontfaces>'
        f'<hh:borderFills itemCnt="6">{border_fills}</hh:borderFills>'
        f'<hh:charProperties itemCnt="8">{char_prs}</hh:charProperties>'
        '<hh:tabProperties itemCnt="1">'
        '<hh:tabPr id="0" autoTabLeft="0" autoTabRight="0"/>'
        "</hh:tabProperties>"
        '<hh:numberings itemCnt="1">'
        '<hh:numbering id="1" start="0">'
        '<hh:paraHead start="1" level="1" align="LEFT" useInstWidth="1" autoIndent="1" widthAdjust="0" textOffsetType="PERCENT" textOffset="50" numFormat="DIGIT" charPrIDRef="4294967295" checkable="0">^1.</hh:paraHead>'
        "</hh:numbering>"
        "</hh:numberings>"
        f'<hh:paraProperties itemCnt="13">{para_prs}</hh:paraProperties>'
        '<hh:styles itemCnt="1">'
        '<hh:style id="0" type="PARA" name="바탕글" engName="Normal" paraPrIDRef="0" charPrIDRef="0" nextStyleIDRef="0" langID="1042" lockForm="0"/>'
        "</hh:styles>"
        "</hh:refList>"
        '<hh:compatibleDocument targetProgram="HWP201X"><hh:layoutCompatibility/></hh:compatibleDocument>'
        '<hh:docOption><hh:linkinfo path="" pageInherit="0" footnoteInherit="0"/></hh:docOption>'
        '<hh:trackchageConfig flags="56"/>'
        "</hh:head>"
    )


def estimate_problem_height_hwp(prob: Dict[str, Any], figures_dir: Path) -> int:
    """Estimate vertical height of a rendered problem in HWPUNIT to align bottom problems at page midpoint."""
    h = 0
    stem_plain = re.sub(r"\$[^$]+\$", "XXXXXX", prob["stem"])
    lines = max(1, (len(stem_plain) + 24) // 25)
    h += lines * 1750 + 300
    fig_name = prob.get("figure")
    if fig_name:
        fp = figures_dir / fig_name
        if fp.exists():
            with Image.open(fp) as im:
                pw, ph = im.size
            h += int(round(10800 * (ph / pw))) + 500
    box = prob.get("box")
    if box:
        n_lines = len(box["lines"]) + (1 if box.get("title") else 0)
        h += n_lines * 1650 + 700
    choices = prob.get("choices")
    if prob.get("type", "multiple_choice") == "multiple_choice" and choices:
        has_mat = any("pmatrix" in c or "bmatrix" in c for c in choices)
        if has_mat:
            h += 3 * 2700 + 300
        else:
            max_cw = max(len(c) for c in choices)
            h += (1200 if max_cw <= 14 else 2300) + 300
    else:
        h += 600
    return h


def make_vertical_spacers(gap_hwp: int, idgen: IdGen) -> List[str]:
    """Emit empty spacer paragraphs (each ~1700 HWPUNIT) to push bottom problem to page midpoint."""
    n = max(1, min(18, int(round(gap_hwp / 1700))))
    return [make_para('<hp:run charPrIDRef="0"><hp:t/></hp:run>', para_pr_id=0, idgen=idgen) for _ in range(n)]


def build_section_xml(
    data: Dict[str, Any],
    figures_dir: Path,
) -> Tuple[str, List[Tuple[str, Path]]]:
    """Build CSAT layout: EXACTLY 4 problems per page (top 2 + midpoint 2)."""
    idgen = IdGen(200000)
    embedded_images: List[Tuple[str, Path]] = []
    paras: List[str] = []

    sec_pr = (
        '<hp:secPr id="" textDirection="HORIZONTAL" spaceColumns="2268" tabStop="8000" '
        'outlineShapeIDRef="1" memoShapeIDRef="0" textVerticalWidthHead="0" masterPageCnt="0">'
        '<hp:grid lineGrid="0" charGrid="0" wonggojiFormat="0"/>'
        '<hp:startNum pageStartsOn="BOTH" page="0" pic="0" tbl="0" equation="0"/>'
        '<hp:visibility hideFirstHeader="0" hideFirstFooter="0" hideFirstMasterPage="0" '
        'border="SHOW_ALL" fill="SHOW_ALL" hideFirstPageNum="0" hideFirstEmptyLine="0" showLineNumber="0"/>'
        '<hp:lineNumberShape restartType="0" countBy="0" distance="0" startNumber="0"/>'
        '<hp:pagePr landscape="WIDELY" width="59528" height="84188" gutterType="LEFT_ONLY">'
        '<hp:margin header="2268" footer="2268" gutter="0" left="5669" right="5669" top="3685" bottom="3685"/>'
        "</hp:pagePr>"
        '<hp:footNotePr><hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar=")" supscript="0"/>'
        '<hp:noteLine length="-1" type="SOLID" width="0.12 mm" color="#000000"/>'
        '<hp:noteSpacing betweenNotes="283" belowLine="567" aboveLine="850"/>'
        '<hp:numbering type="CONTINUOUS" newNum="1"/>'
        '<hp:placement place="EACH_COLUMN" beneathText="0"/></hp:footNotePr>'
        '<hp:endNotePr><hp:autoNumFormat type="DIGIT" userChar="" prefixChar="" suffixChar=")" supscript="0"/>'
        '<hp:noteLine length="14692344" type="SOLID" width="0.12 mm" color="#000000"/>'
        '<hp:noteSpacing betweenNotes="0" belowLine="567" aboveLine="850"/>'
        '<hp:numbering type="CONTINUOUS" newNum="1"/>'
        '<hp:placement place="END_OF_DOCUMENT" beneathText="0"/></hp:endNotePr>'
        '<hp:pageBorderFill type="BOTH" borderFillIDRef="1" textBorder="PAPER" headerInside="0" footerInside="0" fillArea="PAPER">'
        '<hp:offset left="1417" right="1417" top="1417" bottom="1417"/></hp:pageBorderFill>'
        "</hp:secPr>"
    )
    col_pr_1 = (
        '<hp:ctrl>'
        '<hp:colPr id="" type="NEWSPAPER" layout="LEFT" colCount="1" sameSz="1" sameGap="0"/>'
        "</hp:ctrl>"
    )
    col_pr_2 = (
        '<hp:ctrl>'
        '<hp:colPr id="" type="NEWSPAPER" layout="LEFT" colCount="2" sameSz="1" sameGap="2268">'
        '<hp:colLine type="SOLID" width="0.12 mm" color="#BDBDBD"/>'
        "</hp:colPr>"
        "</hp:ctrl>"
    )

    title = data.get("title", "2026학년도 대학수학능력시험 형식 평가")
    subtitle = data.get("subtitle", "")

    banner_tbl = make_csat_banner_table(title, subtitle, idgen=idgen, width=48190)
    paras.append(
        make_para(
            f'<hp:run charPrIDRef="0">{sec_pr}{col_pr_1}</hp:run>{banner_tbl}',
            para_pr_id=2,
            idgen=idgen,
        )
    )

    for idx, prob in enumerate(data["problems"]):
        num = prob["number"]
        qtype = prob.get("type", "multiple_choice")
        stem_lines = [ln.strip() for ln in prob["stem"].split("\n") if ln.strip()]

        pos_in_page = idx % 4  # 0=TL, 1=BL, 2=TR, 3=BR
        p_break = 1 if (idx > 0 and pos_in_page == 0) else 0
        c_break = 1 if (pos_in_page == 2) else 0
        col_ctrl = col_pr_2 if idx == 0 else ""

        first_stem = stem_lines[0] if stem_lines else ""
        first_runs = (
            f'<hp:run charPrIDRef="1">{col_ctrl}<hp:t>{num}. </hp:t></hp:run>'
            + render_runs(first_stem, char_pr_id=0, idgen=idgen, base_unit=1000)
        )
        paras.append(
            make_para(first_runs, para_pr_id=1, idgen=idgen, page_break=p_break, column_break=c_break)
        )

        for extra_ln in stem_lines[1:]:
            if extra_ln.startswith("$$") and extra_ln.endswith("$$"):
                paras.append(
                    make_para(
                        render_runs(f"${extra_ln[2:-2].strip()}$", char_pr_id=0, idgen=idgen, base_unit=1000),
                        para_pr_id=7,
                        idgen=idgen,
                    )
                )
            else:
                paras.append(
                    make_para(
                        render_runs(extra_ln, char_pr_id=0, idgen=idgen, base_unit=1000),
                        para_pr_id=8,
                        idgen=idgen,
                    )
                )

        fig_name = prob.get("figure")
        if fig_name:
            fig_path = figures_dir / fig_name
            if not fig_path.exists():
                raise FileNotFoundError(f"Figure not found: {fig_path}")
            bin_id = f"fig_{num}"
            embedded_images.append((bin_id, fig_path))
            paras.append(
                make_para(
                    make_image_run(bin_id, fig_path, idgen=idgen, target_width_hwp=10800),
                    para_pr_id=2,
                    idgen=idgen,
                )
            )

        box = prob.get("box")
        if box:
            paras.append(
                make_para(
                    make_box_table(box.get("title"), box["lines"], idgen=idgen),
                    para_pr_id=8,
                    idgen=idgen,
                )
            )

        end_para_pr = 3 if pos_in_page in (0, 2) else 9
        choices = prob.get("choices")
        if qtype == "multiple_choice" and choices:
            paras.append(
                make_para(
                    make_choices_table(choices, idgen=idgen),
                    para_pr_id=end_para_pr,
                    idgen=idgen,
                )
            )
        else:
            paras.append(make_para('<hp:run charPrIDRef="0"><hp:t/></hp:run>', end_para_pr, idgen))

        if pos_in_page in (0, 2):
            target_half = 31500 if idx < 4 else 35500
            est_h = estimate_problem_height_hwp(prob, figures_dir)
            gap = max(2500, target_half - est_h)
            paras.extend(make_vertical_spacers(gap, idgen))

    paras.append(
        make_para(
            '<hp:run charPrIDRef="2"><hp:t>정답 및 상세 해설</hp:t></hp:run>',
            para_pr_id=2,
            idgen=idgen,
            page_break=1,
        )
    )
    paras.append(
        make_para(
            make_answer_summary_table(data["problems"], idgen=idgen),
            para_pr_id=2,
            idgen=idgen,
        )
    )

    for prob in data["problems"]:
        num = prob["number"]
        src = prob.get("source", "")
        ans = prob["answer_display"]
        src_tag = f"  ({src})" if src else ""
        sol_hdr = (
            f'<hp:run charPrIDRef="1"><hp:t>{num:02d}. </hp:t></hp:run>'
            f'<hp:run charPrIDRef="5"><hp:t>[정답] </hp:t></hp:run>'
            + render_runs(ans, char_pr_id=5, idgen=idgen, base_unit=960)
            + (f'<hp:run charPrIDRef="7"><hp:t>{xml_escape(src_tag)}</hp:t></hp:run>' if src_tag else "")
        )
        paras.append(make_para(sol_hdr, para_pr_id=5, idgen=idgen))
        for step in prob["solution_steps"]:
            s_strip = step.strip()
            if s_strip.startswith("$$") and s_strip.endswith("$$"):
                paras.append(
                    make_para(
                        render_runs(f"${s_strip[2:-2].strip()}$", char_pr_id=6, idgen=idgen, base_unit=950),
                        para_pr_id=7,
                        idgen=idgen,
                    )
                )
            else:
                paras.append(
                    make_para(
                        render_runs(s_strip, char_pr_id=6, idgen=idgen, base_unit=950),
                        para_pr_id=6,
                        idgen=idgen,
                    )
                )

    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>'
        f"<hs:sec {NS_HEADER}>"
        f"{''.join(paras)}"
        "</hs:sec>"
    )
    return xml, embedded_images


def build_content_hpf(title: str, embedded_images: List[Tuple[str, Path]]) -> str:
    img_items = "\n".join(
        f'    <opf:item id="{bin_id}" href="BinData/{bin_id}.png" media-type="image/png" isEmbeded="1"/>'
        for bin_id, _ in embedded_images
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>
<opf:package xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app" xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph" xmlns:hp10="http://www.hancom.co.kr/hwpml/2016/paragraph" xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" xmlns:hc="http://www.hancom.co.kr/hwpml/2011/core" xmlns:hh="http://www.hancom.co.kr/hwpml/2011/head" xmlns:hhs="http://www.hancom.co.kr/hwpml/2011/history" xmlns:hm="http://www.hancom.co.kr/hwpml/2011/master-page" xmlns:hpf="http://www.hancom.co.kr/schema/2011/hpf" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:opf="http://www.idpf.org/2007/opf/" xmlns:ooxmlchart="http://www.hancom.co.kr/hwpml/2016/ooxmlchart" xmlns:hwpunitchar="http://www.hancom.co.kr/hwpml/2016/HwpUnitChar" xmlns:epub="http://www.idpf.org/2007/ops" xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0" version="" unique-identifier="" id="">
  <opf:metadata>
    <opf:title>{xml_escape(title)}</opf:title>
    <opf:language>ko</opf:language>
    <opf:meta name="creator" content="text">ym-math-hwpx</opf:meta>
  </opf:metadata>
  <opf:manifest>
    <opf:item id="header" href="Contents/header.xml" media-type="application/xml"/>
    <opf:item id="section0" href="Contents/section0.xml" media-type="application/xml"/>
    <opf:item id="settings" href="settings.xml" media-type="application/xml"/>
{img_items}
  </opf:manifest>
  <opf:spine>
    <opf:itemref idref="header" linear="yes"/>
    <opf:itemref idref="section0" linear="yes"/>
  </opf:spine>
</opf:package>
"""


VERSION_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>
<hv:HCFVersion xmlns:hv="http://www.hancom.co.kr/hwpml/2011/version" tagetApplication="WORDPROCESSOR" major="5" minor="1" micro="1" buildNumber="0" os="1" xmlVersion="1.4" application="Hancom Office Hangul" appVersion="11, 0, 0, 2129 WIN32LEWindows_Unknown_Version"/>
"""

CONTAINER_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>
<ocf:container xmlns:ocf="urn:oasis:names:tc:opendocument:xmlns:container" xmlns:hpf="http://www.hancom.co.kr/schema/2011/hpf">
  <ocf:rootfiles>
    <ocf:rootfile full-path="Contents/content.hpf" media-type="application/hwpml-package+xml"/>
  </ocf:rootfiles>
</ocf:container>
"""

MANIFEST_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>
<odf:manifest xmlns:odf="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"/>
"""

SETTINGS_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes" ?>
<ha:HWPApplicationSetting xmlns:ha="http://www.hancom.co.kr/hwpml/2011/app" xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0">
  <ha:CaretPosition listIDRef="0" paraIDRef="0" pos="0"/>
</ha:HWPApplicationSetting>
"""


def build_hwpx(json_path: Path, figures_dir: Path, out_path: Path) -> None:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    header_xml = build_header_xml()
    section_xml, embedded_images = build_section_xml(data, figures_dir)
    content_hpf = build_content_hpf(data.get("title", "수학 시험지"), embedded_images)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w") as zf:
        zf.writestr("mimetype", "application/hwp+zip", compress_type=zipfile.ZIP_STORED)
        zf.writestr("version.xml", VERSION_XML, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("settings.xml", SETTINGS_XML, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("META-INF/container.xml", CONTAINER_XML, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("META-INF/manifest.xml", MANIFEST_XML, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("Contents/content.hpf", content_hpf, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("Contents/header.xml", header_xml, compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("Contents/section0.xml", section_xml, compress_type=zipfile.ZIP_DEFLATED)
        for bin_id, img_path in embedded_images:
            zf.write(img_path, arcname=f"BinData/{bin_id}.png", compress_type=zipfile.ZIP_DEFLATED)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build CSAT 4-per-page HWPX from math problems JSON")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--figures", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    build_hwpx(args.input, args.figures, args.output)
    print(f"[OK] Built HWPX (v3.9 CSAT 4/page + Native Auto-Metric Equations): {args.output}")


if __name__ == "__main__":
    main()
