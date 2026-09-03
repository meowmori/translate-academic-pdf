#!/usr/bin/env python3
"""Translate academic PDFs while preserving figures and the original layout.

The source page is never rasterized or redacted. Translated prose is written as
an overlay, which avoids a PDF failure mode where redacting a text-containing
Form XObject also removes figures or unrelated author text.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import html
import json
import os
import re
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import numpy as np
import pymupdf


DEFAULT_MODEL = "facebook/nllb-200-distilled-600M"
CACHE_VERSION = 1
WORD = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+(?:[-'][A-Za-zÀ-ÖØ-öø-ÿ]+)*")
URL_OR_EMAIL = re.compile(r"https?://\S+|www\.\S+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
TARGET_SHORT_NAMES = {
    "zho_Hans": "zh",
    "zho_Hant": "zh-Hant",
    "eng_Latn": "en",
    "fra_Latn": "fr",
    "deu_Latn": "de",
    "spa_Latn": "es",
    "jpn_Jpan": "ja",
    "kor_Hang": "ko",
}
ZH_HEADINGS = {
    "abstract": "摘要",
    "keywords": "关键词",
    "introduction": "引言",
    "background": "背景",
    "method": "方法",
    "methods": "方法",
    "experiment": "实验",
    "experiments": "实验",
    "result": "结果",
    "results": "结果",
    "discussion": "讨论",
    "conclusion": "结论",
    "conclusions": "结论",
    "limitations": "局限性",
    "appendix": "附录",
    "references": "参考文献",
    "acknowledgments": "致谢",
    "acknowledgements": "致谢",
    "related work": "相关工作",
    "broader impact": "更广泛影响",
}
DEFAULT_ZH_GLOSSARY = {
    "keywords": "关键词",
    "stochastic magnetic tunnel junction": "随机磁隧道结",
    "magnetic tunnel junction": "磁隧道结",
    "variational autoencoder": "变分自动编码器",
    "recurrent neural network": "循环神经网络",
    "self-supervised learning": "自监督学习",
    "reinforcement learning": "强化学习",
    "model predictive control": "模型预测控制",
    "Monte Carlo tree search": "蒙特卡洛树搜索",
    "joint-embedding predictive architecture": "联合嵌入预测架构",
    "diffusion policy": "扩散策略",
    "action diffusion": "动作扩散",
    "visuomotor policy": "视觉运动策略",
    "diffusion model": "扩散模型",
    "in-memory computing": "存内计算",
    "probabilistic computing": "概率计算",
    "probabilistic bit": "概率比特",
    "world model": "世界模型",
    "latent space": "潜空间",
}
ZH_POST_REPLACEMENTS = {
    "世界模特": "世界模型",
    "世界榜样": "世界模型",
    "代理商": "智能体",
    "代理人": "智能体",
    "复发神经网络": "循环神经网络",
    "变量自动编码器": "变分自动编码器",
    "高西": "高斯",
    "政策": "策略",
}


@dataclass
class Line:
    rect: pymupdf.Rect
    text: str
    font_size: float
    color: int


@dataclass
class TextBlock:
    page_number: int
    rect: pymupdf.Rect
    source: str
    font_size: float
    color: int
    align: int
    line_count: int
    translated: str = ""
    chunks: list[str] = field(default_factory=list)
    protected: list[list[str]] = field(default_factory=list)
    background: tuple[float, float, float] = (1.0, 1.0, 1.0)


class TranslationCache:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.items: dict[str, str] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    item = json.loads(line)
                    self.items[item["key"]] = item["translation"]
                except (json.JSONDecodeError, KeyError, TypeError):
                    continue

    @staticmethod
    def make_key(model: str, src_lang: str, tgt_lang: str, text: str) -> str:
        payload = json.dumps(
            [CACHE_VERSION, model, src_lang, tgt_lang, text],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, key: str) -> str | None:
        return self.items.get(key)

    def put(self, key: str, source: str, translation: str) -> None:
        if key in self.items:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        record = {"key": key, "source": source, "translation": translation}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        self.items[key] = translation


class NLLBTranslator:
    def __init__(
        self,
        model_name: str,
        src_lang: str,
        tgt_lang: str,
        device_name: str,
        batch_size: int,
        cache: TranslationCache,
    ) -> None:
        self.model_name = model_name
        self.src_lang = src_lang
        self.tgt_lang = tgt_lang
        self.batch_size = batch_size
        self.cache = cache
        self.device_name = device_name
        self.device = None
        self.torch = None
        self.tokenizer = None
        self.model = None
        self.forced_bos_token_id = None
        print(f"translator configured device={device_name}, batch_size={batch_size}", flush=True)

    def _ensure_loaded(self) -> None:
        if self.model is not None:
            return
        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self.torch = torch
        self.device = choose_device(self.device_name, torch)
        self.tokenizer = AutoTokenizer.from_pretrained(self.model_name, src_lang=self.src_lang)
        dtype = torch.float16 if self.device.type == "cuda" else torch.float32
        model_args = {"use_safetensors": False} if "nllb" in self.model_name.lower() else {}
        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            self.model_name, torch_dtype=dtype, **model_args
        )
        self.model.to(self.device)
        self.model.eval()
        self.forced_bos_token_id = self.tokenizer.convert_tokens_to_ids(self.tgt_lang)
        if self.forced_bos_token_id in (None, self.tokenizer.unk_token_id):
            raise ValueError(f"Unknown target language token: {self.tgt_lang}")
        print(f"  loaded model on {self.device}", flush=True)

    def translate(self, texts: list[str]) -> tuple[list[str], int, int]:
        keys = [
            self.cache.make_key(self.model_name, self.src_lang, self.tgt_lang, text)
            for text in texts
        ]
        results: list[str | None] = [self.cache.get(key) for key in keys]
        misses = [index for index, value in enumerate(results) if value is None]
        hits = len(texts) - len(misses)
        if hits:
            print(f"  cache hits: {hits}/{len(texts)}", flush=True)
        if misses:
            self._ensure_loaded()

        completed = 0
        cursor = 0
        while cursor < len(misses):
            indexes = misses[cursor : cursor + self.batch_size]
            batch = [texts[index] for index in indexes]
            assert self.torch is not None
            try:
                decoded = self._translate_batch(batch)
            except self.torch.OutOfMemoryError:
                if self.batch_size == 1:
                    raise
                if self.device.type == "cuda":
                    torch.cuda.empty_cache()
                previous = self.batch_size
                self.batch_size = max(1, self.batch_size // 2)
                print(f"  memory pressure: batch_size {previous} -> {self.batch_size}")
                continue

            for index, translated in zip(indexes, decoded, strict=True):
                if pathological(texts[index], translated):
                    translated = self._retry(texts[index])
                results[index] = translated
                self.cache.put(keys[index], texts[index], translated)
            cursor += len(indexes)
            completed += len(indexes)
            if completed == len(misses) or completed % max(1, self.batch_size * 10) == 0:
                print(f"  translated: {completed}/{len(misses)} uncached chunks", flush=True)

        return [value or "" for value in results], hits, len(misses)

    def _translate_batch(self, batch: list[str]) -> list[str]:
        assert self.torch is not None and self.tokenizer is not None and self.model is not None
        assert self.forced_bos_token_id is not None
        encoded = self.tokenizer(
            batch,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=480,
        ).to(self.device)
        input_tokens = int(encoded["attention_mask"].sum(dim=1).max().item())
        with self.torch.inference_mode():
            generated = self.model.generate(
                **encoded,
                forced_bos_token_id=self.forced_bos_token_id,
                max_new_tokens=min(300, max(36, int(input_tokens * 1.8) + 18)),
                num_beams=1,
                repetition_penalty=1.05,
            )
        return self.tokenizer.batch_decode(generated, skip_special_tokens=True)

    def _retry(self, source: str) -> str:
        assert self.torch is not None and self.tokenizer is not None and self.model is not None
        assert self.forced_bos_token_id is not None
        encoded = self.tokenizer(
            [source], return_tensors="pt", truncation=True, max_length=480
        ).to(self.device)
        input_tokens = int(encoded["attention_mask"].sum().item())
        with self.torch.inference_mode():
            generated = self.model.generate(
                **encoded,
                forced_bos_token_id=self.forced_bos_token_id,
                max_new_tokens=min(180, max(28, int(input_tokens * 1.6) + 14)),
                num_beams=1,
                repetition_penalty=1.15,
                no_repeat_ngram_size=4,
            )
        output = self.tokenizer.batch_decode(generated, skip_special_tokens=True)[0]
        return source if pathological(source, output) else output


def choose_device(name: str, torch_module):
    if name != "auto":
        return torch_module.device(name)
    if torch_module.cuda.is_available():
        return torch_module.device("cuda")
    if getattr(torch_module.backends, "mps", None) and torch_module.backends.mps.is_available():
        return torch_module.device("mps")
    return torch_module.device("cpu")


def pathological(source: str, output: str) -> bool:
    compact = re.sub(r"\s+", "", output)
    if not compact or len(compact) > max(160, len(source) * 3):
        return True
    if len(compact) >= 48:
        grams = [compact[index : index + 6] for index in range(len(compact) - 5)]
        if grams and max(grams.count(gram) for gram in set(grams)) >= 8:
            return True
    return False


def line_from_dict(raw: dict) -> Line | None:
    spans = raw.get("spans", [])
    text = "".join(span.get("text", "") for span in spans)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None
    weighted_sizes: list[float] = []
    for span in spans:
        size = float(span.get("size", 9.0))
        weighted_sizes.extend([size] * max(1, min(20, len(span.get("text", "")))))
    size = statistics.median(weighted_sizes) if weighted_sizes else 9.0
    color = int(spans[0].get("color", 0)) if spans else 0
    return Line(pymupdf.Rect(raw["bbox"]), text, size, color)


def vertical_overlap(a: pymupdf.Rect, b: pymupdf.Rect) -> float:
    intersection = max(0.0, min(a.y1, b.y1) - max(a.y0, b.y0))
    return intersection / max(0.01, min(a.height, b.height))


def union_rect(lines: Iterable[Line]) -> pymupdf.Rect:
    iterator = iter(lines)
    first = next(iterator)
    rect = pymupdf.Rect(first.rect)
    for line in iterator:
        rect.include_rect(line.rect)
    return rect


def split_semantic_lines(raw: dict, page_width: float) -> list[list[Line]]:
    lines = [line_from_dict(item) for item in raw.get("lines", [])]
    lines = [line for line in lines if line is not None]
    if not lines:
        return []
    groups: list[list[Line]] = [[lines[0]]]
    for line in lines[1:]:
        current = groups[-1]
        previous = current[-1]
        current_rect = union_rect(current)
        gap = line.rect.y0 - previous.rect.y1
        size_ratio = line.font_size / max(0.1, previous.font_size)
        same_style = 0.67 <= size_ratio <= 1.50
        same_row = vertical_overlap(previous.rect, line.rect) > 0.30
        indent_close = abs(line.rect.x0 - current_rect.x0) <= max(18.0, page_width * 0.04)
        wide_line = line.rect.width >= page_width * 0.30
        flow_gap = -1.5 <= gap <= max(4.0, 0.85 * max(line.font_size, previous.font_size))
        if not same_row and same_style and flow_gap and (indent_close or wide_line):
            current.append(line)
        else:
            groups.append([line])
    return groups


def group_text(lines: list[Line]) -> str:
    output = lines[0].text
    for line in lines[1:]:
        if output.endswith("-") and line.text[:1].islower():
            output = output[:-1] + line.text
        else:
            output += " " + line.text
    return re.sub(r"\s+", " ", output).strip()


def probable_author_names(text: str, font_size: float) -> bool:
    words = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ]+", text)
    if not 2 <= len(words) <= 80 or font_size > 13:
        return False
    titlecase = sum(
        word[:1].isupper() and (len(word) == 1 or word[1:].islower()) for word in words
    )
    prose_markers = re.search(
        r"\b(is|are|was|were|we|our|this|that|using|learn|model|method|result)\b",
        text,
        re.IGNORECASE,
    )
    return titlecase / len(words) >= 0.58 and prose_markers is None


def should_translate(text: str) -> bool:
    without_links = URL_OR_EMAIL.sub("", text)
    words = WORD.findall(without_links)
    if len(words) < 2 or not any(len(word) >= 3 for word in words):
        return False
    visible = sum(not character.isspace() for character in text)
    letters = sum(character.isalpha() for character in text)
    if visible and letters / visible < 0.33:
        return False
    if re.search(r"\barXiv\s*:", text, re.IGNORECASE) and len(words) < 12:
        return False
    return True


def fixed_heading(text: str, target_lang: str) -> str:
    if target_lang != "zho_Hans":
        return ""
    match = re.fullmatch(r"\s*((?:\d+(?:\.\d+)*\.?\s*)?)([A-Za-z][A-Za-z -]+)\s*", text)
    if not match:
        return ""
    translated = ZH_HEADINGS.get(match.group(2).strip().lower(), "")
    return f"{match.group(1)}{translated}" if translated else ""


def overlaps_image(page: pymupdf.Page, rect: pymupdf.Rect) -> bool:
    for image in page.get_image_info():
        image_rect = pymupdf.Rect(image["bbox"])
        intersection = rect & image_rect
        if not intersection.is_empty and intersection.get_area() / max(1.0, rect.get_area()) > 0.05:
            return True
    return False


def split_sentences(text: str, max_words: int = 55) -> list[str]:
    if len(WORD.findall(text)) <= max_words:
        return [text]
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(])", text)
    chunks: list[str] = []
    current: list[str] = []
    count = 0
    for sentence in sentences:
        sentence_count = len(WORD.findall(sentence))
        if current and count + sentence_count > max_words:
            chunks.append(" ".join(current))
            current, count = [], 0
        if sentence_count > max_words:
            tokens = sentence.split()
            for start in range(0, len(tokens), max_words):
                if current:
                    chunks.append(" ".join(current))
                    current, count = [], 0
                chunks.append(" ".join(tokens[start : start + max_words]))
        else:
            current.append(sentence)
            count += sentence_count
    if current:
        chunks.append(" ".join(current))
    return chunks


def protect_spans(text: str) -> tuple[str, list[str]]:
    values: list[str] = []

    def replace(match: re.Match[str]) -> str:
        values.append(match.group(0))
        return f" URLTOKEN{len(values) - 1} "

    return URL_OR_EMAIL.sub(replace, text), values


def restore_spans(text: str, values: list[str]) -> str:
    for index, value in enumerate(values):
        patterns = [rf"URL\s*TOKEN\s*{index}", rf"URL\s*标记\s*{index}"]
        for pattern in patterns:
            text = re.sub(pattern, value, text, flags=re.IGNORECASE)
    return text


def apply_glossary(text: str, glossary: dict[str, str]) -> str:
    for source in sorted(glossary, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(source)}s?\b", glossary[source], text, flags=re.IGNORECASE)
    return text


def polish(text: str, target_lang: str) -> str:
    if target_lang == "zho_Hans":
        for source, target in ZH_POST_REPLACEMENTS.items():
            text = text.replace(source, target)
    return re.sub(r"\s+([，。；：！？])", r"\1", text).strip()


def infer_alignment(rect: pymupdf.Rect, page_width: float, text: str) -> int:
    centered = abs((rect.x0 + rect.x1) / 2 - page_width / 2) < page_width * 0.08
    return pymupdf.TEXT_ALIGN_CENTER if centered and len(text) < 180 else pymupdf.TEXT_ALIGN_LEFT


def collect_blocks(
    doc: pymupdf.Document,
    target_lang: str,
    glossary: dict[str, str],
    translate_figure_labels: bool,
) -> tuple[list[TextBlock], list[str]]:
    blocks: list[TextBlock] = []
    chunks: list[str] = []
    for page_number, page in enumerate(doc, 1):
        for raw in page.get_text("dict", sort=True).get("blocks", []):
            if raw.get("type") != 0:
                continue
            for lines in split_semantic_lines(raw, page.rect.width):
                source = group_text(lines)
                rect = union_rect(lines)
                size = statistics.median(line.font_size for line in lines)
                heading = fixed_heading(source, target_lang)
                if probable_author_names(source, size):
                    continue
                if not heading and not should_translate(source):
                    continue
                is_caption = bool(re.match(r"\s*(fig(?:ure)?\.?|table|algorithm)\s*\d", source, re.I))
                # Keep only genuinely tiny diagram labels untouched. A broader
                # cutoff also suppresses keywords and the first line of figure
                # captions, which are useful prose and should be translated.
                compact_label = len(source) <= 12 and size <= 9.5 and len(lines) <= 2
                if not translate_figure_labels and not is_caption:
                    if compact_label or overlaps_image(page, rect):
                        continue
                block = TextBlock(
                    page_number=page_number,
                    rect=rect,
                    source=source,
                    font_size=size,
                    color=lines[0].color,
                    align=infer_alignment(rect, page.rect.width, source),
                    line_count=len(lines),
                    translated=heading,
                )
                if not heading:
                    for chunk in split_sentences(source):
                        protected_text, protected = protect_spans(chunk)
                        block.chunks.append(apply_glossary(protected_text, glossary))
                        block.protected.append(protected)
                        chunks.append(block.chunks[-1])
                blocks.append(block)
    return blocks, chunks


def assign_translations(
    blocks: list[TextBlock], outputs: list[str], target_lang: str
) -> None:
    index = 0
    for block in blocks:
        if block.translated:
            continue
        items = outputs[index : index + len(block.chunks)]
        index += len(block.chunks)
        block.translated = " ".join(
            polish(restore_spans(value, protected), target_lang)
            for value, protected in zip(items, block.protected, strict=True)
        ).strip()
    if index != len(outputs):
        raise RuntimeError(f"translation assignment mismatch: used {index}, have {len(outputs)}")


def sample_background(page: pymupdf.Page, rect: pymupdf.Rect) -> tuple[float, float, float]:
    expanded = pymupdf.Rect(rect.x0 - 2, rect.y0 - 2, rect.x1 + 2, rect.y1 + 2) & page.rect
    pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=expanded, alpha=False)
    pixels = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
    if min(pix.width, pix.height) < 4:
        return (1.0, 1.0, 1.0)
    ring = np.concatenate(
        [pixels[:3].reshape(-1, 3), pixels[-3:].reshape(-1, 3), pixels[:, :3].reshape(-1, 3), pixels[:, -3:].reshape(-1, 3)]
    )
    median = np.median(ring, axis=0) / 255.0
    return tuple(float(value) for value in median)


def color_hex(value: int) -> str:
    return f"#{(value >> 16) & 255:02x}{(value >> 8) & 255:02x}{value & 255:02x}"


def block_html(block: TextBlock) -> str:
    text = html.escape(block.translated).replace("\n", "<br>")
    align = "center" if block.align == pymupdf.TEXT_ALIGN_CENTER else "left"
    size = min(26.0, max(5.5, block.font_size))
    return (
        f'<div style="font-family:sans-serif;font-size:{size:.2f}pt;line-height:1.08;'
        f'text-align:{align};color:{color_hex(block.color)};margin:0;padding:0">{text}</div>'
    )


def overlay_translations(doc: pymupdf.Document, blocks: list[TextBlock]) -> tuple[int, int]:
    by_page: dict[int, list[TextBlock]] = defaultdict(list)
    for block in blocks:
        by_page[block.page_number].append(block)
    inserted = 0
    fit_failures = 0
    for page_number, page_blocks in by_page.items():
        page = doc[page_number - 1]
        for block in page_blocks:
            block.background = sample_background(page, block.rect)
        for block in page_blocks:
            page.draw_rect(block.rect, color=None, fill=block.background, overlay=True)
        for block in page_blocks:
            target_rect = pymupdf.Rect(
                max(0, block.rect.x0 - 0.6),
                max(0, block.rect.y0 - 0.6),
                min(page.rect.width, block.rect.x1 + 0.6),
                min(page.rect.height, block.rect.y1 + 0.6),
            )
            spare, _ = page.insert_htmlbox(
                target_rect,
                block_html(block),
                scale_low=0.30,
                overlay=True,
                opacity=1,
            )
            if spare == -1:
                fit_failures += 1
                page.insert_textbox(
                    target_rect,
                    block.translated,
                    fontname="china-s",
                    fontsize=max(3.5, block.font_size * 0.30),
                    lineheight=0.94,
                    color=(0, 0, 0),
                    align=block.align,
                    overlay=True,
                )
            inserted += 1
    return inserted, fit_failures


def render_rgb(page: pymupdf.Page, scale: float) -> np.ndarray:
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
    return np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)


def visual_qc(
    source_path: Path,
    output_path: Path,
    blocks: list[TextBlock],
    scale: float,
    fit_failures: int,
    translated_characters: int,
    target_lang: str,
) -> dict:
    source = pymupdf.open(source_path)
    output = pymupdf.open(output_path)
    by_page: dict[int, list[pymupdf.Rect]] = defaultdict(list)
    for block in blocks:
        by_page[block.page_number].append(block.rect)
    page_count_match = len(source) == len(output)
    size_match = page_count_match and all(
        abs(a.rect.width - b.rect.width) < 0.01 and abs(a.rect.height - b.rect.height) < 0.01
        for a, b in zip(source, output)
    )
    total_changed = 0
    total_checked = 0
    worst_ratio = 0.0
    worst_page = 0
    if page_count_match and size_match:
        for page_number, (left_page, right_page) in enumerate(zip(source, output), 1):
            left = render_rgb(left_page, scale)
            right = render_rgb(right_page, scale)
            if left.shape != right.shape:
                size_match = False
                break
            allowed = np.zeros(left.shape[:2], dtype=bool)
            for rect in by_page[page_number]:
                x0 = max(0, int(rect.x0 * scale) - 4)
                y0 = max(0, int(rect.y0 * scale) - 4)
                x1 = min(left.shape[1], int(rect.x1 * scale) + 5)
                y1 = min(left.shape[0], int(rect.y1 * scale) + 5)
                allowed[y0:y1, x0:x1] = True
            delta = np.max(np.abs(left.astype(np.int16) - right.astype(np.int16)), axis=2)
            changed = (delta > 3) & ~allowed
            changed_count = int(changed.sum())
            checked_count = int((~allowed).sum())
            ratio = changed_count / max(1, checked_count)
            total_changed += changed_count
            total_checked += checked_count
            if ratio > worst_ratio:
                worst_ratio, worst_page = ratio, page_number
    outside_ratio = total_changed / max(1, total_checked)
    source_images = sum(len(page.get_images(full=True)) for page in source)
    output_images = sum(len(page.get_images(full=True)) for page in output)
    target_script = None
    if target_lang.startswith("zho_"):
        target_script = sum(
            bool(re.match(r"[\u3400-\u9fff]", character))
            for block in blocks
            for character in block.translated
        )
    status = "PASS"
    if not page_count_match or not size_match or fit_failures or not translated_characters:
        status = "REVIEW"
    if worst_ratio >= 0.001:
        status = "REVIEW"
    report = {
        "status": status,
        "source": str(source_path),
        "output": str(output_path),
        "pages_source": len(source),
        "pages_output": len(output),
        "page_count_match": page_count_match,
        "page_size_match": size_match,
        "translated_blocks": len(blocks),
        "translated_characters": translated_characters,
        "target_script_characters": target_script,
        "fit_failures": fit_failures,
        "outside_change_ratio": outside_ratio,
        "worst_page": worst_page,
        "worst_page_outside_change_ratio": worst_ratio,
        "image_objects_source": source_images,
        "image_objects_output": output_images,
        "note": "Image-object counts are diagnostic; visual QC and inspection are authoritative.",
    }
    source.close()
    output.close()
    return report


def atomic_json(path: Path, data: dict) -> None:
    part = path.with_suffix(path.suffix + ".part.json")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    part.replace(path)


def load_glossary(path: Path | None, src_lang: str, tgt_lang: str) -> dict[str, str]:
    glossary = dict(DEFAULT_ZH_GLOSSARY) if (src_lang, tgt_lang) == ("eng_Latn", "zho_Hans") else {}
    if path:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in value.items()):
            raise ValueError("glossary must be a JSON object mapping source phrases to translations")
        glossary.update(value)
    return glossary


def discover_pdfs(items: list[str], recursive: bool) -> list[Path]:
    discovered: list[Path] = []
    for item in items:
        matches = [Path(value) for value in glob.glob(item, recursive=recursive)]
        if not matches:
            matches = [Path(item)]
        for path in matches:
            if path.is_dir():
                pattern = "**/*.pdf" if recursive else "*.pdf"
                discovered.extend(sorted(path.glob(pattern)))
            elif path.is_file() and path.suffix.lower() == ".pdf":
                discovered.append(path)
    unique: list[Path] = []
    seen: set[Path] = set()
    for path in discovered:
        resolved = path.resolve()
        if resolved not in seen:
            unique.append(resolved)
            seen.add(resolved)
    return unique


def translated_suffix(target_lang: str, explicit: str | None) -> str:
    if explicit:
        return explicit if explicit.startswith("_") else f"_{explicit}"
    return f"_{TARGET_SHORT_NAMES.get(target_lang, target_lang.replace('_', '-'))}"


def build_one(
    source_path: Path,
    output_path: Path,
    translator: NLLBTranslator,
    target_lang: str,
    glossary: dict[str, str],
    translate_figure_labels: bool,
    run_qc: bool,
    qc_scale: float,
    allow_sparse_text: bool,
) -> dict:
    doc = pymupdf.open(source_path)
    blocks, chunks = collect_blocks(doc, target_lang, glossary, translate_figure_labels)
    extracted_characters = sum(len(block.source) for block in blocks)
    if not allow_sparse_text and extracted_characters < max(200, len(doc) * 40):
        doc.close()
        raise RuntimeError(
            f"very little extractable prose in {source_path.name}; OCR the PDF first "
            "or pass --allow-sparse-text after inspection"
        )
    print(
        f"{source_path.name}: {len(doc)} pages, {len(blocks)} blocks, {len(chunks)} chunks",
        flush=True,
    )
    outputs, cache_hits, cache_misses = translator.translate(chunks)
    assign_translations(blocks, outputs, target_lang)
    inserted, fit_failures = overlay_translations(doc, blocks)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    part = output_path.with_suffix(".part.pdf")
    metadata = dict(doc.metadata)
    metadata.update(
        {
            "title": f"{source_path.stem} — translated ({target_lang})",
            "subject": "Layout-preserving machine translation draft",
            "creator": "translate-academic-pdf",
        }
    )
    doc.set_metadata(metadata)
    # Preserve every source resource. Avoid garbage collection and stream
    # cleaning because duplicated/masked images may be visually significant.
    doc.save(
        part,
        garbage=0,
        clean=False,
        deflate=True,
        deflate_images=False,
        deflate_fonts=True,
    )
    doc.close()
    part.replace(output_path)
    translated_characters = sum(len(block.translated) for block in blocks)
    if run_qc:
        report = visual_qc(
            source_path,
            output_path,
            blocks,
            qc_scale,
            fit_failures,
            translated_characters,
            target_lang,
        )
    else:
        report = {
            "status": "QC_SKIPPED",
            "source": str(source_path),
            "output": str(output_path),
            "translated_blocks": inserted,
            "translated_characters": translated_characters,
            "fit_failures": fit_failures,
        }
    report.update({"cache_hits": cache_hits, "cache_misses": cache_misses})
    qc_path = output_path.with_suffix(".qc.json")
    atomic_json(qc_path, report)
    print(
        f"wrote {output_path.name}: status={report['status']}, blocks={inserted}, "
        f"fit_failures={fit_failures}",
        flush=True,
    )
    return report


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Translate text-based academic PDFs while preserving their original layout and figures."
    )
    parser.add_argument("inputs", nargs="+", help="PDF files, directories, or shell-style patterns")
    parser.add_argument("--output-dir", type=Path, default=Path("translated"))
    parser.add_argument("--recursive", action="store_true", help="Search input directories recursively")
    parser.add_argument("--src-lang", default="eng_Latn", help="NLLB source language code")
    parser.add_argument("--tgt-lang", default="zho_Hans", help="NLLB target language code")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Hugging Face translation model")
    parser.add_argument("--device", default="auto", help="auto, cpu, cuda, cuda:0, or mps")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--cache-dir", type=Path, help="default: OUTPUT_DIR/.translation-cache")
    parser.add_argument("--glossary", type=Path, help="JSON object of source phrase to target phrase")
    parser.add_argument("--suffix", help="output stem suffix; default is derived from target language")
    parser.add_argument("--force", action="store_true", help="replace existing translated PDFs")
    parser.add_argument("--translate-figure-labels", action="store_true")
    parser.add_argument("--allow-sparse-text", action="store_true")
    parser.add_argument("--no-qc", action="store_true")
    parser.add_argument("--qc-scale", type=float, default=0.85)
    parser.add_argument("--strict-qc", action="store_true", help="return nonzero if any report needs review")
    return parser


def main() -> int:
    args = make_parser().parse_args()
    if args.batch_size < 1 or args.qc_scale <= 0:
        raise SystemExit("--batch-size and --qc-scale must be positive")
    pdfs = discover_pdfs(args.inputs, args.recursive)
    if not pdfs:
        raise SystemExit("No PDF files found")
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    suffix = translated_suffix(args.tgt_lang, args.suffix)
    targets = [(pdf, output_dir / f"{pdf.stem}{suffix}.pdf") for pdf in pdfs]
    duplicate_targets = {target for _, target in targets if sum(item == target for _, item in targets) > 1}
    if duplicate_targets:
        raise SystemExit(f"Duplicate output names: {', '.join(path.name for path in duplicate_targets)}")
    pending = []
    for source, output in targets:
        if output.exists() and not args.force:
            print(f"skip existing {output}", flush=True)
        else:
            pending.append((source, output))
    if not pending:
        return 0

    glossary = load_glossary(args.glossary, args.src_lang, args.tgt_lang)
    cache_dir = (args.cache_dir or output_dir / ".translation-cache").resolve()
    cache = TranslationCache(cache_dir / "translations.jsonl")
    translator = NLLBTranslator(
        args.model,
        args.src_lang,
        args.tgt_lang,
        args.device,
        args.batch_size,
        cache,
    )
    review_needed = False
    for source, output in pending:
        try:
            report = build_one(
                source,
                output,
                translator,
                args.tgt_lang,
                glossary,
                args.translate_figure_labels,
                not args.no_qc,
                args.qc_scale,
                args.allow_sparse_text,
            )
            review_needed |= report["status"] == "REVIEW"
        except Exception as error:
            print(f"ERROR {source}: {error}", file=sys.stderr, flush=True)
            return 1
    return 2 if args.strict_qc and review_needed else 0


if __name__ == "__main__":
    sys.exit(main())
