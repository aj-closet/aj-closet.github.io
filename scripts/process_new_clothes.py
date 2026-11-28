#!/usr/bin/env python3
"""
AI Wardrobe Studio - Image Optimization & Auto-Cutout Pipeline
--------------------------------------------------------------
Converts raw phone photos (even under warm orange/yellow indoor lighting)
into lightweight (~13 KB), natural-daylight, transparent WebP cutouts
for zero-cost GitHub Pages hosting.

Usage:
  Local (from Google Drive 06_Inbox_Unsorted):
    python3 scripts/process_new_clothes.py --input 06_Inbox_Unsorted

  GitHub Actions (from incoming/ folder):
    python3 scripts/process_new_clothes.py --input incoming --cleanup-input
"""

import argparse
import json
import os
import re
import cv2
import numpy as np
from PIL import Image, ImageOps


def sample_background_rgb(rgb: np.ndarray) -> np.ndarray:
    """Sample neutral background pixels around the 6% border of the photo."""
    h, w, _ = rgb.shape
    m = max(10, int(min(h, w) * 0.06))
    border = np.vstack([
        rgb[:m, :, :].reshape(-1, 3),
        rgb[-m:, :, :].reshape(-1, 3),
        rgb[:, :m, :].reshape(-1, 3),
        rgb[:, -m:, :].reshape(-1, 3),
    ]).astype(np.float32)
    lum = 0.299 * border[:, 0] + 0.587 * border[:, 1] + 0.114 * border[:, 2]
    sat = (border.max(axis=1) - border.min(axis=1)) / (border.max(axis=1) + 1e-5)
    valid = border[(lum > 90) & (lum < 245) & (sat < 0.35)]
    if len(valid) < 50:
        valid = border[(lum > 70) & (lum < 245)]
    return np.median(valid if len(valid) >= 20 else border, axis=0)


def white_balance_natural(rgb: np.ndarray) -> np.ndarray:
    """Remove warm orange/yellow tungsten cast using border neutral reference."""
    bg = sample_background_rgb(rgb)
    target = float(np.mean(bg))
    gains = np.clip(target / np.maximum(bg, 1.0), 0.78, 1.32)
    gains = 1.0 + 0.85 * (gains - 1.0)
    balanced = np.clip(rgb.astype(np.float32) * gains[None, None, :], 0, 255).astype(np.uint8)
    return balanced


def extract_cutout(img_path: str, max_dim: int = 480) -> Image.Image:
    """Color-correct, remove background via GrabCut (unless already transparent), tight-crop, and resize."""
    with Image.open(img_path) as raw_img:
        pil_img = ImageOps.exif_transpose(raw_img)
        has_alpha = pil_img.mode in ("RGBA", "LA") or (pil_img.mode == "P" and "transparency" in pil_img.info)
        if has_alpha:
            rgba_orig = pil_img.convert("RGBA")
            rgba_orig.thumbnail((900, 900), Image.Resampling.LANCZOS)
            arr = np.array(rgba_orig)
            alpha = arr[:, :, 3]
            h, w = alpha.shape
            m = max(4, int(min(h, w) * 0.06))
            border_alpha = np.concatenate([
                alpha[:m, :].ravel(),
                alpha[-m:, :].ravel(),
                alpha[:, :m].ravel(),
                alpha[:, -m:].ravel(),
            ])
            if np.mean(border_alpha < 128) > 0.10:
                rgb = white_balance_natural(arr[:, :, :3])
                rgba = np.dstack([rgb, alpha])
                ys, xs = np.where(alpha > 20)
                if len(xs) > 20 and len(ys) > 20:
                    pad = 10
                    x0, x1 = max(0, xs.min() - pad), min(w, xs.max() + pad)
                    y0, y1 = max(0, ys.min() - pad), min(h, ys.max() + pad)
                    rgba = rgba[y0:y1, x0:x1]
                out = Image.fromarray(rgba, mode="RGBA")
                out.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                return out

        pil_rgb = pil_img.convert("RGB")

    # Downscale for fast GrabCut
    pil_rgb.thumbnail((900, 900), Image.Resampling.LANCZOS)
    rgb = white_balance_natural(np.array(pil_rgb))

    h, w, _ = rgb.shape
    if w < 30 or h < 30:
        raise ValueError(f"Image too small for cutout extraction ({w}x{h})")

    mask = np.zeros((h, w), np.uint8)
    margin_x = max(8, int(w * 0.05))
    margin_y = max(8, int(h * 0.05))
    rect = (margin_x, margin_y, w - 2 * margin_x, h - 2 * margin_y)

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    cv2.grabCut(bgr, mask, rect, bgd_model, fgd_model, 5, cv2.GC_INIT_WITH_RECT)

    fg_mask = np.where((mask == 2) | (mask == 0), 0, 255).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)
    fg_mask = cv2.GaussianBlur(fg_mask, (3, 3), 0)

    rgba = np.dstack([rgb, fg_mask])
    ys, xs = np.where(fg_mask > 20)
    if len(xs) > 100 and len(ys) > 100:
        pad = 10
        x0, x1 = max(0, xs.min() - pad), min(w, xs.max() + pad)
        y0, y1 = max(0, ys.min() - pad), min(h, ys.max() + pad)
        rgba = rgba[y0:y1, x0:x1]

    out = Image.fromarray(rgba, mode="RGBA")
    out.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    return out


