"""Task card ids and value checks, taken from each builder and its own data."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

_CACHE: dict[str, dict] = {}


def _builder(module_name: str):
    return importlib.import_module(module_name)


def _validate_small_v(v) -> str:
    if not isinstance(v, dict):
        return "value must be an object"
    b = _builder("ocr_eval.build_gold_v_review")
    if v.get("m") not in b.MARK_VALUES:
        return "unknown mark value"
    if not isinstance(v.get("proposed"), str) or not isinstance(v.get("text"), str):
        return "proposed and text must be strings"
    return ""


def _validate_ocr_rows(v) -> str:
    if not isinstance(v, dict):
        return "value must be an object"
    b = _builder("ocr_eval.build_random_ocr_review_batch2")
    if v.get("m") not in b.MARK_VALUES:
        return "unknown mark value"
    if not isinstance(v.get("ocr"), str) or not isinstance(v.get("text"), str):
        return "ocr and text must be strings"
    types = v.get("types")
    if not isinstance(types, list) or any(x not in b.TYPE_VALUES for x in types):
        return "unknown type value"
    return ""


def _validate_kahawat(v) -> str:
    if not isinstance(v, dict):
        return "value must be an object"
    b = _builder("ocr_eval.build_known_errors")
    if v.get("m") not in b.MARK_VALUES:
        return "unknown mark value"
    if not isinstance(v.get("ocr"), str) or not isinstance(v.get("text"), str):
        return "ocr and text must be strings"
    types = v.get("types")
    if not isinstance(types, list) or types:
        return "types must be an empty list"
    return ""


def _validate_dictionary(v) -> str:
    if not isinstance(v, dict):
        return "value must be an object"
    b = _builder("ocr_eval.build_dictionary_spacing_review")
    if v.get("m") not in b.MARK_VALUES:
        return "unknown mark value"
    if not isinstance(v.get("ocr"), str) or not isinstance(v.get("text"), str):
        return "ocr and text must be strings"
    types = v.get("types")
    if not isinstance(types, list) or any(x not in b.TYPE_VALUES for x in types):
        return "unknown type value"
    return ""


def _validate_test_pages(v) -> str:
    if not isinstance(v, dict):
        return "value must be an object"
    b = _builder("build_test_gold_page")
    if not isinstance(v.get("done"), bool) or v.get("done") not in b.DONE_VALUES:
        return "unknown done value"
    if not isinstance(v.get("text"), str):
        return "text must be a string"
    return ""


def _validate_blog(v) -> str:
    b = _builder("corpus.build_blog_lang_review")
    if not isinstance(v, str) or v not in b.MARK_VALUES:
        return "unknown tag value"
    return ""


def _mark_obj(v):
    return v["m"]


def _mark_done(v):
    return v["done"]


def _mark_self(v):
    return v


def _text_obj(v):
    return v["text"]


def _text_none(_v):
    return None


def get_spec(slug: str) -> dict:
    if slug in _CACHE:
        return _CACHE[slug]
    if slug == "small-v":
        b = _builder("ocr_eval.build_gold_v_review")
        spec = {"ids": b.card_ids(), "validate": _validate_small_v, "mark": _mark_obj,
                "text": _text_obj, "marks": b.MARK_VALUES, "builder": b}
    elif slug == "ocr-rows":
        b = _builder("ocr_eval.build_random_ocr_review_batch2")
        spec = {"ids": b.card_ids(), "validate": _validate_ocr_rows, "mark": _mark_obj,
                "text": _text_obj, "marks": b.MARK_VALUES, "builder": b}
    elif slug == "kahawat-errors":
        b = _builder("ocr_eval.build_known_errors")
        spec = {"ids": b.card_ids(), "validate": _validate_kahawat, "mark": _mark_obj,
                "text": _text_obj, "marks": b.MARK_VALUES, "builder": b}
    elif slug == "dictionary-spaces":
        b = _builder("ocr_eval.build_dictionary_spacing_review")
        spec = {"ids": b.card_ids(), "validate": _validate_dictionary, "mark": _mark_obj,
                "text": _text_obj, "marks": b.MARK_VALUES, "builder": b}
    elif slug == "test-pages":
        b = _builder("build_test_gold_page")
        spec = {"ids": b.card_ids(), "validate": _validate_test_pages, "mark": _mark_done,
                "text": _text_obj, "marks": b.DONE_VALUES, "builder": b}
    elif slug == "blog-language":
        b = _builder("corpus.build_blog_lang_review")
        spec = {"ids": b.card_ids(), "validate": _validate_blog, "mark": _mark_self,
                "text": _text_none, "marks": b.MARK_VALUES, "builder": b}
    else:
        raise ValueError("unknown task: " + slug)
    spec["id_set"] = set(spec["ids"])
    _CACHE[slug] = spec
    return spec


def validate_marks(slug: str, obj: object) -> dict:
    spec = get_spec(slug)
    if not isinstance(obj, dict):
        raise ValueError("the file must hold a JSON object")
    unknown = [k for k in obj if not isinstance(k, str) or k not in spec["id_set"]]
    if unknown:
        raise ValueError("unknown card id: " + ", ".join(str(x) for x in unknown[:5]))
    for cid, value in obj.items():
        err = spec["validate"](value)
        if err:
            raise ValueError(f"card {cid}: {err}")
    return spec


def mark_label(value) -> str:
    if value is True:
        return "done"
    if value is False:
        return "not done"
    return str(value)
