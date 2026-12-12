#!/usr/bin/env python3
"""
jellyfin_cleanup.py

Deletes watched TV episodes from a Jellyfin library that are older than X days since being watched.

Usage:
    python3 jellyfin_cleanup.py --url <JELLYFIN_URL> --apikey <API_KEY> --days <DAYS_OLD> [--dry-run]

Arguments:
    --url      Jellyfin server URL (e.g., http://localhost:8096)
    --apikey   Jellyfin API key
    --days     Number of days after which watched episodes are deleted
    --dry-run  Only print what would be deleted, do not actually delete

Requires: requests
"""
import argparse
import requests
import os
from datetime import datetime, timedelta, timezone


def auth_headers(api_key):
    return {"Authorization": f'MediaBrowser Token="{api_key}"'}


def get_users(jellyfin_url, api_key):
    resp = requests.get(f"{jellyfin_url}/Users", headers=auth_headers(api_key))
    resp.raise_for_status()
    return resp.json()


def get_libraries(jellyfin_url, api_key):
    # Try the most common endpoint first
    url1 = f"{jellyfin_url}/Library/MediaFolders"
    url2 = f"{jellyfin_url}/Library/SelectableMediaFolders"
    headers = auth_headers(api_key)
    errors = []
    for url in [url1, url2]:
        resp = requests.get(url, headers=headers)
        if resp.status_code == 200:
            data = resp.json()
            # /Library/MediaFolders returns {"Items": [...]}, /SelectableMediaFolders may return a list
            if isinstance(data, dict) and "Items" in data:
                return data["Items"]
            return data
        errors.append(f"{url} ({resp.status_code})")
    raise Exception(f"Could not retrieve libraries. Tried: {', '.join(errors)}")


def get_watched_episodes(jellyfin_url, api_key, user_id):
    params = {
        "IncludeItemTypes": "Episode",
        "IsPlayed": "true",
        "Recursive": "true",
        "Fields": "Path,DatePlayed,SeriesName,SeasonName,Name,ParentId,AncestorIds"
    }
    resp = requests.get(f"{jellyfin_url}/Users/{user_id}/Items", params=params, headers=auth_headers(api_key))
    resp.raise_for_status()
    return resp.json().get("Items", [])


def delete_episode(jellyfin_url, api_key, item_id):
    resp = requests.delete(f"{jellyfin_url}/Items/{item_id}", headers=auth_headers(api_key))
    resp.raise_for_status()
    return resp.status_code == 204


