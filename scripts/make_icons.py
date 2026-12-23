"""Draw the app icons with the standard library (no image libraries). Run: python3 scripts/make_icons.py"""
import math
import struct
import zlib
from pathlib import Path

GREEN, DARK, WHITE, LEAF = (46, 125, 80), (27, 94, 59), (255, 255, 255), (255, 193, 7)


def pixel(x, y, size, maskable):
    u, v = x / size - 0.5, y / size - 0.5
    scale = 0.8 if maskable else 1.0  # maskable icons keep the art inside the safe zone
    u, v = u / scale, v / scale
    r = math.hypot(u, v)
    if not maskable and max(abs(u), abs(v)) > 0.5:
        return None
    if not maskable:  # rounded corners
        cx, cy = max(abs(u) - 0.38, 0), max(abs(v) - 0.38, 0)
        if math.hypot(cx, cy) > 0.12:
            return None
    if r < 0.30:
        # plate: white rim, green centre with a yellow leaf
        if r > 0.255:
            return WHITE
        lu, lv = (u + v) * 0.7071, (u - v) * 0.7071  # rotate 45 degrees
        if (lu / 0.19) ** 2 + (lv / 0.075) ** 2 < 1:
            return LEAF
        return DARK
    return GREEN


def png(size, maskable=False, ss=2):
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            acc, a = [0, 0, 0], 0
            for sy in range(ss):
                for sx in range(ss):
                    c = pixel(x + (sx + .5) / ss, y + (sy + .5) / ss, size, maskable)
                    if c:
                        a += 1
                        for i in range(3):
                            acc[i] += c[i]
            n = ss * ss
            if a:
                row += bytes([acc[0] // a, acc[1] // a, acc[2] // a, 255 * a // n])
            else:
                row += bytes([0, 0, 0, 0])
        rows.append(bytes(row))
    raw = zlib.compress(b"".join(rows), 9)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", raw) + chunk(b"IEND", b""))


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "savefood" / "web" / "icons"
    out.mkdir(parents=True, exist_ok=True)
    (out / "icon-192.png").write_bytes(png(192))
    (out / "icon-512.png").write_bytes(png(512))
    (out / "icon-maskable-512.png").write_bytes(png(512, maskable=True))
    print("icons written to", out)
