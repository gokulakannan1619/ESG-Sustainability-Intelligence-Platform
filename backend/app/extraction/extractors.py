from __future__ import annotations

import io
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
import openpyxl
import pdfplumber
import pytesseract
from docx import Document as DocxDocument
from PIL import Image

logger = logging.getLogger(__name__)

tesseract_cmd = os.getenv("TESSERACT_CMD")
if tesseract_cmd and Path(tesseract_cmd).exists():
    pytesseract.pytesseract.tesseract_cmd = tesseract_cmd


@dataclass
class ExtractedChunk:
    chunk_index: int
    content: str
    page_number: int | None = None
    paragraph_ref: str | None = None
    excel_sheet: str | None = None
    cell_ref: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExtractionResult:
    chunks: list[ExtractedChunk]
    metadata: dict[str, Any]
    warnings: list[str] = field(default_factory=list)


def _extract_digital_pdf(file_path: Path) -> ExtractionResult:
    chunks: list[ExtractedChunk] = []
    warnings: list[str] = []
    idx = 0

    with fitz.open(file_path) as doc:
        page_count = len(doc)
        for page_num in range(page_count):
            page = doc[page_num]
            raw_text = page.get_text("text") or ""
            paragraphs = [p.strip() for p in raw_text.split("\n\n") if p.strip()]
            for p_idx, para in enumerate(paragraphs, start=1):
                chunks.append(
                    ExtractedChunk(
                        chunk_index=idx,
                        content=para,
                        page_number=page_num + 1,
                        paragraph_ref=f"Para {p_idx}",
                        metadata={"extraction_method": "pymupdf_text"},
                    )
                )
                idx += 1

    try:
        with pdfplumber.open(file_path) as pdf:
            for p_idx, page in enumerate(pdf.pages, start=1):
                tables = page.extract_tables() or []
                for t_idx, table in enumerate(tables, start=1):
                    for r_idx, row in enumerate(table, start=1):
                        cleaned = [str(cell).strip() if cell is not None else "" for cell in row]
                        row_text = " | ".join(c for c in cleaned if c)
                        if row_text:
                            chunks.append(
                                ExtractedChunk(
                                    chunk_index=idx,
                                    content=row_text,
                                    page_number=p_idx,
                                    paragraph_ref=f"Table {t_idx} Row {r_idx}",
                                    metadata={"extraction_method": "pdfplumber_table"},
                                )
                            )
                            idx += 1
    except Exception as exc:
        warnings.append(f"Table extraction warning: {exc}")

    return ExtractionResult(
        chunks=chunks,
        metadata={"page_count": page_count, "extractor": "digital_pdf"},
        warnings=warnings,
    )