def main():
    parser = argparse.ArgumentParser(description="Delete watched Jellyfin TV episodes older than X days.")
    parser.add_argument("--url", required=True, help="Jellyfin server URL")
    parser.add_argument("--apikey", required=True, help="Jellyfin API key")
    parser.add_argument("--days", type=int, required=True, help="Days after which to delete watched episodes")
    parser.add_argument("--library", required=True, help="Name or ID of the target library (collection)")
    parser.add_argument("--dry-run", action="store_true", help="Only print what would be deleted")
    parser.add_argument("--match-substring", help="Substring to match in episode path (fallback for library issues)")
    parser.add_argument("--buffer", help="Number of episodes to keep from last to delete")
    args = parser.parse_args()

    # Find the library ID and path
    libraries = get_libraries(args.url, args.apikey)
    library_id = None
    library_path = None
    for lib in libraries:
        if args.library.lower() == lib.get("Name", "").lower() or args.library == lib.get("Id"):
            library_id = lib["Id"]
            # Try to get the path (Jellyfin: "Path" or "Locations")
            library_path = lib.get("Path")
            if not library_path:
                # Some Jellyfin versions use "Locations" as a list
                locs = lib.get("Locations")
                if isinstance(locs, list) and locs:
                    library_path = locs[0]
            break
    if not library_id or not library_path:
        print(f"Library '{args.library}' not found or has no path. Available libraries:")
        for lib in libraries:
            name = lib.get('Name')
            lid = lib.get('Id')
            path = lib.get('Path') or (lib.get('Locations')[0] if isinstance(lib.get('Locations'), list) and lib.get('Locations') else None)
            print(f"  {name} (ID: {lid}) Path: {path}")
        return

    if args.days == 0:
        cutoff = None  # Match all watched episodes
    else:
        cutoff = datetime.now(timezone.utc) - timedelta(days=args.days)
    # Fetch all series/parent IDs in the selected library
    def get_library_item_ids(jellyfin_url, api_key, library_id):
        # Recursively fetch all Series, Season, and Episode IDs in the library
        ids = set()
        params = {
            "ParentId": library_id,
            "Recursive": "true",
            "IncludeItemTypes": "Series,Season,Episode",
            "Fields": "Id"
        }
        resp = requests.get(f"{jellyfin_url}/Items", params=params, headers=auth_headers(api_key))
        resp.raise_for_status()
        for item in resp.json().get("Items", []):
            if "Id" in item:
                ids.add(item["Id"])
        return ids

    library_item_ids = get_library_item_ids(args.url, args.apikey, library_id)
    print(f"[DEBUG] Library ID: {library_id}")
    print(f"[DEBUG] Library item IDs: {list(library_item_ids)[:10]} ... total {len(library_item_ids)} IDs")

    users = get_users(args.url, args.apikey)
    for user in users:
        user_id = user["Id"]
        print(f"Checking watched episodes for user: {user['Name']}")
        episodes = get_watched_episodes(args.url, args.apikey, user_id)
        matched = 0
        for ep in episodes:
            ep_path = ep.get("Path")
            parent_id = ep.get("ParentId")
            series_id = ep.get("SeriesId")
            print(f"  [DEBUG] Library path: {library_path}")
            print(f"  [DEBUG] Episode path: {ep_path}")
            print(f"  [DEBUG] ParentId: {parent_id}")
            print(f"  [DEBUG] SeriesId: {series_id}")
            print(f"  [DEBUG] LibraryId: {library_id}")
            # Fallback: match by substring in path if provided
            if args.match_substring:
                if not ep_path or args.match_substring not in ep_path:
                    print(f"  [DEBUG] Skipped: Path does not contain substring '{args.match_substring}'.")
                    continue
            else:
                # Also match if ParentId or SeriesId matches the library_id directly or in library_item_ids
                if not (
                    parent_id in library_item_ids or
                    series_id in library_item_ids or
                    parent_id == library_id or
                    series_id == library_id
                ):
                    print("  [DEBUG] Skipped: ParentId/SeriesId not in library or not matching library_id.")
                    continue
            # Use DatePlayed, or fallback to UserData.LastPlayedDate
            date_played = ep.get("DatePlayed")
            if not date_played:
                user_data = ep.get("UserData", {})
                date_played = user_data.get("LastPlayedDate")
            # If --days 0, match all watched episodes (PlayCount > 0 or Played: true)
            user_data = ep.get("UserData", {})
            played = user_data.get("Played")
            play_count = user_data.get("PlayCount", 0)
            if cutoff is None:
                if played or play_count > 0:
                    matched += 1
                    path = ep_path
                    desc = f"{ep.get('SeriesName', '?')} - {ep.get('SeasonName', '?')} - {ep.get('Name', '?')}"
                    print(f"Would delete: {desc}\n  Path: {path}")
                    if not args.dry_run:
                        try:
                            delete_episode(args.url, args.apikey, ep["Id"])
                            print("  Deleted.")
                        except Exception as e:
                            print(f"  Failed to delete: {e}")
                continue
            if not date_played:
                continue
            # DatePlayed is in ISO format
            dt_played = datetime.strptime(date_played[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
            if dt_played < cutoff:
                matched += 1
                path = ep_path
                desc = f"{ep.get('SeriesName', '?')} - {ep.get('SeasonName', '?')} - {ep.get('Name', '?')}"
                print(f"Would delete: {desc}\n  Path: {path}\n  Watched: {dt_played}")
                if not args.dry_run:
                    try:
                        delete_episode(args.url, args.apikey, ep["Id"])
                        print("  Deleted.")
                    except Exception as e:
                        print(f"  Failed to delete: {e}")
        if args.dry_run and matched == 0:
            print("  No watched episodes matched criteria for deletion.")

if __name__ == "__main__":
    main()
