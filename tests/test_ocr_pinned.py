"""
The PDF pipeline pins RapidOCR explicitly, so every registrar OCRs the same way (ragnart/ingest.py _build_converter).

Docling's default is OcrAutoOptions, which picks ocrmac on macOS and RapidOCR on Linux. The pin must equal what
docling's auto model builds for RapidOCR on Linux, so Linux output does not change.
"""

from __future__ import annotations

from docling.datamodel.accelerator_options import AcceleratorDevice
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    ConvertPipelineOptions,
    OcrAutoOptions,
    RapidOcrOptions,
    ThreadedPdfPipelineOptions,
)

import ragnart.ingest as ingest


def _pipeline_options(input_format):
    return ingest._build_converter().format_to_options[input_format].pipeline_options


def test_pdf_pipeline_runs_ocr_with_rapidocr():
    opts = _pipeline_options(InputFormat.PDF)

    assert isinstance(opts, ThreadedPdfPipelineOptions)
    assert opts.do_ocr is True
    assert isinstance(opts.ocr_options, RapidOcrOptions)


def test_pdf_ocr_options_equal_what_docling_auto_builds_on_linux():
    # docling/models/stages/ocr/auto_ocr_model.py builds, for RapidOCR on Linux:
    #   RapidOcrOptions(backend="onnxruntime", bitmap_area_threshold=<auto>, force_full_page_ocr=<auto>)
    # with lang left at RapidOcrOptions' default. The pin must match that object field for field.
    auto = OcrAutoOptions()
    linux_auto_equivalent = RapidOcrOptions(
        backend="onnxruntime",
        bitmap_area_threshold=auto.bitmap_area_threshold,
        force_full_page_ocr=auto.force_full_page_ocr,
    )

    assert _pipeline_options(InputFormat.PDF).ocr_options == linux_auto_equivalent


def test_pdf_pipeline_stays_on_cpu():
    assert _pipeline_options(InputFormat.PDF).accelerator_options.device == AcceleratorDevice.CPU


def test_docx_and_pptx_have_no_ocr_options():
    for input_format in (InputFormat.DOCX, InputFormat.PPTX):
        opts = _pipeline_options(input_format)
        assert type(opts) is ConvertPipelineOptions
        assert not hasattr(opts, "ocr_options")
