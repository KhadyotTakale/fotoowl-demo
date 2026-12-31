"""Step 2. OpenCLIP turns photos and words into 512 numbers that can be compared."""

from collections.abc import Iterable
from functools import lru_cache
from itertools import batched
from typing import Protocol

import numpy as np
from PIL import Image

from app import config


class Embedder(Protocol):
    def images(self, images: Iterable[Image.Image]) -> np.ndarray: ...
    def texts(self, texts: list[str]) -> np.ndarray: ...


class Clip:
    def __init__(self) -> None:
        import open_clip
        import torch

        self._torch = torch
        self._device = "mps" if torch.backends.mps.is_available() else "cpu"
        self._model, _, self._prepare = open_clip.create_model_and_transforms(
            config.CLIP_MODEL,
            pretrained=config.CLIP_WEIGHTS,
            cache_dir=str(config.MODELS_DIR),
            device=self._device,
        )
        self._model.eval()
        self._tokenize = open_clip.get_tokenizer(config.CLIP_MODEL)

    def images(self, images: Iterable[Image.Image]) -> np.ndarray:
        parts = []
        with self._torch.no_grad():
            for batch in batched(images, config.EMBED_BATCH):
                pixels = self._torch.stack([self._prepare(image) for image in batch])
                found = self._model.encode_image(pixels.to(self._device), normalize=True)
                parts.append(found.float().cpu().numpy())
        return np.concatenate(parts)

    def texts(self, texts: list[str]) -> np.ndarray:
        with self._torch.no_grad():
            tokens = self._tokenize(texts).to(self._device)
            return self._model.encode_text(tokens, normalize=True).float().cpu().numpy()


@lru_cache(maxsize=1)
def load_clip() -> Clip:
    """Loading takes a few seconds, so do it once and only when needed."""
    return Clip()
