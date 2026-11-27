"""Canonical image sizes for visual acceptance evidence."""
import struct

SCENE_SIZE = (2560, 1440)
CHARACTER_SIZE = (2048, 2048)


def is_acceptance_size(size, *, character=False):
    expected = CHARACTER_SIZE if character else SCENE_SIZE
    return tuple(size) == expected


def png_size(path):
    with open(path, "rb") as image:
        header = image.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"not a valid PNG header: {path}")
    return struct.unpack(">II", header[16:24])
