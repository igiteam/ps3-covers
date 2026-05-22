#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# create_ps3_json_from_covers.py - Generate PS3 JSON based on existing cover images

import json
import os
from pathlib import Path

# Configuration
input_file = "ps3_games_list.txt"          # Still needed for title mappings
output_file = "ps3_games_rpcs3.json"
covers_dir = Path("covers/default")
missing_report = "ps3_missing_covers_from_mapping.txt"  # Optional report

# Supported image extensions
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.PNG', '.JPG', '.JPEG'}

# ----------------------------------------------------------------------
# 1. Build title mapping from the original text file
# ----------------------------------------------------------------------
print("📖 Reading title mappings from", input_file)
title_map = {}      # code -> title
duplicate_warning = set()

if not os.path.exists(input_file):
    print(f"❌ Error: {input_file} not found. Cannot map codes to titles.")
    exit(1)

with open(input_file, 'r', encoding='utf-8') as f:
    for line_num, line in enumerate(f, 1):
        line = line.strip()
        if not line or '=' not in line:
            continue
        code, title = line.split('=', 1)
        code = code.strip()
        title = title.strip()

        if code in title_map:
            if code not in duplicate_warning:
                print(f"⚠️  Duplicate code {code} found, keeping first title: '{title_map[code]}'")
                duplicate_warning.add(code)
        else:
            title_map[code] = title

print(f"✅ Loaded {len(title_map)} unique code–title pairs\n")

# ----------------------------------------------------------------------
# 2. Scan covers directory for existing images
# ----------------------------------------------------------------------
if not covers_dir.exists():
    print(f"❌ Covers directory '{covers_dir}' not found!")
    exit(1)

cover_files = [f for f in covers_dir.iterdir() if f.suffix in IMAGE_EXTENSIONS]
print(f"🖼️  Found {len(cover_files)} cover images in {covers_dir}")

# Build a set of codes that actually have a cover
codes_with_covers = set()
for img_path in cover_files:
    code = img_path.stem          # filename without extension
    codes_with_covers.add(code)

print(f"📝 Unique game codes with covers: {len(codes_with_covers)}\n")

# ----------------------------------------------------------------------
# 3. Create JSON entries only for codes that have a cover
# ----------------------------------------------------------------------
games = []
missing_from_mapping = []   # codes that have covers but no title in text file
no_cover_from_mapping = []  # codes that exist in mapping but lack a cover

for code in sorted(codes_with_covers):
    # Determine title
    if code in title_map:
        title = title_map[code]
    else:
        title = code   # fallback
        missing_from_mapping.append(code)
        print(f"⚠️  Cover exists but no title in text file: {code}")

    # Build cover URL (relative path, using forward slashes)
    cover_rel_path = f"{covers_dir}/{code}.png"  # adjust extension if needed
    # Actually find the real filename extension
    matched_file = None
    for ext in IMAGE_EXTENSIONS:
        test_path = covers_dir / f"{code}{ext}"
        if test_path.exists():
            matched_file = test_path
            break
    if matched_file:
        cover_rel_path = str(matched_file).replace("\\", "/")
        filename = matched_file.name
    else:
        # Should not happen because we iterated over files, but keep safety
        continue

    games.append({
        "title": title,
        "cover_url": cover_rel_path,
        "filename": filename,
        "code": code
    })
    print(f"✓ {code} – {title}")

# Also compute which codes from the text file are missing covers
for code in title_map:
    if code not in codes_with_covers:
        no_cover_from_mapping.append(f"{code} – {title_map[code]}")

# ----------------------------------------------------------------------
# 4. Write JSON output
# ----------------------------------------------------------------------
with open(output_file, 'w', encoding='utf-8') as f:
    json.dump(games, f, indent=2, ensure_ascii=False)

print("\n" + "="*55)
print(f"✅ JSON created: {output_file}")
print(f"📊 Total games with covers: {len(games)}")
print(f"   – Titles from text file: {len(games) - len(missing_from_mapping)}")
print(f"   – Fallback titles (code only): {len(missing_from_mapping)}")
print(f"🖼️  Total cover images found: {len(codes_with_covers)}")
print(f"📖 Total unique codes in mapping: {len(title_map)}")
print(f"❌ Missing covers (in mapping but no image): {len(no_cover_from_mapping)}")

# ----------------------------------------------------------------------
# 5. Optional reports
# ----------------------------------------------------------------------
if missing_from_mapping:
    report_file = "ps3_codes_without_title.txt"
    with open(report_file, 'w', encoding='utf-8') as f:
        for code in missing_from_mapping:
            f.write(f"{code}\n")
    print(f"📝 Codes with cover but no title saved to: {report_file}")

if no_cover_from_mapping:
    with open(missing_report, 'w', encoding='utf-8') as f:
        f.write("These codes exist in the text file but have no cover image:\n")
        f.write("="*60 + "\n")
        for entry in no_cover_from_mapping:
            f.write(f"{entry}\n")
    print(f"📝 Missing covers report saved to: {missing_report}")

# Show a few examples if fallback titles were used
if missing_from_mapping:
    print("\n📋 First 5 codes that used fallback titles:")
    for code in missing_from_mapping[:5]:
        print(f"   {code}")