def _rapidocr_subprocess(img: Image.Image) -> tuple[str, float | None]:
    """Run RapidOCR in a short-lived subprocess so ONNX memory is reclaimed immediately."""
    import json
    import subprocess
    import sys
    import tempfile

    bounded = img.convert("RGB")
    if max(bounded.size) > 1600:
        bounded.thumbnail((1600, 1600))

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        bounded.save(tmp_path, format="PNG")
        script = (
            "import json, sys, numpy as np; "
            "from PIL import Image; "
            "from rapidocr_onnxruntime import RapidOCR; "
            "img = np.array(Image.open(sys.argv[1]).convert('RGB')); "
            "res, _ = RapidOCR()(img); "
            "lines = [str(i[1]).strip() for i in (res or []) "
            "if len(i) >= 2 and str(i[1]).strip()]; "
            "scores = [float(i[2]) for i in (res or []) if len(i) >= 3]; "
            "conf = round(sum(scores)/len(scores), 4) if scores else None; "
            "print(json.dumps({'text': '\\n'.join(lines), 'conf': conf}))"
        )
        proc = subprocess.run(
            [sys.executable, "-c", script, str(tmp_path)],
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            payload = json.loads(proc.stdout.strip().splitlines()[-1])
            return str(payload.get("text", "")), payload.get("conf")
        stderr_snippet = (proc.stderr or "").strip()[:300]
        logger.warning(
            "RapidOCR subprocess exited with code %s: %s",
            proc.returncode,
            stderr_snippet,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"OCR subprocess failed (exit {proc.returncode}): {stderr_snippet}")
        return "", None
    except subprocess.TimeoutExpired as exc:
        logger.warning("RapidOCR subprocess timed out after 90s")
        raise RuntimeError("OCR processing timed out") from exc
    finally:
        tmp_path.unlink(missing_ok=True)


def _ocr_image(img: Image.Image) -> tuple[str, float | None]:
    try:
        text = pytesseract.image_to_string(img)
        conf_val: float | None = None
        try:
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            confs = [
                float(c)
                for c in data.get("conf", [])
                if str(c).lstrip("-").isdigit() and int(c) >= 0
            ]
            if confs:
                conf_val = round(sum(confs) / len(confs) / 100.0, 4)
        except Exception:
            conf_val = None
        return text.strip(), conf_val
    except pytesseract.TesseractNotFoundError:
        default_rapidocr = "0" if os.getenv("FLASK_ENV") == "production" else "1"
        if os.getenv("ENABLE_RAPIDOCR", default_rapidocr) != "1":
            logger.info("Tesseract unavailable and ENABLE_RAPIDOCR!=1; skipping local OCR")
            return "", None
        return _rapidocr_subprocess(img)


def _extract_ocr_file(file_path: Path, is_pdf: bool) -> ExtractionResult:
    chunks: list[ExtractedChunk] = []
    warnings: list[str] = []
    idx = 0

    try:
        if is_pdf:
            with fitz.open(file_path) as doc:
                page_count = len(doc)
                for page_num in range(page_count):
                    pix = doc[page_num].get_pixmap(dpi=200)
                    img = Image.open(io.BytesIO(pix.tobytes("png")))
                    text, conf = _ocr_image(img)
                    if text:
                        chunks.append(
                            ExtractedChunk(
                                chunk_index=idx,
                                content=text,
                                page_number=page_num + 1,
                                paragraph_ref="OCR Page",
                                metadata={
                                    "extraction_method": "tesseract_ocr",
                                    "ocr_confidence": conf,
                                },
                            )
                        )
                        idx += 1
                meta = {"page_count": page_count, "extractor": "scanned_pdf_ocr"}
        else:
            with Image.open(file_path) as img:
                text, conf = _ocr_image(img)
            if text:
                chunks.append(
                    ExtractedChunk(
                        chunk_index=0,
                        content=text,
                        page_number=1,
                        paragraph_ref="OCR Image",
                        metadata={"extraction_method": "tesseract_ocr", "ocr_confidence": conf},
                    )
                )
            meta = {"page_count": 1, "extractor": "image_ocr"}
    except pytesseract.TesseractNotFoundError as exc:
        raise RuntimeError(
            "Tesseract OCR executable not found. Install Tesseract OCR and set TESSERACT_CMD."
        ) from exc

    return ExtractionResult(chunks=chunks, metadata=meta, warnings=warnings)


def _extract_excel(file_path: Path) -> ExtractionResult:
    """Extract all sheets (including hidden), merged cells, formulas, and stored values."""
    wb_formulas = openpyxl.load_workbook(file_path, data_only=False)
    wb_values = openpyxl.load_workbook(file_path, data_only=True)

    chunks: list[ExtractedChunk] = []
    sheet_summaries: list[dict[str, Any]] = []
    idx = 0

    for sheet_name in wb_formulas.sheetnames:
        ws_f = wb_formulas[sheet_name]
        ws_v = wb_values[sheet_name]
        is_hidden = ws_f.sheet_state != "visible"
        sheet_summaries.append({"name": sheet_name, "hidden": is_hidden})

        # Map merged cells to top-left anchor value
        merged_lookup: dict[tuple[int, int], Any] = {}
        for merged_range in ws_f.merged_cells.ranges:
            anchor_val = ws_v.cell(merged_range.min_row, merged_range.min_col).value
            if anchor_val is None:
                anchor_val = ws_f.cell(merged_range.min_row, merged_range.min_col).value
            for r in range(merged_range.min_row, merged_range.max_row + 1):
                for c in range(merged_range.min_col, merged_range.max_col + 1):
                    merged_lookup[(r, c)] = anchor_val

        for row_idx in range(1, ws_f.max_row + 1):
            row_parts: list[str] = []
            first_coord = f"A{row_idx}"
            formulas_in_row: list[str] = []

            for col_idx in range(1, ws_f.max_column + 1):
                cell_f = ws_f.cell(row_idx, col_idx)
                cell_v = ws_v.cell(row_idx, col_idx)
                raw_formula = cell_f.value
                stored_val = cell_v.value

                if stored_val is None and (row_idx, col_idx) in merged_lookup:
                    stored_val = merged_lookup[(row_idx, col_idx)]

                display_val = stored_val if stored_val is not None else raw_formula
                if display_val is not None and str(display_val).strip():
                    if len(row_parts) == 0:
                        first_coord = cell_f.coordinate
                    row_parts.append(f"{cell_f.coordinate}: {display_val}")
                if isinstance(raw_formula, str) and raw_formula.startswith("="):
                    formulas_in_row.append(f"{cell_f.coordinate}={raw_formula}")

            if row_parts:
                chunks.append(
                    ExtractedChunk(
                        chunk_index=idx,
                        content=" | ".join(row_parts),
                        excel_sheet=sheet_name,
                        cell_ref=first_coord,
                        metadata={
                            "extraction_method": "openpyxl",
                            "sheet_hidden": is_hidden,
                            "formulas": formulas_in_row,
                        },
                    )
                )
                idx += 1

    wb_formulas.close()
    wb_values.close()
    return ExtractionResult(
        chunks=chunks,
        metadata={"sheets": sheet_summaries, "extractor": "excel_openpyxl"},
    )


def _extract_word(file_path: Path) -> ExtractionResult:
    doc = DocxDocument(str(file_path))
    chunks: list[ExtractedChunk] = []
    idx = 0

    for p_idx, para in enumerate(doc.paragraphs, start=1):
        text = para.text.strip()
        if text:
            style_name = para.style.name if para.style else "Normal"
            chunks.append(
                ExtractedChunk(
                    chunk_index=idx,
                    content=text,
                    paragraph_ref=f"{style_name} Para {p_idx}",
                    metadata={"extraction_method": "python_docx"},
                )
            )
            idx += 1

    for t_idx, table in enumerate(doc.tables, start=1):
        for r_idx, row in enumerate(table.rows, start=1):
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                chunks.append(
                    ExtractedChunk(
                        chunk_index=idx,
                        content=row_text,
                        paragraph_ref=f"Table {t_idx} Row {r_idx}",
                        metadata={"extraction_method": "python_docx_table"},
                    )
                )
                idx += 1

    return ExtractionResult(
        chunks=chunks,
        metadata={"extractor": "word_docx"},
    )


def extract_document(file_path: Path, document_type: str) -> ExtractionResult:
    """Dispatch document extraction by detected type while preserving source anchors."""
    if document_type == "pdf_digital":
        result = _extract_digital_pdf(file_path)
        if not result.chunks:
            # Fallback to OCR if digital PDF has no selectable text
            return _extract_ocr_file(file_path, is_pdf=True)
        return result
    if document_type == "pdf_scanned":
        return _extract_ocr_file(file_path, is_pdf=True)
    if document_type == "image":
        return _extract_ocr_file(file_path, is_pdf=False)
    if document_type == "excel":
        return _extract_excel(file_path)
    if document_type == "word":
        return _extract_word(file_path)
    raise ValueError(f"Unsupported document_type: {document_type}")
