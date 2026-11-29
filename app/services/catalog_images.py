"""Bounded in-memory thumbnails for public service photos only."""
from collections import OrderedDict
from hashlib import sha256
from io import BytesIO
from threading import Lock

from PIL import Image, ImageOps


class ThumbnailCache:
    def __init__(self, max_bytes=8 * 1024 * 1024, max_items=64):
        self.max_bytes, self.max_items = max_bytes, max_items
        self.items, self.size, self.lock = OrderedDict(), 0, Lock()

    def render(self, data, width):
        key = (sha256(data).hexdigest(), width)
        with self.lock:
            cached = self.items.get(key)
            if cached is not None:
                self.items.move_to_end(key)
                return cached
            # Serialize decoding so parallel photo requests cannot multiply peak RAM.
            with Image.open(BytesIO(data)) as original:
                if original.width * original.height > 40_000_000:
                    raise ValueError('Image exceeds thumbnail pixel limit')
                original.draft('RGB', (width, width))
                original.thumbnail((width, width), Image.Resampling.LANCZOS)
                image = ImageOps.exif_transpose(original).convert('RGB')
                output = BytesIO()
                image.save(output, 'WEBP', quality=78, method=4)
                encoded = output.getvalue()
            previous = self.items.pop(key, None)
            if previous is not None:
                self.size -= len(previous)
            if len(encoded) <= self.max_bytes:
                self.items[key] = encoded
                self.size += len(encoded)
            while self.items and (self.size > self.max_bytes or len(self.items) > self.max_items):
                _, evicted = self.items.popitem(last=False)
                self.size -= len(evicted)
        return encoded
