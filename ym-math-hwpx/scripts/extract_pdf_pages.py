#!/usr/bin/env python3
"""Extract selected pages from a PDF as high-resolution PNG images using pypdfium2."""

import argparse
from pathlib import Path
import pypdfium2 as pdfium


def extract_pages(pdf_path: Path, pages: list[int], out_dir: Path, scale: float = 2.5) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(str(pdf_path))
    total = len(doc)
    for p in pages:
        if p < 1 or p > total:
            raise ValueError(f"Page {p} out of range (1..{total})")
        page = doc[p - 1]
        bitmap = page.render(scale=scale)
        pil_img = bitmap.to_pil()
        out_file = out_dir / f"page_{p:03d}.png"
        pil_img.save(out_file)
        print(f"[OK] Saved {out_file} ({pil_img.size[0]}x{pil_img.size[1]})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract PDF pages to PNG")
    parser.add_argument("--pdf", required=True, type=Path)
    parser.add_argument("--pages", required=True, help="Comma-separated 1-indexed pages, e.g. 8,9,10")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--scale", type=float, default=2.5)
    args = parser.parse_args()
    page_list = [int(x.strip()) for x in args.pages.split(",") if x.strip()]
    extract_pages(args.pdf, page_list, args.out, args.scale)


if __name__ == "__main__":
    main()
