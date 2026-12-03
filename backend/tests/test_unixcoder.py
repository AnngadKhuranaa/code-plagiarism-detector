"""The real UniXcoder model. Opt-in: set DOPPEL_TEST_REAL_MODEL=1 (needs the download)."""

import os
from typing import cast

import numpy as np
import pytest

from core.config import Settings
from detection.embeddings import Vector, chunk_source, embed_score, embed_submission
from detection.normalize import SourceLanguage, parse_source
from detection.unixcoder import UnixcoderEmbedder
from tests.samples import (
    ORIGINAL_CPP,
    ORIGINAL_PY,
    RENAMED_CPP,
    RENAMED_PY,
    UNRELATED_CPP,
    UNRELATED_PY,
)

pytestmark = pytest.mark.skipif(
    os.environ.get("DOPPEL_TEST_REAL_MODEL") != "1", reason="set DOPPEL_TEST_REAL_MODEL=1"
)


@pytest.fixture(scope="module")
def model() -> UnixcoderEmbedder:
    from jobs.embedder import get_embedder

    return cast(UnixcoderEmbedder, get_embedder(Settings()))


def vector(model: UnixcoderEmbedder, source: str, language: SourceLanguage) -> Vector:
    chunks = chunk_source(parse_source(source, language), source, language, 8)
    found = embed_submission(chunks, model)
    assert found is not None
    return found


@pytest.mark.parametrize(
    ("original", "copy", "unrelated", "language"),
    [
        (ORIGINAL_PY, RENAMED_PY, UNRELATED_PY, SourceLanguage.PYTHON),
        (ORIGINAL_CPP, RENAMED_CPP, UNRELATED_CPP, SourceLanguage.CPP),
    ],
)
def test_renamed_copy_is_closer_than_unrelated_code(
    model: UnixcoderEmbedder, original: str, copy: str, unrelated: str, language: SourceLanguage
) -> None:
    base = vector(model, original, language)

    assert embed_score(base, vector(model, copy, language)) > 0.95
    assert embed_score(base, vector(model, unrelated, language)) < 0.9


def test_padding_does_not_change_vectors(model: UnixcoderEmbedder) -> None:
    alone = model.embed(["x = 1"])[0].vector
    batched = model.embed(["x = 1", ORIGINAL_PY])[0].vector

    assert np.allclose(alone, batched, atol=1e-4)


def test_long_text_is_split_into_overlapping_windows(model: UnixcoderEmbedder) -> None:
    text = ORIGINAL_CPP * 20
    windows = model._windows(text)
    ids = model._tokenizer.convert_tokens_to_ids(model._tokenizer.tokenize(text))
    overlap = model._body - model._stride

    assert len(windows) > 1
    assert all(len(w) <= model._body for w in windows)
    assert windows[0][-overlap:] == windows[1][:overlap]
    assert windows[-1][-1] == ids[-1]
    assert model.dim == 768
    assert len(model.embed([text])) == 1
