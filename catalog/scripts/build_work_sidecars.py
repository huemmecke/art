#!/usr/bin/env python3
"""Ein catalog.json: visuelle Werk-Gruppen (Ausschnitte) + unique Dateinamen.

Layout: flach work/ready/{work_id}.ext (kein Unterordner pro Werk).
PIPELINE_LAYOUT=flat-ready-v1
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
import uuid
from collections import defaultdict
from pathlib import Path

from paths import CATALOG_ROOT, data_root, load_pipeline_config
from video_link import link_videos_to_clusters
from visual_group import cluster_paths
from wv import WorkRef, parse_legacy_path

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".m4v"}
CAM_NUM_RE = re.compile(r"^(?:IMG|DSC|_DSC|DCIM)[_-]?(\d+)", re.I)


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    raise SystemExit(code)


def path_str(path: Path, root: Path | None) -> str:
    if root is None:
        return str(path.resolve())
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path.resolve())


def iter_media(roots: list[Path]) -> list[Path]:
    files: list[Path] = []
    for root in roots:
        if not root.exists():
            continue
        if root.is_file():
            files.append(root)
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.name.startswith("."):
                continue
            parts = set(p.parts)
            if parts & {"sidecars", "manifests", "derivatives", "reports"}:
                continue
            if p.name == "catalog.json":
                continue
            files.append(p)
    return files


def role_for(path: Path, ref: WorkRef) -> str:
    ext = path.suffix.lower()
    if ext in VIDEO_EXTS or ref.work_group == "TL":
        return "video"
    if ref.framed or path.stem.lower().endswith("_framed"):
        return "framed"
    return "still"


def empty_enrichment(year: int | None, year_source: str | None) -> dict:
    return {
        "creation_year": {
            "value": year,
            "source": year_source,
            "confidence": 0.9 if year_source == "filename" else None,
            "needs_review": year is None,
        },
        "technique": {
            "value": None,
            "source": None,
            "needs_review": True,
        },
    }


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_catalog(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _member_basenames(work: dict) -> set[str]:
    names: set[str] = set()
    members = work.get("members") or {}
    for role in ("stills", "framed", "videos"):
        for m in members.get(role) or []:
            for key in ("path", "legacy_name", "asset_id"):
                val = m.get(key) if isinstance(m, dict) else None
                if not val:
                    continue
                names.add(Path(str(val)).name.lower())
                names.add(Path(str(val)).stem.lower())
    wid = work.get("work_id")
    if wid:
        names.add(str(wid).lower())
    return names


def build_enrichment_index(old_works: dict[str, dict]) -> dict[str, dict]:
    """Lookup previous works by work_id and member basenames (survives MH-TEMP rename)."""
    index: dict[str, dict] = {}
    for wid, prev in old_works.items():
        index[str(wid).lower()] = prev
        for name in _member_basenames(prev):
            index.setdefault(name, prev)
    return index


def preserve_enrichment(
    old_works: dict[str, dict],
    work: dict,
    *,
    by_name: dict[str, dict] | None = None,
) -> dict:
    prev = old_works.get(work["work_id"])
    if not prev and by_name:
        for name in _member_basenames(work):
            prev = by_name.get(name)
            if prev:
                break
        if not prev:
            # MH-TEMP-mh-2023-uid → MH-2023-UID
            wid = str(work.get("work_id") or "")
            m = re.match(
                r"^MH-TEMP-mh-(?P<year>\d{4}|xxxx)-(?P<uid>[a-z0-9]{6,12})$",
                wid,
                re.I,
            )
            if m:
                cand = f"MH-{m.group('year').upper()}-{m.group('uid').upper()}"
                prev = old_works.get(cand) or by_name.get(cand.lower())
    if not prev:
        return work
    for key in ("creation_year", "technique"):
        old = prev.get(key) or {}
        new = work.get(key) or {}
        if old.get("value") is not None and (
            new.get("value") is None or new.get("needs_review")
        ):
            work[key] = old
    old_cat = prev.get("catalog") or {}
    new_cat = work.setdefault("catalog", {})
    for field in ("description", "keywords", "title"):
        if old_cat.get(field) not in (None, "", []):
            if new_cat.get(field) in (None, "", []) or (
                field == "title" and new_cat.get(field) == work.get("work_id")
            ):
                new_cat[field] = old_cat[field]
    # Gruppenfoto-Pointer + Frontal-Meta erhalten
    if prev.get("also_on"):
        work["also_on"] = list(prev["also_on"])
    if prev.get("presentation"):
        work["presentation"] = prev["presentation"]
    if prev.get("capture") and not work.get("capture"):
        work["capture"] = prev["capture"]
    return work


def cam_sort_key(path: Path) -> tuple:
    ref = parse_legacy_path(path.name)
    m = CAM_NUM_RE.match(ref.work_id) or CAM_NUM_RE.match(path.stem)
    num = int(m.group(1)) if m else 10**9
    return (num, ref.variant_index, path.name)


def choose_work_id(paths: list[Path]) -> str:
    """Kleinste Kamera-Nummer in der Gruppe, sonst erster Stem."""
    best = None
    best_num = 10**9
    for p in paths:
        ref = parse_legacy_path(p.name)
        m = CAM_NUM_RE.match(ref.work_id) or CAM_NUM_RE.match(p.stem)
        if m:
            n = int(m.group(1))
            if n < best_num:
                best_num = n
                # normalisierte ID ohne Variante
                best = re.sub(r"__v\d+$", "", ref.work_id, flags=re.I)
                if not CAM_NUM_RE.match(best):
                    best = f"IMG_{n:04d}" if n < 10000 else f"IMG_{n}"
        elif best is None:
            best = ref.work_id
    return best or f"WORK-{uuid.uuid4().hex[:8]}"


def rename_plan(
    items: list[tuple[Path, str, int]],
    dest_dir: Path,
) -> list[tuple[Path, Path, str, int]]:
    """
    items: (src, asset_id, variant_index)
    Zwei-Phasen-sichere Zielpfade in dest_dir.
    """
    planned: list[tuple[Path, Path, str, int]] = []
    for src, aid, v_idx in items:
        dest = dest_dir / f"{aid}{src.suffix.lower()}"
        planned.append((src, dest, aid, v_idx))
    # Kollisionen zwischen Zielen
    dests = [d for _, d, _, _ in planned]
    if len(dests) != len({d.resolve() for d in dests}):
        die(f"Ziel-Kollision in Rename-Plan: {[d.name for d in dests]}")
    return planned


def apply_renames(
    planned: list[tuple[Path, Path, str, int]], *, dry_run: bool
) -> list[tuple[Path, str, int, bool]]:
    """Returns list of (final_path, asset_id, v_idx, renamed)."""
    results: list[tuple[Path, str, int, bool]] = []
    # Phase 1: alles nach tmp
    tmp_map: list[tuple[Path, Path, Path, str, int]] = []
    for src, dest, aid, v_idx in planned:
        if src.resolve() == dest.resolve():
            results.append((src, aid, v_idx, False))
            continue
        tmp = dest.parent / f".__tmp_{uuid.uuid4().hex[:10]}__{dest.name}"
        tmp_map.append((src, tmp, dest, aid, v_idx))
    if dry_run:
        for src, _tmp, dest, aid, v_idx in tmp_map:
            print(f"    rename {src.name} → {dest.name}")
            results.append((dest, aid, v_idx, True))
        return results

    for src, tmp, dest, aid, v_idx in tmp_map:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and dest.resolve() != src.resolve():
            die(f"Ziel existiert bereits: {dest}")
        # shutil.move: robust bei großen MOVs / manchen macOS-Volumes
        shutil.move(str(src), str(tmp))
    for src, tmp, dest, aid, v_idx in tmp_map:
        shutil.move(str(tmp), str(dest))
        print(f"    move {src} → {dest}")
        results.append((dest, aid, v_idx, True))
    return results


def _flat_dest(ready_root: Path, asset_id: str, src: Path) -> Path:
    return ready_root / f"{asset_id}{src.suffix.lower()}"


def flatten_ready_subdirs(ready_root: Path, *, dry_run: bool) -> int:
    """Alte Layouts work/ready/{id}/{id}.ext → flach work/ready/{id}.ext."""
    if not ready_root.is_dir():
        return 0
    moved = 0
    for sub in sorted(ready_root.iterdir()):
        if not sub.is_dir() or sub.name.startswith("."):
            continue
        for p in sorted(sub.iterdir()):
            if not p.is_file() or p.name.startswith("."):
                continue
            if p.suffix.lower() not in IMAGE_EXTS | VIDEO_EXTS:
                continue
            # Dateiname möglichst beibehalten (schon {id} oder {id}__vN)
            dest = ready_root / p.name
            print(f"    flatten {sub.name}/{p.name} → ready/{p.name}")
            if dry_run:
                moved += 1
                continue
            if dest.exists() and dest.resolve() != p.resolve():
                print("      (Ziel existiert — lösche Nested-Kopie)")
                p.unlink()
            else:
                shutil.move(str(p), str(dest))
            moved += 1
        if not dry_run:
            # leeren Unterordner entfernen
            try:
                next(sub.iterdir())
            except StopIteration:
                sub.rmdir()
            except OSError:
                pass
    return moved


def sweep_loose_media(
    work_root: Path,
    ready_root: Path,
    *,
    dry_run: bool,
) -> int:
    """Lose Dateien direkt in work/ → flach nach work/ready/{id}.ext."""
    if not work_root.is_dir():
        return 0
    moved = 0
    ready_root.mkdir(parents=True, exist_ok=True)
    for p in sorted(work_root.iterdir()):
        if not p.is_file():
            continue
        if p.name.startswith(".") or p.name == "catalog.json":
            continue
        if p.suffix.lower() not in IMAGE_EXTS | VIDEO_EXTS:
            continue
        ref = parse_legacy_path(p.name)
        aid = ref.work_id
        # Varianten-Stem schon im Namen? sonst Primary = work_id
        stem = p.stem
        if stem.lower().startswith(aid.lower()) and (
            stem == aid or stem.lower().startswith(f"{aid.lower()}__")
        ):
            aid = stem
        else:
            aid = re.sub(r"__v\d+$", "", ref.work_id, flags=re.I)
        dest = _flat_dest(ready_root, aid, p)
        print(f"    sweep {p.name} → ready/{dest.name}")
        if dry_run:
            moved += 1
            continue
        if dest.exists() and dest.resolve() != p.resolve():
            print("      (Ziel existiert — lösche lose Kopie)")
            p.unlink()
        else:
            shutil.move(str(p), str(dest))
        moved += 1
    return moved


def catalog_data_available(config: dict) -> Path | None:
    if os.environ.get("CATALOG_DATA_ROOT"):
        return data_root(config)
    root = data_root(config)
    if (root / "work").exists() or (root / "inbox").exists():
        return root
    return None


def default_sources(repo: Path, config: dict) -> list[Path]:
    data = catalog_data_available(config)
    if data is not None:
        for sub in ("work", "inbox"):
            p = data / sub
            if p.exists():
                return [p]
        return [data]
    pilot = config.get("pilot_inbox") or "uploads/huemmecke-art/inbox"
    paths = [repo / pilot]
    uploads = repo / "uploads"
    if uploads.is_dir():
        paths.extend(sorted(uploads.glob("*.mp4")))
        paths.extend(sorted(uploads.glob("*.mov")))
    return paths


def default_out(config: dict) -> Path:
    data = catalog_data_available(config)
    if data is not None:
        return data
    return (CATALOG_ROOT / "fixtures").resolve()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="catalog.json: visuelle Gruppen (Ausschnitte) + unique Dateinamen"
    )
    p.add_argument("--source", action="append", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument(
        "--rename",
        action=argparse.BooleanOptionalAction,
        default=True,
    )
    p.add_argument(
        "--visual",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Ausschnitte derselben Arbeit per ORB/Homographie clustern (default: an)",
    )
    p.add_argument(
        "--link-videos",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Videos per Live-Photo-Stem / Keyframes an Still-Cluster hängen (default: an)",
    )
    p.add_argument("--split", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--config", type=Path)
    return p


def main() -> None:
    args = build_parser().parse_args()
    # Muss in der Terminal-Ausgabe stehen — sonst läuft ein alter Script-Stand
    print("PIPELINE_LAYOUT=flat-ready-v1  (work/ready/{id}.ext, inkl. .mov)")
    config = load_pipeline_config(args.config)
    group_cfg = config.get("grouping") or {}
    visual_cfg = group_cfg.get("visual") or {}
    repo = CATALOG_ROOT.parent

    sources = [p.expanduser().resolve() for p in (args.source or default_sources(repo, config))]
    out_root = args.out.expanduser().resolve() if args.out else default_out(config)
    catalog_path = out_root / "catalog.json"
    path_root = out_root if catalog_data_available(config) else repo
    ready_root = out_root / "work" / "ready"

    media: list[Path] = []
    seen: set[Path] = set()
    for p in iter_media(sources):
        if p.suffix.lower() not in IMAGE_EXTS | VIDEO_EXTS:
            continue
        if "eva-mats" in str(p):
            continue
        rp = p.resolve()
        if rp in seen:
            continue
        seen.add(rp)
        media.append(rp)

    # Dateiname-Seeds (IMG_0614 + Varianten)
    seed_groups: dict[str, list[Path]] = defaultdict(list)
    videos: list[Path] = []
    stills: list[Path] = []
    framed: list[Path] = []
    for path in media:
        ref = parse_legacy_path(path.name)
        role = role_for(path, ref)
        if role == "video":
            videos.append(path)
        elif role == "framed":
            framed.append(path)
            seed_groups[ref.work_id].append(path)
        else:
            stills.append(path)
            seed_groups[ref.work_id].append(path)

    run_id = str(uuid.uuid4())
    started = dt.datetime.now().isoformat(timespec="seconds")
    use_visual = args.visual and bool(visual_cfg.get("enabled", True))
    print(f"Catalog run {run_id[:8]}")
    print(f"  sources: {', '.join(str(s) for s in sources)}")
    print(f"  out:     {catalog_path}")
    print(
        f"  media:   {len(media)} stills={len(stills)} videos={len(videos)} "
        f"visual={'on' if use_visual else 'off'} "
        f"link-videos={'on' if args.link_videos else 'off'} "
        f"rename={'on' if args.rename else 'off'}"
        f"{'  DRY-RUN' if args.dry_run else ''}"
    )

    if use_visual and stills:
        clusters = cluster_paths(
            stills,
            cfg=visual_cfg,
            min_score=float(visual_cfg.get("min_score", 0.70)),
            seed_groups=dict(seed_groups),
        )
    else:
        # nur Dateiname
        clusters = []
        for gid, members in sorted(seed_groups.items()):
            only_stills = [m for m in members if role_for(m, parse_legacy_path(m.name)) == "still"]
            if only_stills:
                clusters.append(sorted(only_stills, key=cam_sort_key))

    # Framed an passendes Still-Cluster hängen (gleicher work_id-Stem)
    framed_by_stem: dict[str, list[Path]] = defaultdict(list)
    for p in framed:
        ref = parse_legacy_path(p.name)
        framed_by_stem[ref.work_id].append(p)

    # Videos deduplizieren (ready/ bevorzugen)
    video_by_name: dict[str, Path] = {}
    for vp in videos:
        key = vp.name.lower()
        prev = video_by_name.get(key)
        if prev is None:
            video_by_name[key] = vp
            continue
        prev_in_ready = "ready" in prev.parts
        cur_in_ready = "ready" in vp.parts
        if cur_in_ready and not prev_in_ready:
            video_by_name[key] = vp

    preferred_resolved = {p.resolve() for p in video_by_name.values()}
    for vp in videos:
        if vp.resolve() in preferred_resolved:
            continue
        if "ready" in vp.parts:
            continue
        if args.rename and not args.dry_run and vp.is_file():
            print(f"    rm orphan duplicate {vp}")
            vp.unlink()
        elif args.dry_run:
            print(f"    dry-rm orphan duplicate {vp}")

    video_list = sorted(video_by_name.values(), key=lambda p: p.name.lower())
    video_cfg = config.get("video") or {}
    link_cfg = video_cfg.get("link_to_stills") or {}
    use_video_link = (
        args.link_videos
        and bool(link_cfg.get("enabled", True))
        and bool(clusters)
        and bool(video_list)
    )
    videos_by_cluster: dict[int, list[tuple[Path, str, float]]] = defaultdict(list)
    linked_videos: set[Path] = set()
    if use_video_link:
        kf_root = out_root / "derivatives" / "keyframes"
        if not args.dry_run:
            kf_root.mkdir(parents=True, exist_ok=True)
        links = link_videos_to_clusters(
            video_list,
            clusters,
            visual_cfg=visual_cfg,
            every_sec=float(video_cfg.get("keyframe_every_sec") or 5),
            max_frames=int(link_cfg.get("keyframe_max") or video_cfg.get("keyframe_max") or 4),
            min_score=float(link_cfg.get("min_score") or visual_cfg.get("min_score") or 0.70),
            prefer_filename=bool(link_cfg.get("prefer_filename", True)),
            keyframe_root=kf_root if not args.dry_run else None,
            do_visual=not args.dry_run,
        )
        for vp, (ci, method, score) in links.items():
            videos_by_cluster[ci].append((vp, method, score))
            linked_videos.add(vp.resolve())
        print(
            f"  video-link: {len(linked_videos)}/{len(video_list)} Videos an Still-Cluster"
        )

    old = load_catalog(catalog_path)
    old_works = {
        w["work_id"]: w
        for w in (old.get("works") or [])
        if isinstance(w, dict) and w.get("work_id")
    }
    enrichment_by_name = build_enrichment_index(old_works)

    works_out: list[dict] = []
    renamed_n = 0
    asset_n = 0
    used_work_ids: set[str] = set()

    for cluster_idx, cluster in enumerate(clusters):
        work_id = choose_work_id(cluster)
        if work_id in used_work_ids:
            work_id = f"{work_id}-{uuid.uuid4().hex[:4]}"
        used_work_ids.add(work_id)

        # Primary: lieber Original ohne Variante mit passender Nummer, sonst größtes Bild
        primary = None
        for p in cluster:
            ref = parse_legacy_path(p.name)
            stem_id = re.sub(r"__v\d+$", "", ref.work_id, flags=re.I)
            if stem_id == work_id and ref.variant_index == 0 and not ref.framed:
                primary = p
                break
        if primary is None:
            primary = cluster[0]
        variants = [p for p in cluster if p.resolve() != primary.resolve()]
        # stabile Reihenfolge der Varianten
        variants.sort(key=cam_sort_key)

        # Framed mit gleichem Seed-Stem wie irgendein Member
        cluster_framed: list[Path] = []
        member_stems = {parse_legacy_path(p.name).work_id for p in cluster}
        for stem, flist in framed_by_stem.items():
            if stem in member_stems or stem == work_id:
                cluster_framed.extend(flist)

        cluster_videos = sorted(
            videos_by_cluster.get(cluster_idx, []),
            key=lambda t: t[0].name.lower(),
        )

        # Flat: work/ready/{work_id}.ext, {work_id}__vN.ext, …
        rename_items: list[tuple[Path, str, int]] = []
        rename_items.append((primary, work_id, 0))
        for i, vp in enumerate(variants, start=1):
            rename_items.append((vp, f"{work_id}__v{i}", i))
        for i, fp in enumerate(cluster_framed):
            rename_items.append((fp, f"{work_id}__framed" if i == 0 else f"{work_id}__framed{i}", 0))
        for i, (vp, _method, _score) in enumerate(cluster_videos):
            # Erstes Video teilt Stem mit Primary (IMG.jpg + IMG.mp4); weitere __videoN
            aid = work_id if i == 0 else f"{work_id}__video{i}"
            rename_items.append((vp, aid, i))

        planned = rename_plan(rename_items, ready_root if args.rename else primary.parent)
        if not args.rename:
            # nur IDs im Katalog, Pfade bleiben
            finals = [(src, aid, v, False) for src, _d, aid, v in planned]
        else:
            if not args.dry_run:
                ready_root.mkdir(parents=True, exist_ok=True)
            finals = apply_renames(planned, dry_run=args.dry_run)
            renamed_n += sum(1 for *_, r in finals if r)

        still_members = []
        framed_members = []
        video_members = []
        video_methods: list[str] = []
        for final_path, aid, v_idx, _ren in finals:
            # legacy: original name before rename — from planned src
            legacy = next(s.name for s, d, a, v in planned if a == aid and s.suffix.lower() == final_path.suffix.lower())
            if final_path.suffix.lower() in VIDEO_EXTS:
                role = "video"
            elif "__framed" in aid:
                role = "framed"
            else:
                role = "still"
            entry = {
                "asset_id": aid,
                "path": path_str(final_path, path_root),
                "legacy_name": legacy,
                "role": role,
                "variant_index": v_idx,
            }
            if role == "video":
                video_members.append(entry)
                for src_v, method, _sc in cluster_videos:
                    if src_v.name == legacy or src_v.resolve() == Path(legacy).resolve():
                        video_methods.append(method)
                        break
                else:
                    if cluster_videos:
                        video_methods.append(cluster_videos[min(v_idx, len(cluster_videos) - 1)][1])
            elif role == "framed":
                framed_members.append(entry)
            else:
                still_members.append(entry)
            asset_n += 1

        # Canonical meta from primary
        pref = parse_legacy_path(primary.name)
        enrich = empty_enrichment(pref.year, pref.year_source)
        notes = "visuell gruppiert (Ausschnitte)" if use_visual and len(cluster) > 1 else (
            pref.notes or ""
        )
        if len(cluster) > 1 and not use_visual:
            notes = "Dateiname-Gruppe"
        if video_members:
            methods = ", ".join(sorted(set(video_methods))) or "auto"
            extra = f"Video gelinkt ({methods})"
            notes = f"{notes}; {extra}" if notes else extra
        group_method = "visual+filename" if use_visual else "filename"
        if video_members:
            group_method = f"{group_method}+video"
        work = {
            "work_id": work_id,
            "catalog": {
                "title": work_id,
                "work_group": pref.work_group if pref.work_group != "MISC" else "CAM",
                "series": pref.volume,
                "slug": pref.slug,
                "number": pref.number,
                "technique": None,
                "description": "",
                "keywords": [],
                "language": "de",
            },
            "creation_year": enrich["creation_year"],
            "technique": enrich["technique"],
            "members": {
                "stills": still_members,
                "framed": framed_members,
                "videos": video_members,
            },
            "enrichment": {
                "year_needs_review": True,
                "technique_needs_review": True,
                "link_videos_needs_review": False,
                "notes": notes,
                "group_method": group_method,
            },
        }
        work = preserve_enrichment(old_works, work, by_name=enrichment_by_name)
        works_out.append(work)
        print(
            f"  · {work_id}  stills={len(still_members)} "
            f"framed={len(framed_members)}  videos={len(video_members)}  "
            f"[{work['enrichment']['group_method']}]"
        )

        if args.split and not args.dry_run:
            write_json(out_root / "sidecars" / "works" / f"{work_id}.json", work)

    # Unmatched videos: eigene Werke (Review-Flag)
    for vp in video_list:
        if vp.resolve() in linked_videos:
            continue
        ref = parse_legacy_path(vp.name)
        wid = re.sub(r"__v\d+$", "", ref.work_id, flags=re.I)
        if wid in used_work_ids:
            wid = f"{wid}-{uuid.uuid4().hex[:4]}"
        used_work_ids.add(wid)
        enrich = empty_enrichment(ref.year, ref.year_source)

        planned = rename_plan([(vp, wid, 0)], ready_root if args.rename else vp.parent)
        if not args.rename:
            finals = [(src, aid, v, False) for src, _d, aid, v in planned]
        else:
            if not args.dry_run:
                ready_root.mkdir(parents=True, exist_ok=True)
            finals = apply_renames(planned, dry_run=args.dry_run)
            renamed_n += sum(1 for *_, r in finals if r)

        final_path, aid, v_idx, _ren = finals[0]
        legacy = vp.name
        works_out.append(
            {
                "work_id": wid,
                "catalog": {
                    "title": ref.title,
                    "work_group": "TL",
                    "series": None,
                    "slug": ref.slug,
                    "number": ref.number,
                    "technique": None,
                    "description": "",
                    "keywords": [],
                    "language": "de",
                },
                "creation_year": enrich["creation_year"],
                "technique": enrich["technique"],
                "members": {
                    "stills": [],
                    "framed": [],
                    "videos": [
                        {
                            "asset_id": aid,
                            "path": path_str(final_path, path_root),
                            "legacy_name": legacy,
                            "role": "video",
                            "variant_index": v_idx,
                        }
                    ],
                },
                "enrichment": {
                    "year_needs_review": True,
                    "technique_needs_review": True,
                    "link_videos_needs_review": True,
                    "notes": ref.notes or "Timelapse — Werk-Link nachpflegen",
                    "group_method": "filename",
                },
            }
        )
        asset_n += 1
        print(f"  · {wid}  videos=1  [unmatched→ready]")

    # Safety net: Nested ready/{id}/ flach legen + lose work/* → ready/{id}.ext
    work_root = out_root / "work"
    if args.rename:
        flat_n = flatten_ready_subdirs(ready_root, dry_run=args.dry_run)
        if flat_n:
            renamed_n += flat_n
            print(f"  flatten: {flat_n} Datei(en) aus ready-Unterordnern → flat")
        swept = sweep_loose_media(work_root, ready_root, dry_run=args.dry_run)
        if swept:
            renamed_n += swept
            print(f"  sweep: {swept} lose Datei(en) aus work/ → ready/ (flat)")

    catalog = {
        "schema": "huemmecke.catalog/v0",
        "updated_at": started,
        "run_id": run_id,
        "work_count": len(works_out),
        "asset_count": asset_n,
        "works": works_out,
    }

    if args.dry_run:
        print(f"\nDRY-RUN: {len(works_out)} Werke, {renamed_n} Renames geplant")
    else:
        write_json(catalog_path, catalog)
        print(f"\nKatalog: {catalog_path}")
        print(f"  {len(works_out)} Werke, {asset_n} Assets, {renamed_n} umbenannt")
        if args.rename:
            print(f"  Dateien flach unter: {ready_root}/{{work_id}}.ext")


if __name__ == "__main__":
    main()
