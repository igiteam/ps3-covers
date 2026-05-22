#!/usr/bin/env python3
"""
gamesdb_ps3_gameid_and_cover.py
Fetches PS3 game IDs and cover art information from TheGamesDB API
Handles game bundles/compilations by extracting individual games
"""

import os
import re
import time
import json
import requests
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Set
from dotenv import load_dotenv
from urllib.parse import quote
from collections import defaultdict

# Load environment variables
load_dotenv()
platform_id = 12
class GamesDBPS3CoverFetcher:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.thegamesdb.net"
        self.ps3_platform_id = platform_id  # PS3 platform ID in TheGamesDB
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': 'PS3CoverFetcher/1.0'})
        self.cache = {}  # Cache for game lookups
        self.game_id_cache = {}  # Cache for game IDs by name
        
    def make_request(self, endpoint: str, params: Dict) -> Optional[Dict]:
        """Make API request with rate limiting"""
        params['apikey'] = self.api_key
        time.sleep(0.3)  # Rate limiting - 3 requests per second max
        
        # Create cache key
        cache_key = f"{endpoint}_{json.dumps(params, sort_keys=True)}"
        if cache_key in self.cache:
            return self.cache[cache_key]
        
        try:
            response = self.session.get(f"{self.base_url}{endpoint}", params=params, timeout=10)
            if response.status_code == 200:
                result = response.json()
                self.cache[cache_key] = result
                return result
            elif response.status_code == 403:
                print(f"  API key error or rate limit exceeded")
                return None
            elif response.status_code == 406:
                print(f"  Invalid parameters")
                return None
            else:
                print(f"  HTTP {response.status_code}")
                return None
        except Exception as e:
            print(f"  Request failed: {e}")
            return None
    
    def extract_individual_games(self, title: str) -> List[str]:
        """Extract individual game titles from bundle/compilation names"""
        games = []
        
        # Common patterns for bundles
        patterns = [
            # Pack: Game1 / Game2 / Game3
            r'(?:Pack|Collection|Bundle|Compilation|Trilogy):\s*([^/]+(?:\s*/\s*[^/]+)+)',
            # Game1 / Game2 / Game3 Pack
            r'([^/]+(?:\s*/\s*[^/]+)+)\s+(?:Pack|Collection|Bundle)',
            # Game1 and Game2
            r'(.+?)\s+and\s+(.+)',
            # Game1 & Game2
            r'(.+?)\s+&\s+(.+)',
            # Game1 + Game2
            r'(.+?)\s+\+\s+(.+)',
            # Vol. X: Game1, Game2
            r'Vol\.\s*\d+[:\s]+(.+)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, title, re.IGNORECASE)
            if match:
                # Split by /, and, &, or commas
                games_str = match.group(1)
                # Split by common separators
                for separator in [' / ', ' and ', ' & ', ' + ', ', ']:
                    if separator in games_str:
                        parts = games_str.split(separator)
                        for part in parts:
                            clean = self.clean_game_name(part.strip())
                            if clean and len(clean) > 3:
                                games.append(clean)
                        break
                else:
                    # No separator found, use the whole string
                    clean = self.clean_game_name(games_str.strip())
                    if clean and len(clean) > 3:
                        games.append(clean)
                break
        
        # If no bundle pattern found, return cleaned title
        if not games:
            # Remove serial prefix (e.g., "ASIA00048 - ")
            title_without_serial = re.sub(r'^[A-Z]{4,5}\d{5,8}\s*-\s*', '', title)
            games = [self.clean_game_name(title_without_serial)]
        
        # Deduplicate
        return list(set(games))
    
    def search_game_by_name(self, game_name: str) -> Optional[List[Dict]]:
        """Search for PS3 games by name"""
        if not game_name or len(game_name) < 3:
            return None
        
        # Check cache
        cache_key = game_name.lower()
        if cache_key in self.game_id_cache:
            return self.game_id_cache[cache_key]
        
        params = {
            'name': game_name,
            'filter[platform]': str(self.ps3_platform_id),
            'fields': 'players,publishers,genres,overview,last_updated,rating,youtube',
            'include': 'boxart,platform',
            'page': 1
        }
        
        result = self.make_request('/v1.1/Games/ByGameName', params)
        
        if result and result.get('data', {}).get('games'):
            games = result['data']['games']
            self.game_id_cache[cache_key] = games
            return games
        return None
    
    def search_game_by_serial(self, serial: str) -> Optional[Dict]:
        """Search for game by serial/unique ID"""
        params = {
            'uid': serial,
            'filter[platform]': str(self.ps3_platform_id),
            'fields': 'players,publishers,genres,overview,last_updated,rating,youtube',
            'include': 'boxart,platform'
        }
        
        result = self.make_request('/v1/Games/ByGameUniqueID', params)
        
        if result and result.get('data', {}).get('games'):
            games = result['data']['games']
            if games:
                return games[0]
        return None
    
    def get_game_details(self, game_id: int) -> Optional[Dict]:
        """Get detailed game info including cover art"""
        params = {
            'id': str(game_id),
            'fields': 'players,publishers,genres,overview,last_updated,rating,youtube',
            'include': 'boxart,platform'
        }
        
        result = self.make_request('/v1/Games/ByGameID', params)
        
        if result and result.get('data', {}).get('games'):
            games = result['data']['games']
            if games:
                game_data = games[0]
                
                # Extract cover art URL if available
                cover_url = None
                if result.get('include', {}).get('boxart', {}).get('data'):
                    boxart_data = result['include']['boxart']['data']
                    game_id_str = str(game_id)
                    if game_id_str in boxart_data:
                        for image in boxart_data[game_id_str]:
                            if image.get('type') == 'boxart' and image.get('side') == 'front':
                                base_url = result['include']['boxart']['base_url']
                                if base_url and image.get('filename'):
                                    # Try to get the best quality
                                    for size in ['large', 'medium', 'thumb']:
                                        if size in base_url and base_url[size]:
                                            cover_url = base_url[size] + image['filename']
                                            break
                                    if not cover_url and 'original' in base_url:
                                        cover_url = base_url['original'] + image['filename']
                                break
                
                return {
                    'id': game_data.get('id'),
                    'title': game_data.get('game_title'),
                    'release_date': game_data.get('release_date'),
                    'cover_url': cover_url,
                    'platform_id': game_data.get('platform'),
                    'game_data': game_data
                }
        return None
    
    def clean_game_name(self, name: str) -> str:
        """Clean game name for better search results"""
        if not name:
            return ""
        
        # Remove common suffixes and editions
        patterns = [
            r'\s*[\[(](Best|Collection|Complete|Deluxe|Edition|Game of the Year|GOTY|Greatest Hits|Platinum|Premium|Special)[\])].*$',
            r'\s*[-:]\s*(Best|Collection|Complete|Deluxe|Edition|Game of the Year|GOTY|Greatest Hits|Platinum|Premium|Special).*$',
            r'\s*\([^)]*?(Best|Collection|Complete|Deluxe|Edition|GOTY|Greatest Hits|Platinum|Special)[^)]*?\)\s*$',
            r'\s*Vol\.?\s*\d+.*$',
            r'\s*:\s*.*$',  # Remove subtitle after colon
            r'\s*\([^)]*\)$',  # Remove parentheticals
            r'\s*\[[^\]]*\]$',  # Remove brackets
            r'\s*\[Not For Resale\]$',  # Remove special markers
            r'\s*\[Favoritos\]$',  # Remove special markers
        ]
        
        cleaned = name
        for pattern in patterns:
            cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE)
        
        # Remove trailing spaces and punctuation
        cleaned = cleaned.strip().rstrip('-:')
        
        # Return cleaned name or original if too short
        return cleaned if len(cleaned) > 3 else name.strip()
    
    def parse_game_list(self, filepath: str) -> List[Tuple[str, str]]:
        """Parse game list from text file"""
        games = []
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    # Split serial and title
                    parts = line.split(' - ', 1)
                    if len(parts) == 2:
                        serial = parts[0].strip()
                        title = parts[1].strip()
                        games.append((serial, title))
                    else:
                        games.append((line, line))
        return games
    
    def save_results(self, results: Dict, output_file: str):
        """Save results to JSON file"""
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        print(f"Results saved to {output_file}")
    
    def download_cover(self, url: str, output_path: str) -> bool:
        """Download cover image"""
        try:
            response = self.session.get(url, timeout=30)
            if response.status_code == 200:
                with open(output_path, 'wb') as f:
                    f.write(response.content)
                return True
            else:
                print(f"    HTTP {response.status_code}")
        except Exception as e:
            print(f"    Download failed: {e}")
        return False