def next_item_id(items: list) -> int:
    nums = []
    for it in items:
        m = re.match(r"W(\d+)", str(it.get("id", "")))
        if m:
            nums.append(int(m.group(1)))
    return max(nums, default=0) + 1


def main():
    parser = argparse.ArgumentParser(description="Optimize new wardrobe photos for GitHub Pages.")
    parser.add_argument("--input", default="06_Inbox_Unsorted", help="Folder with raw photos")
    parser.add_argument("--output", default="assets/cutouts", help="Output folder for WebP cutouts")
    parser.add_argument("--json", default="data/wardrobe.json", help="Path to wardrobe.json")
    parser.add_argument("--cleanup-input", action="store_true", help="Remove processed files from input folder (use for incoming/)")
    args = parser.parse_args()

    os.makedirs(args.output, exist_ok=True)
    with open(args.json, "r", encoding="utf-8") as f:
        items = json.load(f)

    allowed_exts = {".jpg", ".jpeg", ".png", ".webp"}
    files = sorted(
        os.path.join(args.input, name)
        for name in os.listdir(args.input)
        if os.path.isfile(os.path.join(args.input, name))
        and os.path.splitext(name)[1].lower() in allowed_exts
    )
    if not files:
        print(f"No new images found in {args.input}/")
        return

    nid = next_item_id(items)
    added = 0
    for fpath in files:
        wid = f"W{nid:03d}"
        out_path = os.path.join(args.output, f"{wid}.webp")
        try:
            cutout = extract_cutout(fpath)
            cutout.save(out_path, "WEBP", quality=80, method=6)
        except Exception as exc:
            print(f"[ERROR] Failed to process {os.path.basename(fpath)}: {exc}")
            continue
        kb = os.path.getsize(out_path) / 1024
        print(f"[OK] {os.path.basename(fpath)} -> {out_path} ({kb:.1f} KB)")

        items.append({
            "id": wid,
            "name": f"New Item {wid} (Edit in data/wardrobe.json)",
            "slot": "Top",
            "sub": "T-Shirt",
            "primaryColor": "Neutral",
            "tone": "Neutral",
            "pattern": "Solid",
            "loudness": "Minimal",
            "layerRole": "Base",
            "weight": "Midweight",
            "tempMin": 60,
            "tempMax": 85,
            "weatherTags": "Mild, Warm",
            "formality": 2,
            "occasions": "Casual",
            "img": f"./assets/cutouts/{wid}.webp"
        })
        if args.cleanup_input:
            os.remove(fpath)
        nid += 1
        added += 1

    with open(args.json, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)
    print(f"Added {added} new item(s) to {args.json}. Total items: {len(items)}")


if __name__ == "__main__":
    main()
