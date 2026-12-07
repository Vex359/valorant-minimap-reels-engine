"""
Fetch and cache official community Valorant-API agent head icons, ability icons,
and reference map metadata locally with full provenance manifests.
"""
import json
import os
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTS_DIR = os.path.join(ROOT, "public", "assets", "agents")
ABILITIES_DIR = os.path.join(ROOT, "public", "assets", "abilities")
MAPS_REF_DIR = os.path.join(ROOT, "public", "assets", "maps", "icebox", "live-reference")

os.makedirs(AGENTS_DIR, exist_ok=True)
os.makedirs(ABILITIES_DIR, exist_ok=True)
os.makedirs(MAPS_REF_DIR, exist_ok=True)

TARGET_AGENTS = {
    "jett", "viper", "skye", "killjoy", "harbor",
    "sova", "sage", "raze", "omen", "kayo",
    "fade", "breach", "brimstone", "astra", "cypher",
}


def download(url: str, dest: str) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "ValorantMinimapReelsEngine/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        with open(dest, "wb") as f:
            f.write(resp.read())


def slugify(name: str) -> str:
    return (
        name.lower()
        .replace("/", "")
        .replace("'", "")
        .replace("-", "_")
        .replace(" ", "_")
        .strip("_")
    )


def main() -> None:
    now = datetime.now(timezone.utc).isoformat()
    print("Fetching /v1/agents from valorant-api.com ...")
    req = urllib.request.Request(
        "https://valorant-api.com/v1/agents?isPlayableCharacter=true",
        headers={"User-Agent": "ValorantMinimapReelsEngine/1.0"},
    )
    agents_data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8"))["data"]

    agent_manifest = {"retrievedAt": now, "source": "https://valorant-api.com/v1/agents", "agents": {}}
    ability_manifest = {"retrievedAt": now, "source": "https://valorant-api.com/v1/agents", "abilities": {}}

    for ag in agents_data:
        key = slugify(ag["displayName"])
        if key not in TARGET_AGENTS:
            continue
        icon_url = ag.get("displayIconSmall") or ag.get("displayIcon")
        if icon_url:
            dest = os.path.join(AGENTS_DIR, f"{key}.png")
            download(icon_url, dest)
            agent_manifest["agents"][key] = {
                "uuid": ag["uuid"],
                "displayName": ag["displayName"],
                "sourceUrl": icon_url,
                "localPath": f"assets/agents/{key}.png",
            }
        for ab in ag.get("abilities") or []:
            ab_icon = ab.get("displayIcon")
            ab_name = ab.get("displayName")
            if ab_icon and ab_name:
                ab_key = f"{key}_{slugify(ab_name)}"
                ab_dest = os.path.join(ABILITIES_DIR, f"{ab_key}.png")
                download(ab_icon, ab_dest)
                ability_manifest["abilities"][ab_key] = {
                    "agent": key,
                    "slot": ab.get("slot"),
                    "displayName": ab_name,
                    "sourceUrl": ab_icon,
                    "localPath": f"assets/abilities/{ab_key}.png",
                }

    with open(os.path.join(AGENTS_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(agent_manifest, f, indent=2)
    with open(os.path.join(ABILITIES_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(ability_manifest, f, indent=2)

    print(f"Cached {len(agent_manifest['agents'])} agents and {len(ability_manifest['abilities'])} abilities.")

    print("Fetching /v1/maps Icebox live metadata for patch comparison ...")
    mreq = urllib.request.Request(
        "https://valorant-api.com/v1/maps/e2ad5c54-4114-a870-9641-8ea21279579a",
        headers={"User-Agent": "ValorantMinimapReelsEngine/1.0"},
    )
    icebox = json.loads(urllib.request.urlopen(mreq, timeout=20).read().decode("utf-8"))["data"]
    if icebox.get("displayIcon"):
        download(icebox["displayIcon"], os.path.join(MAPS_REF_DIR, "displayicon-live.png"))
    with open(os.path.join(MAPS_REF_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(
            {
                "retrievedAt": now,
                "uuid": icebox["uuid"],
                "displayName": icebox["displayName"],
                "sourceUrl": icebox.get("displayIcon"),
                "note": "Post-Patch 8.0 live Icebox layout kept strictly for renderer comparison; historical LOCK//IN reels use maps/icebox/6.02/.",
                "callouts": icebox.get("callouts"),
            },
            f,
            indent=2,
        )
    print("Saved Icebox live reference metadata.")


if __name__ == "__main__":
    main()
