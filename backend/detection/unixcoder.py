"""UniXcoder sentence embeddings on CPU (the real Embedder).

Follows the model authors' recipe: ``<s> <encoder-only> </s> code </s>`` and a mean
of the last hidden states over real tokens. Text longer than one window is split
into fixed windows that overlap, so code at a boundary is seen whole at least once.

torch and transformers are imported only when the model is constructed, so merely
importing this module (the API process does) costs nothing.
"""

import os
from collections.abc import Sequence
from typing import Any, cast

import numpy as np

from detection.embeddings import EmbeddedText

# Hugging Face is contacted only to download weights; no student code is sent.
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")


class UnixcoderEmbedder:
    def __init__(
        self,
        model_name: str,
        revision: str | None,
        window_tokens: int,
        overlap_tokens: int,
        batch_size: int,
        threads: int = 0,
        local_files_only: bool = False,
    ) -> None:
        import torch
        from transformers import AutoModel, AutoTokenizer
        from transformers.utils import logging as hf_logging

        # "Sequence longer than the maximum" is expected: long text is windowed below.
        hf_logging.set_verbosity_error()  # type: ignore[no-untyped-call]
        if threads > 0:
            torch.set_num_threads(threads)
        options: dict[str, Any] = {"revision": revision, "local_files_only": local_files_only}
        self._torch = torch
        self._tokenizer: Any = AutoTokenizer.from_pretrained(model_name, **options)
        self._model: Any = AutoModel.from_pretrained(model_name, **options).eval()
        self._batch_size = batch_size

        tok = self._tokenizer
        mode = ["<encoder-only>"] if "<encoder-only>" in tok.get_vocab() else []
        # A list of tokens converts to a list of ids (a single token would give an int).
        self._prefix = cast(
            list[int], tok.convert_tokens_to_ids([tok.cls_token, *mode, tok.sep_token])
        )
        self._suffix = cast(list[int], tok.convert_tokens_to_ids([tok.sep_token]))
        limit = min(window_tokens, self._model.config.max_position_embeddings - 2)
        self._body = limit - len(self._prefix) - len(self._suffix)
        if self._body < 1:
            raise ValueError("window_tokens is too small for this model")
        self._stride = max(1, self._body - overlap_tokens)

    @property
    def dim(self) -> int:
        return int(self._model.config.hidden_size)

    def _windows(self, text: str) -> list[list[int]]:
        ids: list[int] = self._tokenizer.convert_tokens_to_ids(self._tokenizer.tokenize(text))
        windows = []
        start = 0
        while True:
            windows.append(ids[start : start + self._body])
            if start + self._body >= len(ids):
                return windows
            start += self._stride

    def embed(self, texts: Sequence[str]) -> list[EmbeddedText]:
        torch = self._torch
        windows = [(i, w) for i, text in enumerate(texts) for w in self._windows(text)]
        windows.sort(key=lambda item: len(item[1]))  # similar lengths -> little padding
        pad = self._tokenizer.pad_token_id
        sums = np.zeros((len(texts), self.dim))
        weights = np.zeros(len(texts))
        with torch.inference_mode():
            for offset in range(0, len(windows), self._batch_size):
                batch = windows[offset : offset + self._batch_size]
                rows = [self._prefix + w + self._suffix for _, w in batch]
                width = max(len(r) for r in rows)
                ids = torch.tensor([r + [pad] * (width - len(r)) for r in rows])
                mask = torch.tensor([[1] * len(r) + [0] * (width - len(r)) for r in rows])
                hidden = self._model(input_ids=ids, attention_mask=mask).last_hidden_state
                summed = (hidden * mask.unsqueeze(-1)).sum(dim=1)
                means = torch.nn.functional.normalize(summed / mask.sum(dim=1, keepdim=True), dim=1)
                for (text_index, window), vector in zip(batch, means.numpy(), strict=True):
                    size = max(len(window), 1)
                    sums[text_index] += vector * size
                    weights[text_index] += size
        return [
            EmbeddedText(sums[i] / weights[i] if weights[i] else sums[i], float(weights[i]))
            for i in range(len(texts))
        ]
