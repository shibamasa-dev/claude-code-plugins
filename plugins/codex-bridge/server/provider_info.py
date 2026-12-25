"""Match connector IDs to authors from installed Codex remote packages."""
import json
import os
from pathlib import Path


def read_object(path, package):
    # Do not follow package links outside the versioned plugin.
    if path.is_symlink() or path.resolve().parent not in (package, package / ".codex-plugin"):
        raise ValueError("Unexpected package path")
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError("Invalid manifest")
    return obj


def remote_authors():
    home = Path(os.environ.get("CODEX_HOME", Path.home()/".codex"))
    root = (home / "plugins/cache/openai-curated-remote").resolve()
    authors = {}
    for path in root.glob("*/*/.app.json"):
        package = path.parent
        plugin = package.parent
        try:
            if package.is_symlink() or plugin.is_symlink():
                continue
            marker = read_object(plugin / ".codex-remote-plugin-install.json", plugin)
            if not marker.get("remote_plugin_id"):
                continue
            manifest = read_object(package / ".codex-plugin/plugin.json", package)
            if manifest["name"] != plugin.name or manifest["version"] != package.name:
                continue
            author = manifest["author"]["name"]
            apps = read_object(path, package)["apps"]
            if not isinstance(author, str) or not isinstance(apps, dict):
                continue
            for item in apps.values():
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    authors.setdefault(item["id"], set()).add(author)
        except (KeyError, ValueError, OSError, TypeError, RuntimeError):
            continue
    return {key:next(iter(values)) for key,values in authors.items() if len(values)==1}
