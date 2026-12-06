"""Visuelle Gruppierung: gleiche Arbeit trotz anderer Ausschnitte/Dateinamen."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

# Defaults — per pipeline.yaml überschreibbar
DEFAULTS = {
    "max_side": 900,
    "orb_features": 1200,
    "ratio_test": 0.75,
    "min_good_matches": 28,
    "min_inliers": 12,
    "min_inlier_ratio": 0.22,
    "hist_min_corr": 0.88,
    "hist_gate": 0.55,  # darunter ORB gar nicht erst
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
        # Fallback Pillow (HEIC etc.)
        try:
            from PIL import Image
            import pillow_heif

            pillow_heif.register_heif_opener()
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
    for p in paths:
        bgr = _load_bgr(p, int(c["max_side"]))
        if bgr is None:
            print(f"  !! Bild nicht lesbar: {p.name}")
            continue
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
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


def pair_score(a: Thumb, b: Thumb, cfg: dict | None = None) -> tuple[float, str]:
    """Score 0..1 und Methode. Hoch = gleiche Arbeit / Ausschnitt."""
    c = {**DEFAULTS, **(cfg or {})}
    hist = _hist_corr(a.bgr, b.bgr)
    if hist < float(c["hist_gate"]):
        return 0.0, "hist_reject"

    if a.desc is None or b.desc is None or len(a.kp) < 8 or len(b.kp) < 8:
        # nur Histogramm
        return (hist if hist >= float(c["hist_min_corr"]) else 0.0), "hist"

    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
    try:
        raw = bf.knnMatch(a.desc, b.desc, k=2)
    except cv2.error:
        return (hist if hist >= float(c["hist_min_corr"]) else 0.0), "hist"

    good = []
    ratio = float(c["ratio_test"])
    for pair in raw:
        if len(pair) < 2:
            continue
        m, n = pair
        if m.distance < ratio * n.distance:
            good.append(m)

    if len(good) < int(c["min_good_matches"]):
        if hist >= float(c["hist_min_corr"]):
            return hist * 0.85, "hist_weak_orb"
        return 0.0, "orb_few"

    src = np.float32([a.kp[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([b.kp[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
    if H is None or mask is None:
        return 0.0, "no_homography"
    inliers = int(mask.ravel().sum())
    ratio_in = inliers / max(len(good), 1)
    if inliers < int(c["min_inliers"]) or ratio_in < float(c["min_inlier_ratio"]):
        if hist >= float(c["hist_min_corr"]) and inliers >= 8:
            return 0.55 + 0.2 * ratio_in, "partial"
        return 0.0, "orb_reject"

    # Starke Evidenz: Homographie → gleicher Bildinhalt (auch Crop/Zoom)
    score = min(1.0, 0.55 + 0.35 * ratio_in + 0.1 * min(hist, 1.0))
    return score, "orb_homography"


def cluster_paths(
    paths: list[Path],
    *,
    cfg: dict | None = None,
    min_score: float = 0.58,
    seed_groups: dict[str, list[Path]] | None = None,
) -> list[list[Path]]:
    """
    Liefert Cluster von Pfaden.
    seed_groups: bereits bekannte Dateiname-Gruppen (werden vorab vereint).
    """
    thumbs = prepare_thumbs(paths, cfg)
    if not thumbs:
        return []

    index = {t.path.resolve(): i for i, t in enumerate(thumbs)}
    uf = UnionFind(len(thumbs))

    # 1) Dateiname-Seeds
    if seed_groups:
        for _gid, members in seed_groups.items():
            ids = [index[m.resolve()] for m in members if m.resolve() in index]
            for i in ids[1:]:
                uf.union(ids[0], i)

    # 2) Paarweise visuelle Matches
    n = len(thumbs)
    print(f"  visual: {n} Bilder, Paarvergleich…")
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
        # Primary = größte Fläche (meist vollster Ausschnitt)
        members_sorted = sorted(members, key=lambda t: (-t.pixels, t.path.name))
        clusters.append([t.path for t in members_sorted])

    clusters.sort(key=lambda c: c[0].name)
    return clusters
