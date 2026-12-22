"""Visuelle Gruppierung: gleiche Arbeit trotz anderer Ausschnitte/Dateinamen.

Nur geometrische Evidenz zählt (ORB+Homographie oder sehr sicheres Crop-Template).
Histogramm und lockeres Template-Match reichen bei Kraftkarton NICHT — sonst
werden fremde Werke zusammengeworfen (ein Fehl-Link zieht ganze Dateiname-Gruppen mit).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

DEFAULTS = {
    "max_side": 900,
    "orb_features": 1600,
    "ratio_test": 0.72,
    "min_good_matches": 35,
    "min_inliers": 18,
    "min_inlier_ratio": 0.30,
    "hist_gate": 0.40,  # nur grober Prefilter
    # Crop: sehr streng — Kraftkarton liefert sonst ~0.85–0.90 NCC-Falschtreffer
    "crop_min_score": 0.94,
    "crop_min_edge": 0.80,
    "crop_min_texture": 18.0,
    "crop_min_peak_z": 5.5,
    "crop_scales": [0.22, 0.30, 0.38, 0.48, 0.58, 0.70, 0.82, 0.95],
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


def _best_template(
    hay: np.ndarray, needle: np.ndarray, scales: list[float], min_tex: float, min_z: float
) -> float:
    """Max NCC nur wenn Peak klar über dem Response-Rauschen liegt."""
    hh, hw = hay.shape[:2]
    nh, nw = needle.shape[:2]
    if nh < 32 or nw < 32 or hh < 48 or hw < 48:
        return 0.0
    if float(np.std(needle)) < min_tex:
        return 0.0

    best = 0.0
    for scale in scales:
        tw, th = int(nw * scale), int(nh * scale)
        if tw < 36 or th < 36 or tw >= hw or th >= hh:
            continue
        templ = cv2.resize(needle, (tw, th), interpolation=cv2.INTER_AREA)
        if float(np.std(templ)) < min_tex:
            continue
        try:
            res = cv2.matchTemplate(hay, templ, cv2.TM_CCOEFF_NORMED)
        except cv2.error:
            continue
        _min_v, max_v, _min_l, _max_l = cv2.minMaxLoc(res)
        peak = float(max_v)
        mu = float(res.mean())
        sigma = float(res.std()) + 1e-6
        if (peak - mu) / sigma < min_z:
            continue
        if peak > best:
            best = peak
    return best


def _edge(gray: np.ndarray) -> np.ndarray:
    return cv2.Canny(gray, 50, 140)


def _crop_template_score(a: Thumb, b: Thumb, cfg: dict) -> float:
    """
    Ausschnitt nur, wenn Grau-NCC und Kanten-NCC beide stark sind.
    Ein einzelner hoher Grau-Score auf Kraftkarton reicht nicht.
    """
    scales = list(cfg["crop_scales"])
    min_tex = float(cfg["crop_min_texture"])
    min_z = float(cfg["crop_min_peak_z"])
    need_gray = float(cfg["crop_min_score"])
    need_edge = float(cfg["crop_min_edge"])

    best_ok = 0.0
    for needle, hay in ((a.gray, b.gray), (b.gray, a.gray)):
        g = _best_template(hay, needle, scales, min_tex, min_z)
        if g < need_gray:
            continue
        e = _best_template(_edge(hay), _edge(needle), scales, 6.0, min_z * 0.85)
        if e < need_edge:
            continue
        # konsolidierter Score (grau dominiert, Kante muss mitziehen)
        best_ok = max(best_ok, 0.7 * g + 0.3 * e)
    return best_ok


def _orb_homography(a: Thumb, b: Thumb, cfg: dict) -> tuple[float, str]:
    if a.desc is None or b.desc is None or len(a.kp) < 12 or len(b.kp) < 12:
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
    H, mask = cv2.findHomography(src, dst, cv2.RANSAC, 4.0)
    if H is None or mask is None:
        return 0.0, "no_homography"

    inliers = int(mask.ravel().sum())
    ratio_in = inliers / max(len(good), 1)
    if inliers < int(cfg["min_inliers"]) or ratio_in < float(cfg["min_inlier_ratio"]):
        return 0.0, "orb_reject"

    score = min(1.0, 0.62 + 0.38 * ratio_in)
    return score, "orb_homography"


def pair_score(a: Thumb, b: Thumb, cfg: dict | None = None) -> tuple[float, str]:
    """Nur geometrische Treffer — kein Histogramm-Merge, Crop nur mit Doppelbestätigung."""
    c = {**DEFAULTS, **(cfg or {})}
    hist = _hist_corr(a.bgr, b.bgr)
    if hist < float(c["hist_gate"]):
        return 0.0, "hist_reject"

    orb_score, orb_method = _orb_homography(a, b, c)
    if orb_score > 0:
        return orb_score, orb_method

    crop = _crop_template_score(a, b, c)
    # crop_template_score liefert schon 0 wenn Grau/Kante nicht beide passen
    if crop >= float(c["crop_min_score"]) * 0.85:
        return min(1.0, crop), "crop_template"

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
    visual_edges: list[tuple[int, int, float, str]] = []
    for i in range(n):
        for j in range(i + 1, n):
            score, method = pair_score(thumbs[i], thumbs[j], cfg)
            if score >= min_score:
                visual_edges.append((i, j, score, method))

    # Übersichtsfotos (mehrere Werke auf einem Tisch) matchen jede Einzelkarte
    # und würden per Union-Find fremde Werke zu einer Riesengruppe verketten.
    adj: dict[int, set[int]] = {i: set() for i in range(n)}
    for i, j, _s, _m in visual_edges:
        adj[i].add(j)
        adj[j].add(i)

    bridges: set[int] = set()
    for i in range(n):
        neigh = list(adj[i])
        if len(neigh) < 2:
            continue
        parent = {x: x for x in neigh}

        def find(x: int) -> int:
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        neigh_set = set(neigh)
        for a, b, _s, _m in visual_edges:
            if a in neigh_set and b in neigh_set:
                ra, rb = find(a), find(b)
                if ra != rb:
                    parent[rb] = ra
        comps = {find(x) for x in neigh}
        if len(comps) >= 2:
            bridges.add(i)
            print(
                f"    skip bridge {thumbs[i].path.name} "
                f"({len(neigh)} Treffer, {len(comps)} getrennte Nachbargruppen)"
            )

    merges = 0
    for i, j, score, method in visual_edges:
        if i in bridges or j in bridges:
            continue
        if uf.find(i) == uf.find(j):
            continue
        uf.union(i, j)
        merges += 1
        print(
            f"    link {thumbs[i].path.name} ↔ {thumbs[j].path.name} "
            f"({method} {score:.2f})"
        )
    print(f"  visual: {merges} neue Verknüpfungen, {len(bridges)} Übersichtsfotos getrennt")

    buckets: dict[int, list[Thumb]] = {}
    for i, t in enumerate(thumbs):
        buckets.setdefault(uf.find(i), []).append(t)

    clusters: list[list[Path]] = []
    for members in buckets.values():
        members_sorted = sorted(members, key=lambda t: (-t.pixels, t.path.name))
        clusters.append([t.path for t in members_sorted])

    clusters.sort(key=lambda c: c[0].name)
    return clusters
