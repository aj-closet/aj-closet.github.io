# AI Wardrobe Studio (GitHub Pages Edition)

Interactive 2D/3D wardrobe organizer and intelligent outfit recommender hosted **100% free on GitHub Pages** — zero external image CDN, zero backend server, and zero Git bloat.

## How Images Are Hosted Without an External CDN

- **Raw camera originals stay in Google Drive** (`01_*` through `07_*` are excluded by `.gitignore`).
- **GitHub stores only lightweight transparent WebP cutouts** in `assets/cutouts/` (~13 KB per garment → **1.6 MB total for 119 garments**).
- Even at **1,000+ garments**, your entire image library stays under **~15 MB** (well below GitHub Pages' 1 GB limit) and loads fast worldwide via GitHub Pages' Fastly CDN with browser lazy-loading.

## Repository Layout

```text
Closet/
├── .gitignore                  # Ignores 600MB+ raw Drive photo folders & zips
├── .nojekyll                   # Serves static assets directly on GitHub Pages
├── index.html                  # Production AI Wardrobe Studio app
├── data/
│   └── wardrobe.json           # 119-item tagged catalog (relative ./assets/cutouts/ paths)
├── assets/
│   └── cutouts/                # 119 color-corrected transparent WebP cutouts (~1.6 MB)
├── incoming/                   # Drop raw phone photos here for GitHub Actions auto-optimization
├── scripts/
│   └── process_new_clothes.py  # Color-correction + background removal + WebP converter
└── .github/
    └── workflows/
        ├── deploy-pages.yml        # Auto-deploys to https://<user>.github.io/<repo>/
        └── optimize-incoming.yml   # Auto-converts photos uploaded to incoming/ into WebP cutouts
```

## Quick Start (Publish to GitHub Pages)

The 119 color-corrected cutouts are already extracted and tracked in `assets/cutouts/`.

1. Initialize Git inside `Closet/` and push to GitHub:
   ```bash
   git init -b main
   git add .
   git commit -m "feat: launch AI Wardrobe Studio with 119 cutouts"
   git remote add origin https://github.com/aj-closet/aj-closet.github.io.git
   git push -u origin main
   ```
2. In GitHub → **Settings → Pages → Build and deployment**, set **Source** to **GitHub Actions**.
3. Your live studio will be online at `https://aj-closet.github.io/`.

## Adding New Clothes Later (Two Easy Ways)

- **From your phone (zero terminal):** Upload a new photo into `incoming/` via the GitHub mobile app or web UI. GitHub Actions automatically white-balances the photo, removes the background, saves a ~13 KB `.webp` in `assets/cutouts/`, appends it to `data/wardrobe.json`, deletes the raw file from `incoming/`, and redeploys Pages.
- **Locally from Drive:** Drop raw photos into `06_Inbox_Unsorted/` and run:
  ```bash
  python3 scripts/process_new_clothes.py --input 06_Inbox_Unsorted
  git add assets/cutouts/ data/wardrobe.json && git commit -m "add new garments" && git push
  ```
