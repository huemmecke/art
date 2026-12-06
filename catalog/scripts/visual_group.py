"""Visuelle Gruppierung: gleiche Arbeit trotz anderer Ausschnitte/Dateinamen.

Nur geometrische Evidenz zählt (ORB+Homographie oder Template-Match Crop).
Reines Farb-Histogramm reicht bei Kraftkarton/ähnlichem Licht NICHT — sonst
werden fremde Werke zusammengeworfen.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

DEFAULTS = {
    "max_side": 900,
    "orb_features": 2000,
    "ratio_test": 0.75,
    "min_good_matches": 28,
    "min_inliers": 14,
    "min_inlier_ratio": 0.25,
    "hist_gate": 0.35,  # nur grober Prefilter, kein Merge-Kriterium
    "crop_min_score": 0.72,  # matchTemplate NCC (nach Texture-Gate)
    "crop_min_texture": 12.0,  # stddev Graustufen im Template
    # Detailfotos haben oft gleiche Auflösung → Template muss stark verkleinert werden
    "crop_scales": [
        0.18,
        0.24,
        0.30,
        0.38,
        0.46,
        0.55,
        0.65,
        0.75,
        0.85,
        0.95,
        1.05,
    ],
}


@dataclass
class Thumb:
    path: Path
    gray: np.ndarray
    bgr: np.ndarray
    pixels: int
    kp: list
    desc: np.ndarray | None


class UnionFind:
    def __init__(self, n: int) -> None:
        self.p = list(range(n))
        self.r = [0] * n

    def find(self, x: int) -> int:
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.r[ra] < self.r[rb]:
            self.p[ra] = rb
        elif self.r[ra] > self.r[rb]:
            self.p[rb] = ra
        else:
            self.p[rb] = ra
            self.r[ra] += 1


def _load_bgr(path: Path, max_side: int) -> np.ndarray | None:
    data = np.fromfile(str(path), dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        try:
            from PIL import Image

            try:
                import pillow_heif

                pillow_heif.register_heif_opener()
            except ImportError:
                pass
            with Image.open(path) as im:
                im = im.convert("RGB")
                arr = np.array(im)
                img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        except Exception:
            return None
    h, w = img.shape[:2]
    scale = max_side / max(h, w)
    if scale < 1.0:
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return img


def prepare_thumbs(paths: list[Path], cfg: dict | None = None) -> list[Thumb]:
    c = {**DEFAULTS, **(cfg or {})}
    orb = cv2.ORB_create(nfeatures=int(c["orb_features"]))
    out: list[Thumb] = []
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    for p in paths:
        bgr = _load_bgr(p, int(c["max_side"]))
        if bgr is None:
            print(f"  !! Bild nicht lesbar: {p.name}")
            continue
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        gray = clahe.apply(gray)
        kp, desc = orb.detectAndCompute(gray, None)
        out.append(
            Thumb(
                path=p,
                gray=gray,
                bgr=bgr,
                pixels=int(gray.shape[0] * gray.shape[1]),
                kp=kp or [],
                desc=desc,
            )
        )
    return out


def _hist_corr(a: np.ndarray, b: np.ndarray) -> float:
    ha = cv2.calcHist([a], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
    hb = cv2.calcHist([b], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
    cv2.normalize(ha, ha)
    cv2.normalize(hb, hb)
    return float(cv2.compareHist(ha, hb, cv2.HISTCMP_CORREL))


def _template_ncc(hay: np.ndarray, needle: np.ndarray, scales: list[float]) -> float:
    """Sucht needle (ggf. skaliert) in hay; max NCC."""
    hh, hw = hay.shape[:2]
    nh, nw = needle.shape[:2]
    if nh < 24 or nw < 24 or hh < 40 or hw < 40:
        return 0.0
    best = 0.0
    for scale in scales:
        tw, th = int(nw * scale), int(nh * scale)
        if tw < 28 or th < 28:
            continue
        if tw >= hw or th >= hh:
            continue
        templ = cv2.resize(needle, (tw, th), interpolation=cv2.INTER_AREA)
        if float(np.std(templ)) < 8.0:
            continue
        try:
            res = cv2.matchTemplate(hay, templ, cv2.TM_CCOEFF_NORMED)
        except cv2.error:
            continue
        _min_v, max_v, _min_l, _max_l = cv2.minMaxLoc(res)
        if max_v > best:
            best = float(max_v)
    return best


def _edge(gray: np.ndarray) -> np.ndarray:
    return cv2.Canny(gray, 40, 120)


def _crop_template_score(a: Thumb, b: Thumb, cfg: dict) -> float:
    """Prüft Detailfoto/Ausschnitt in beide Richtungen (Grau + Kanten)."""
    scales = list(cfg["crop_scales"])
    min_tex = float(cfg["crop_min_texture"])

    pairs = ((a.gray, b.gray), (b.gray, a.gray))
    best = 0.0
    for needle, hay in pairs:
        if float(np.std(needle)) < min_tex:
            continue
        # Grau
        best = max(best, _template_ncc(hay, needle, scales))
        # Kanten — robuster bei Kraftkarton/Lichtwechsel
        best = max(best, _template_ncc(_edge(hay), _edge(needle), scales))
        if best >= 0.95:
            break
    return best


def _orb_homography(a: Thumb, b: Thumb, cfg: dict) -> tuple[float, str]:
    if a.desc is None or b.desc is None or len(a.kp) < 10 or len(b.kp) < 10:
        return 0.0, "orb_skip"

    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
    try:
        raw = bf.knnMatch(a.desc, b.desc, k=2)
    except cv2.error:
        return 0.0, "orb_err"

    good = []
    ratio = float(cfg["ratio_test"])
    for pair in raw:
        if len(pair) < 2:
            continue
        m, n = pair
        if m.distance < ratio * n.distance:
            good.append(m)

    if len(good) < int(cfg["min_good_matches"]):
        return 0.0, "orb_few"

    src = np.float32([a.kp[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([b.kp[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 4.5)
    if H is None or mask is None:
        return 0.0, "no_homography"

    inliers = int(mask.ravel().sum())
    ratio_in = inliers / max(len(good), 1)
    if inliers < int(cfg["min_inliers"]) or ratio_in < float(cfg["min_inlier_ratio"]):
        return 0.0, "orb_reject"

    score = min(1.0, 0.62 + 0.38 * ratio_in)
    return score, "orb_homography"


def pair_score(a: Thumb, b: Thumb, cfg: dict | None = None) -> tuple[float, str]:
    """Nur geometrische Treffer (Homographie / Crop-Template) — kein Histogramm-Merge."""
    c = {**DEFAULTS, **(cfg or {})}
    hist = _hist_corr(a.bgr, b.bgr)
    if hist < float(c["hist_gate"]):
        return 0.0, "hist_reject"

    orb_score, orb_method = _orb_homography(a, b, c)
    if orb_score > 0:
        return orb_score, orb_method

    crop = _crop_template_score(a, b, c)
    if crop >= float(c["crop_min_score"]):
        return min(1.0, 0.55 + 0.45 * crop), "crop_template"

    return 0.0, "no_match"


def cluster_paths(
    paths: list[Path],
    *,
    cfg: dict | None = None,
    min_score: float = 0.70,
    seed_groups: dict[str, list[Path]] | None = None,
) -> list[list[Path]]:
    """
    Cluster von Pfaden.
    seed_groups: Dateiname-Gruppen (IMG_0614 + Varianten) werden vorab vereint.
    """
    thumbs = prepare_thumbs(paths, cfg)
    if not thumbs:
        return []

    index = {t.path.resolve(): i for i, t in enumerate(thumbs)}
    uf = UnionFind(len(thumbs))

    if seed_groups:
        for _gid, members in seed_groups.items():
            ids = [index[m.resolve()] for m in members if m.resolve() in index]
            for i in ids[1:]:
                uf.union(ids[0], i)

    n = len(thumbs)
    print(f"  visual: {n} Bilder, Paarvergleich (nur Geometrie/Crop)…")
    merges = 0
    for i in range(n):
        for j in range(i + 1, n):
            if uf.find(i) == uf.find(j):
                continue
            score, method = pair_score(thumbs[i], thumbs[j], cfg)
            if score >= min_score:
                uf.union(i, j)
                merges += 1
                print(
                    f"    link {thumbs[i].path.name} ↔ {thumbs[j].path.name} "
                    f"({method} {score:.2f})"
                )
    print(f"  visual: {merges} neue Verknüpfungen")

    buckets: dict[int, list[Thumb]] = {}
    for i, t in enumerate(thumbs):
        buckets.setdefault(uf.find(i), []).append(t)

    clusters: list[list[Path]] = []
    for members in buckets.values():
        # größte Fläche zuerst (voller Frame), Name als Tiebreaker
        members_sorted = sorted(members, key=lambda t: (-t.pixels, t.path.name))
        clusters.append([t.path for t in members_sorted])

    clusters.sort(key=lambda c: c[0].name)
    return clusters
