#!/usr/bin/env python3
"""Cuts the relief of the places on malina.page/arrivals/ out of the app's elevation file.

Input:  earth_elevation_30.bin from Arrivals (Packages/GlobeKit/Sources/GlobeKit/Resources),
        "RYEL" v2 tiles built from NOAA ETOPO 2022 (public domain), 30 samples per degree.
Output: arrivals/map/<id>.bin, one per place: little-endian Int16 heights in meters, north row first,
        `rows` x `cols` samples (see PLACES and the page script, which must agree).

    python3 tools/arrivals_terrain.py /path/to/earth_elevation_30.bin arrivals/map

Each place is a square about SPAN_DEG of latitude tall, as wide in kilometers, sampled at the
file's own spacing (about 3.7 km), so the web map shows the same detail as the app's finest level.
"""
import math
import os
import struct
import sys
import zlib

# id, latitude, longitude. Keep in step with PLACES in arrivals/map.js.
PLACES = [
    ("alps", 45.98, 7.66),
    ("everest", 27.99, 86.93),
    ("fuji", 35.36, 138.73),
    ("hawaii", 19.6, -155.5),
    ("patagonia", -50.95, -73.1),
    ("fjords", 61.9, 6.9),
    ("kilimanjaro", -3.07, 37.35),
    ("bali", -8.4, 115.45),
]
SPAN_DEG = 7.0
ROWS = 211


class Tiles:
    def __init__(self, path):
        self.data = open(path, "rb").read()
        d = self.data
        if d[:4] != b"RYEL":
            raise SystemExit("not an RYEL file")
        version, self.cpd, count, self.unit = struct.unpack_from("<HHIH", d, 4)
        if version != 2:
            raise SystemExit(f"RYEL version {version}, expected 2")
        self.index = {}
        for n in range(count):
            lat, lon, offset, length = struct.unpack_from("<hhII", d, 16 + n * 12)
            self.index[(lat, lon)] = (offset, length)
        self.cache = {}

    def tile(self, lat_floor, lon_floor):
        key = (lat_floor, lon_floor)
        if key in self.cache:
            return self.cache[key]
        found = self.index.get(key)
        samples = None
        if found:
            offset, length = found
            raw = zlib.decompress(self.data[offset:offset + length], -15)
            stride = self.cpd + 1
            res = struct.unpack(f"<{stride * stride}h", raw)
            samples = [0] * (stride * stride)
            # The predictor is left + up - upleft: a 2D prefix sum, wrapping like Int16.
            for row in range(stride):
                running = 0
                base = row * stride
                for col in range(stride):
                    running = ((running + res[base + col] + 32768) & 0xFFFF) - 32768
                    above = samples[base + col - stride] if row else 0
                    samples[base + col] = ((above + running + 32768) & 0xFFFF) - 32768 if row else running
            samples = [v * self.unit for v in samples]
        self.cache[key] = samples
        return samples

    def elevation(self, lat, lon):
        lat = max(-90.0, min(90.0, lat))
        lon = (lon + 180.0) % 360.0 - 180.0
        lat_floor, lon_floor = min(89, math.floor(lat)), min(179, math.floor(lon))
        s = self.tile(lat_floor, lon_floor)
        if s is None:
            return -200.0  # open ocean, as in the app
        n = self.cpd
        stride = n + 1
        fy = min(n, max(0.0, (lat_floor + 1 - lat) * n))
        fx = min(n, max(0.0, (lon - lon_floor) * n))
        r, c = min(n - 1, int(fy)), min(n - 1, int(fx))
        ty, tx = fy - r, fx - c
        a, b = s[r * stride + c], s[r * stride + c + 1]
        d, e = s[(r + 1) * stride + c], s[(r + 1) * stride + c + 1]
        return (a * (1 - tx) + b * tx) * (1 - ty) + (d * (1 - tx) + e * tx) * ty


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    tiles = Tiles(sys.argv[1])
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for pid, lat, lon in PLACES:
        lon_span = SPAN_DEG / math.cos(math.radians(lat))
        cols = round((ROWS - 1) * lon_span / SPAN_DEG) + 1
        north, west = lat + SPAN_DEG / 2, lon - lon_span / 2
        values = []
        for r in range(ROWS):
            la = north - SPAN_DEG * r / (ROWS - 1)
            for c in range(cols):
                lo = west + lon_span * c / (cols - 1)
                values.append(max(-32768, min(32767, round(tiles.elevation(la, lo)))))
        path = os.path.join(out, f"{pid}.bin")
        with open(path, "wb") as f:
            f.write(struct.pack(f"<{len(values)}h", *values))
        print(f"{pid}: {ROWS}x{cols}, {min(values)}..{max(values)} m, {os.path.getsize(path)} bytes")


if __name__ == "__main__":
    main()
