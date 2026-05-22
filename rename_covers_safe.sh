#!/bin/bash
# rename_covers_safe.sh - Smart renaming with duplicate handling

cd downloaded_covers 2>/dev/null || { echo "❌ Directory not found"; exit 1; }

echo "🎨 Smart PS3 Cover Renamer"
echo "=========================="
echo ""

# Create a backup directory
mkdir -p ../backup_covers
echo "📦 Backing up originals to ../backup_covers/"

renamed=0
duplicates=0

for file in *.jpg; do
    [ -e "$file" ] || continue
    
    # Extract serial (everything before first underscore)
    serial=$(echo "$file" | cut -d'_' -f1)
    new_name="${serial}.jpg"
    
    # Backup original
    cp "$file" "../backup_covers/$file"
    
    # Check if target already exists
    if [ -e "$new_name" ]; then
        # Keep the original with game ID for duplicates
        echo "⚠ Duplicate: $serial has multiple covers - keeping $file as is"
        ((duplicates++))
    else
        # Rename single cover files
        mv "$file" "$new_name"
        echo "✅ $file → $new_name"
        ((renamed++))
    fi
done

echo ""
echo "📊 RESULTS"
echo "=========="
echo "✅ Renamed single covers: $renamed"
echo "⚠ Kept duplicate files: $duplicates"
echo "📁 Backups saved to: ../backup_covers/"
echo ""
echo "💡 Duplicate files (multiple covers per serial) preserved with their game IDs"