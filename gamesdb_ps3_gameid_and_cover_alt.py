#!/usr/bin/env python3
"""
gamesdb_ps3_gameid_and_cover_v2.py
Improved version with better rate limiting, retries, and resume capability
"""

import os
import re
import time
import json
import requests
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dotenv import load_dotenv

load_dotenv()

class GamesDBImprovedFetcher:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.thegamesdb.net"
        self.ps3_platform_id = 21
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': 'PS3CoverFetcher/2.0'})
        self.request_count = 0
        self.last_request_time = 0
        self.min_interval = 1.0  # 1 second between requests (more conservative)
        
    def rate_limited_request(self, endpoint: str, params: Dict, retries=3) -> Optional[Dict]:
        """Make rate-limited request with exponential backoff"""
        # Enforce minimum time between requests
        now = time.time()
        time_since_last = now - self.last_request_time
        if time_since_last < self.min_interval:
            time.sleep(self.min_interval - time_since_last)
        
        for attempt in range(retries):
            params['apikey'] = self.api_key
            self.request_count += 1
            self.last_request_time = time.time()
            
            try:
                response = self.session.get(f"{self.base_url}{endpoint}", params=params, timeout=10)
                
                if response.status_code == 200:
                    return response.json()
                elif response.status_code == 429:
                    wait_time = (2 ** attempt) * 5  # 5, 10, 20 seconds
                    print(f"    Rate limited! Waiting {wait_time}s...")
                    time.sleep(wait_time)
                    continue
                elif response.status_code in [403, 406]:
                    return None
                else:
                    if attempt < retries - 1:
                        time.sleep(2)
                        continue
                    return None
                    
            except Exception as e:
                if attempt < retries - 1:
                    time.sleep(2)
                    continue
                print(f"    Request failed: {e}")
                return None
        
        return None
    
    def search_game_by_name(self, game_name: str) -> Optional[List[Dict]]:
        """Search for PS3 games by name with rate limiting"""
        if not game_name or len(game_name) < 3:
            return None
        
        params = {
            'name': game_name,
            'filter[platform]': str(self.ps3_platform_id),
            'include': 'boxart',
            'page': 1
        }
        
        result = self.rate_limited_request('/v1.1/Games/ByGameName', params)
        
        if result and result.get('data', {}).get('games'):
            return result['data']['games']
        return None
    
    def get_game_details(self, game_id: int) -> Optional[Dict]:
        """Get detailed game info including cover art"""
        params = {
            'id': str(game_id),
            'include': 'boxart,platform'
        }
        
        result = self.rate_limited_request('/v1/Games/ByGameID', params)
        
        if result and result.get('data', {}).get('games'):
            game_data = result['data']['games'][0]
            
            # Extract cover URL
            cover_url = None
            if result.get('include', {}).get('boxart', {}).get('data'):
                boxart_data = result['include']['boxart']['data']
                game_id_str = str(game_id)
                if game_id_str in boxart_data:
                    for image in boxart_data[game_id_str]:
                        if image.get('type') == 'boxart' and image.get('side') == 'front':
                            base_url = result['include']['boxart']['base_url']
                            if base_url and image.get('filename'):
                                for size in ['large', 'medium', 'original']:
                                    if size in base_url and base_url[size]:
                                        cover_url = base_url[size] + image['filename']
                                        break
                                break
            
            return {
                'id': game_data.get('id'),
                'title': game_data.get('game_title'),
                'cover_url': cover_url
            }
        return None

def load_processed_serials(output_dir: str) -> set:
    """Load already processed serials from downloaded files"""
    processed = set()
    cover_dir = Path(output_dir)
    if cover_dir.exists():
        for file in cover_dir.glob('*.jpg'):
            # Extract serial from filename (format: SERIAL_*.jpg)
            serial = file.name.split('_')[0]
            processed.add(serial)
    return processed

def main():
    input_file = "ps3_missing_covers.txt"
    cover_dir = "downloaded_covers"
    resume_file = "processed_serials.txt"
    
    api_key = os.getenv('GAMESDB_APIKEY')
    if not api_key:
        print("ERROR: GAMESDB_APIKEY not found in .env")
        return
    
    # Load already processed games
    processed_serials = load_processed_serials(cover_dir)
    print(f"Already processed {len(processed_serials)} games")
    
    # Load missing games
    with open(input_file, 'r') as f:
        games = []
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                parts = line.split(' - ', 1)
                if len(parts) == 2:
                    serial = parts[0].strip()
                    if serial not in processed_serials:
                        games.append((serial, parts[1].strip()))
    
    print(f"Remaining to process: {len(games)}")
    
    if not games:
        print("All games already processed!")
        return
    
    fetcher = GamesDBImprovedFetcher(api_key)
    Path(cover_dir).mkdir(exist_ok=True)
    
    # Filter out non-game entries that will never be found
    skip_keywords = ['emulator', 'manager', 'homebrew', 'linux', 'other os', 'demo', 'update']
    
    for idx, (serial, title) in enumerate(games, 1):
        print(f"[{idx}/{len(games)}] {serial} - {title[:50]}")
        
        # Skip obvious non-games
        if any(keyword in title.lower() for keyword in skip_keywords):
            print(f"  ⏭ Skipping (non-game/utility)")
            continue
        
        # Search for the game
        games_list = fetcher.search_game_by_name(fetcher.clean_game_name(title))
        
        if games_list:
            game = games_list[0]
            details = fetcher.get_game_details(game['id'])
            
            if details and details['cover_url']:
                safe_name = f"{serial}_{details['id']}.jpg"
                output_path = Path(cover_dir) / safe_name
                
                # Download
                resp = requests.get(details['cover_url'], timeout=30)
                if resp.status_code == 200:
                    with open(output_path, 'wb') as f:
                        f.write(resp.content)
                    print(f"  ✓ Downloaded: {details['title']}")
                else:
                    print(f"  ✗ Download failed")
            else:
                print(f"  ⚠ No cover available")
        else:
            print(f"  ✗ Not found")
        
        print()
        
        # Save progress every 10 games
        if idx % 10 == 0:
            with open(resume_file, 'w') as f:
                for serial, _ in games[:idx]:
                    f.write(f"{serial}\n")
    
    print(f"\n✅ Complete! Downloaded covers to {cover_dir}/")

if __name__ == "__main__":
    main()