from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pymupdf


SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))

import translate_academic_pdf as tap  # noqa: E402


def raw_line(text: str, bbox: tuple[float, float, float, float], size: float) -> dict:
    return {
        "bbox": bbox,
        "spans": [{"text": text, "size": size, "color": 0}],
    }


class SemanticBlockTests(unittest.TestCase):
    def test_publisher_header_doi_and_title_are_separate(self) -> None:
        raw = {
            "lines": [
                raw_line("Article", (40, 95, 72, 105), 10),
                raw_line("https://doi.org/10.1234/example", (400, 96, 560, 105), 8),
                raw_line("A layout-preserving approach to", (40, 114, 500, 140), 26),
                raw_line("academic PDF translation", (40, 142, 470, 168), 26),
            ]
        }
        groups = tap.split_semantic_lines(raw, page_width=600)
        self.assertEqual([tap.group_text(group) for group in groups], [
            "Article",
            "https://doi.org/10.1234/example",
            "A layout-preserving approach to academic PDF translation",
        ])

    def test_url_only_group_is_not_translated(self) -> None:
        self.assertFalse(tap.should_translate("https://doi.org/10.1234/example"))


class PreservationTests(unittest.TestCase):
    def test_vector_figure_pixels_survive_overlay(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            source_path = Path(directory) / "source.pdf"
            output_path = Path(directory) / "output.pdf"
            document = pymupdf.open()
            page = document.new_page(width=300, height=300)
            page.draw_rect((120, 80, 260, 220), color=(0, 0, 1), fill=(1, 0.2, 0.2))
            page.insert_text((20, 42), "English body text", fontsize=11)
            document.save(source_path)
            document.close()

            document = pymupdf.open(source_path)
            block = tap.TextBlock(
                page_number=1,
                rect=pymupdf.Rect(18, 27, 112, 46),
                source="English body text",
                font_size=11,
                color=0,
                align=pymupdf.TEXT_ALIGN_LEFT,
                line_count=1,
                translated="中文正文",
            )
            inserted, failures = tap.overlay_translations(document, [block])
            document.save(output_path, garbage=0, clean=False)
            document.close()
            self.assertEqual((inserted, failures), (1, 0))

            source = pymupdf.open(source_path)
            output = pymupdf.open(output_path)
            source_rgb = tap.render_rgb(source[0], 1.0)
            output_rgb = tap.render_rgb(output[0], 1.0)
            np.testing.assert_array_equal(
                source_rgb[80:220, 120:260],
                output_rgb[80:220, 120:260],
            )
            source.close()
            output.close()


class CacheTests(unittest.TestCase):
    def test_cache_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cache.jsonl"
            cache = tap.TranslationCache(path)
            key = cache.make_key("model", "eng_Latn", "zho_Hans", "hello")
            cache.put(key, "hello", "你好")
            self.assertEqual(tap.TranslationCache(path).get(key), "你好")


if __name__ == "__main__":
    unittest.main()
