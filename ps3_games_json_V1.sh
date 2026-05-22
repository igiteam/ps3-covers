#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# create_ps3_json.py - Create PS3 games JSON from text file with cover existence check

import json
import os

input_file = "ps3_games_list.txt"
output_file = "ps3_games_rpcs3.json"
missing_file = "ps3_missing_covers.txt"
duplicates_file = "ps3_duplicates_removed.txt"
covers_dir = "covers/default"
default_cover = f"{covers_dir}/ps3_cover_default.png"

# Create covers directory if it doesn't exist
if not os.path.exists(covers_dir):
    print(f"⚠️  Warning: Covers directory '{covers_dir}' not found")
    os.makedirs(covers_dir, exist_ok=True)

# Read the text file and remove duplicates based on title (case-insensitive)
games_dict = {}  # Use dict to store unique games by title (lowercase)
duplicates = []  # Store duplicate entries

with open(input_file, 'r') as f:
    for line_num, line in enumerate(f, 1):
        line = line.strip()
        if not line or '=' not in line:
            continue
            
        code, title = line.split('=', 1)
        code = code.strip()
        title = title.strip()
        
        # Use lowercase title for duplicate checking (case-insensitive)
        title_lower = title.lower()
        
        if title_lower not in games_dict:
            # First occurrence - store it
            games_dict[title_lower] = {
                "code": code,
                "title": title,
                "original_line": line,
                "line_num": line_num
            }
        else:
            # Duplicate found
            duplicates.append({
                "code": code,
                "title": title,
                "original_code": games_dict[title_lower]["code"],
                "original_title": games_dict[title_lower]["title"],
                "line_num": line_num
            })
            print(f"⚠️  Duplicate removed: {code} - {title} (first seen as: {games_dict[title_lower]['code']} - {games_dict[title_lower]['title']})")

# Now process unique games
games = []
missing_covers = []

for title_lower, game_info in games_dict.items():
    code = game_info["code"]
    title = game_info["title"]
    
    filename = f"{code}.jpg"
    cover_path = f"{covers_dir}/{filename}"
    
    if os.path.exists(cover_path):
        cover_url = cover_path
        print(f"✓ Found cover: {code} - {title}")
    else:
        cover_url = default_cover
        missing_covers.append(f"{code} - {title}")
        print(f"❌ Missing cover: {code} - {title}")
    
    games.append({
        "title": title,
        "cover_url": cover_url,
        "filename": filename,
        "code": code  # Include code for reference
    })

# Write JSON file
with open(output_file, 'w', encoding='utf-8') as f:
    json.dump(games, f, indent=2, ensure_ascii=False)

# Write missing covers to text file (clean format)
with open(missing_file, 'w', encoding='utf-8') as f:
    for missing in missing_covers:
        f.write(f"{missing}\n")

# Write duplicates to text file for review
if duplicates:
    with open(duplicates_file, 'w', encoding='utf-8') as f:
        f.write("Duplicates removed from ps3_games_list.txt:\n")
        f.write("="*60 + "\n\n")
        for dup in duplicates:
            f.write(f"Line {dup['line_num']}: {dup['code']} = {dup['title']}\n")
            f.write(f"  → First occurrence: {dup['original_code']} = {dup['original_title']}\n\n")
    print(f"\n📝 Duplicates saved to: {duplicates_file}")

# Print summary
print("\n" + "="*50)
print(f"✅ Created {output_file} with {len(games)} unique games")
print(f"📊 Original entries: {len(games_dict) + len(duplicates)}")
print(f"🗑️  Duplicates removed: {len(duplicates)}")
print(f"📁 Covers found: {len(games) - len(missing_covers)}")
print(f"🖼️  Default covers used: {len(missing_covers)}")
print(f"📝 Missing covers saved to: {missing_file}")

# Show first 5 missing covers as example
if missing_covers:
    print("\n📋 First 5 missing covers:")
    for missing in missing_covers[:5]:
        print(f"   {missing}")

# Show duplicate statistics by region/code pattern (optional)
if duplicates:
    print(f"\n📊 Duplicate statistics:")
    region_stats = {}
    for dup in duplicates:
        region = dup['code'][:4] if len(dup['code']) >= 4 else dup['code']
        region_stats[region] = region_stats.get(region, 0) + 1
    
    if region_stats:
        print("   Duplicates by region code prefix:")
        for region, count in sorted(region_stats.items())[:5]:
            print(f"     {region}: {count} duplicates")