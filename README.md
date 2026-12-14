# Jellyfin Watched Episode Cleanup Script

This script helps you automatically delete watched TV episodes from a specific Jellyfin library that are older than a specified number of days, or all watched episodes if desired.

## License
This project is licensed under the GNU General Public License v3.0 (GPLv3). See the LICENSE file for details.

---

# GPLv3 License Notice

Copyright (C) 2026 Kenneth

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.

---

## Features
- Targets a single library (by name or ID)
- Deletes only watched TV episodes
- Only deletes episodes watched more than X days ago, or all watched episodes with `--days 0`
- Supports dry-run mode (shows what would be deleted)
- Supports matching by path substring for advanced setups (e.g., symlinked or remote folders)

## Requirements
- Python 3.x
- `requests` library (`pip install requests`)
- A Jellyfin API key with sufficient permissions

## Usage

```
python3 jellyfin_cleanup.py --url <JELLYFIN_URL> --apikey <API_KEY> --days <DAYS_OLD> --library <LIBRARY_NAME_OR_ID> [--dry-run] [--match-substring <SUBSTRING>]
```

### Arguments
- `--url`      : Jellyfin server URL (e.g., http://localhost:8096)
- `--apikey`   : Jellyfin API key
- `--days`     : Number of days after which watched episodes are deleted (use `0` to match all watched)
- `--library`  : Name or ID of the target library (case-insensitive)
- `--dry-run`  : Only print what would be deleted, do not actually delete
- `--match-substring` : (Optional) Only match episodes whose file path contains this substring (useful for symlinked or remote folders)

### Example
Delete watched episodes older than 14 days from the "TV Shows" library:

```
python3 jellyfin_cleanup.py --url http://localhost:8096 --apikey ABCDEFG123456 --days 14 --library "TV Shows"
```

Preview what would be deleted (dry run):

```
python3 jellyfin_cleanup.py --url http://localhost:8096 --apikey ABCDEFG123456 --days 14 --library "TV Shows" --dry-run
```

Delete all watched episodes in a symlinked folder:

```
python3 jellyfin_cleanup.py --url http://localhost:8096 --apikey ABCDEFG123456 --days 0 --library "NewTV" --match-substring "/media/drobo/TV/" --dry-run
```

## Notes
- The script checks all users in the Jellyfin instance.
- Only watched episodes in the specified library (or matching the substring) are considered.
- With `--days 0`, all watched episodes (PlayCount > 0 or Played: true) are matched, regardless of date.
- Use with caution: Deletions are permanent unless using `--dry-run`.
- For symlinked or remote folders, the Jellyfin server user must have write/delete permissions on the actual files. Add the Jellyfin user to the group that owns the files and ensure group write permissions.

to add?
- add a list? so can do multiple libs
- buffer ep deletion, so e.g. keep 1 ep from last watched instead of deleting last ep immediately
- add a x gb will be reclaimed log?