def main():
    # Configuration
    input_file = "ps3_missing_covers.txt"
    output_json = "ps3_covers_data.json"
    cover_download_dir = "downloaded_covers"
    manual_file = "manual_search_needed.txt"
    
    # Check for API key
    api_key = os.getenv('GAMESDB_APIKEY')
    if not api_key:
        print("ERROR: GAMESDB_APIKEY not found in .env file")
        print("Please create a .env file with:")
        print("GAMESDB_APIKEY=your_api_key_here")
        return
    
    # Initialize fetcher
    fetcher = GamesDBPS3CoverFetcher(api_key)
    
    # Load game lists
    print(f"Loading games from {input_file}...")
    if not os.path.exists(input_file):
        print(f"ERROR: {input_file} not found!")
        return
    
    missing_games = fetcher.parse_game_list(input_file)
    print(f"Found {len(missing_games)} games with missing covers")
    
    # Create download directory
    Path(cover_download_dir).mkdir(exist_ok=True)
    
    # Process games
    results = {
        'found': [],
        'not_found': [],
        'bundles_processed': [],
        'stats': {
            'total': len(missing_games),
            'found_count': 0,
            'not_found_count': 0,
            'covers_downloaded': 0,
            'bundles_processed': 0
        }
    }
    
    print("\n" + "="*80)
    print("Starting search for missing PS3 covers...")
    print("="*80 + "\n")
    
    manual_search = []
    
    for idx, (serial, title) in enumerate(missing_games, 1):
        print(f"[{idx}/{len(missing_games)}] Processing: {serial}")
        print(f"  Title: {title[:80]}")
        
        # Check if this is a bundle/compilation
        is_bundle = any(keyword in title.lower() for keyword in 
                       ['pack', 'collection', 'bundle', 'compilation', 'trilogy', 'vol.', 'best hit'])
        
        game_info = {
            'serial': serial,
            'original_title': title,
            'is_bundle': is_bundle,
            'found': False,
            'games_found': [],
            'cover_downloaded': False,
            'downloaded_files': []
        }
        
        if is_bundle:
            print(f"  ℹ Detected as bundle/compilation")
            individual_games = fetcher.extract_individual_games(title)
            print(f"  Extracted games: {individual_games}")
            
            bundle_results = []
            for game_name in individual_games:
                print(f"    Searching for: {game_name}")
                games_list = fetcher.search_game_by_name(game_name)
                
                if games_list:
                    game = games_list[0]
                    game_id = game.get('id')
                    game_title = game.get('game_title', game_name)
                    print(f"      ✓ Found: {game_title} (ID: {game_id})")
                    
                    game_details = fetcher.get_game_details(game_id)
                    if game_details:
                        cover_url = game_details.get('cover_url')
                        if cover_url:
                            # Download cover for this individual game
                            safe_filename = f"{serial}_{game_id}_{game_name.replace(' ', '_')}.jpg"
                            output_path = Path(cover_download_dir) / safe_filename
                            
                            print(f"      Downloading cover: {safe_filename}")
                            if fetcher.download_cover(cover_url, output_path):
                                bundle_results.append({
                                    'name': game_name,
                                    'game_id': game_id,
                                    'title': game_title,
                                    'cover_url': cover_url,
                                    'downloaded_file': str(output_path)
                                })
                                game_info['downloaded_files'].append(str(output_path))
                                results['stats']['covers_downloaded'] += 1
                                print(f"      ✓ Cover saved")
                            else:
                                print(f"      ✗ Download failed")
                                bundle_results.append({
                                    'name': game_name,
                                    'game_id': game_id,
                                    'title': game_title,
                                    'cover_url': cover_url,
                                    'downloaded_file': None
                                })
                        else:
                            print(f"      ⚠ No cover URL found")
                            bundle_results.append({
                                'name': game_name,
                                'game_id': game_id,
                                'title': game_title,
                                'cover_url': None,
                                'downloaded_file': None
                            })
                    else:
                        print(f"      ✗ Could not fetch details")
                else:
                    print(f"      ✗ Not found")
            
            if bundle_results:
                game_info['found'] = True
                game_info['games_found'] = bundle_results
                results['stats']['bundles_processed'] += 1
                print(f"  ✓ Found {len(bundle_results)}/{len(individual_games)} games from bundle")
                if game_info['downloaded_files']:
                    print(f"  ✓ Downloaded {len(game_info['downloaded_files'])} covers")
            else:
                print(f"  ✗ No games from bundle found")
                manual_search.append((serial, title))
        else:
            # Try searching by serial first
            game = fetcher.search_game_by_serial(serial)
            
            # If not found by serial, try by name
            if not game:
                clean_name = fetcher.clean_game_name(title)
                print(f"  Searching by name: {clean_name}")
                games_list = fetcher.search_game_by_name(clean_name)
                if games_list:
                    game = games_list[0]
            
            if game:
                game_id = game.get('id')
                game_title = game.get('game_title')
                print(f"  ✓ Found: {game_title} (ID: {game_id})")
                
                # Get full details including cover
                game_details = fetcher.get_game_details(game_id)
                
                if game_details:
                    game_info['found'] = True
                    game_info['game_id'] = game_details['id']
                    game_info['game_title'] = game_details['title']
                    game_info['cover_url'] = game_details['cover_url']
                    
                    if game_details['cover_url']:
                        # Download cover
                        safe_filename = f"{serial}_{game_details['id']}.jpg"
                        output_path = Path(cover_download_dir) / safe_filename
                        
                        print(f"  Downloading cover: {safe_filename}")
                        if fetcher.download_cover(game_details['cover_url'], output_path):
                            game_info['cover_downloaded'] = True
                            game_info['downloaded_file'] = str(output_path)
                            results['stats']['covers_downloaded'] += 1
                            print(f"  ✓ Cover saved")
                        else:
                            print(f"  ✗ Download failed")
                    else:
                        print(f"  ⚠ No cover URL found")
                else:
                    print(f"  ✗ Could not fetch details")
                    manual_search.append((serial, title))
            else:
                print(f"  ✗ Game not found")
                manual_search.append((serial, title))
        
        if game_info['found']:
            results['found'].append(game_info)
        else:
            results['not_found'].append(game_info)
        
        results['stats']['found_count'] = len(results['found'])
        results['stats']['not_found_count'] = len(results['not_found'])
        print()
        
        # Save progress every 50 games
        if idx % 50 == 0:
            fetcher.save_results(results, f"{output_json}.progress")
            print(f"  [Progress saved]")
    
    # Save final results
    fetcher.save_results(results, output_json)
    
    # Save manual search list
    if manual_search:
        with open(manual_file, 'w', encoding='utf-8') as f:
            f.write("# Games that need manual search on TheGamesDB website\n")
            f.write(f"# Total: {len(manual_search)}\n")
            f.write("# Format: SERIAL - Game Title\n\n")
            for serial, title in manual_search:
                f.write(f"{serial} - {title}\n")
        print(f"\nManual search list saved to {manual_file}")
    
    # Print summary
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Total games processed: {results['stats']['total']}")
    print(f"Found in database: {results['stats']['found_count']}")
    print(f"Not found: {results['stats']['not_found_count']}")
    print(f"Bundles processed: {results['stats']['bundles_processed']}")
    print(f"Covers downloaded: {results['stats']['covers_downloaded']}")
    
    # Print download directory info
    cover_dir = Path(cover_download_dir)
    if cover_dir.exists():
        cover_count = len(list(cover_dir.glob('*.jpg')))
        print(f"Total covers in {cover_download_dir}/: {cover_count}")
    
    # Print sample of found games
    if results['found']:
        print("\n" + "="*80)
        print("SAMPLE OF FOUND GAMES (First 5)")
        print("="*80)
        for game in results['found'][:5]:
            print(f"\n{game['serial']} - {game['original_title'][:60]}")
            if game.get('is_bundle'):
                for found_game in game.get('games_found', [])[:3]:
                    print(f"  → {found_game['title']} (ID: {found_game['game_id']})")
                    if found_game.get('downloaded_file'):
                        print(f"    📁 {Path(found_game['downloaded_file']).name}")
            else:
                print(f"  → {game.get('game_title', 'Unknown')} (ID: {game.get('game_id', 'N/A')})")
                if game.get('downloaded_file'):
                    print(f"    📁 {Path(game['downloaded_file']).name}")
    
    print("\n✅ Script completed successfully!")

if __name__ == "__main__":
    main()