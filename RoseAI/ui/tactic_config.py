"""Explicit two-phase tactics. Configuration is never reported as live detection."""
import json
import math
from pathlib import Path
import re

import career
import fm_role_weights
import tactic

DIRECTORY = Path(__file__).resolve().parents[2] / "tactics"
POSITIONS = set(tactic.ROLE)


def validate(data):
    if not isinstance(data, dict):
        raise ValueError("A tactic must be a JSON object.")
    ident, name = data.get("id", ""), data.get("name", "")
    if not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9_-]{1,60}", ident):
        raise ValueError("Tactic id must contain 1–60 lowercase letters, digits, underscores or hyphens.")
    if not isinstance(name, str) or not name.strip() or len(name) > 100:
        raise ValueError("A tactic needs a name of at most 100 characters.")
    role_share = data.get("role_fit_share", 0)
    if type(role_share) not in (int, float) or not 0 <= role_share <= 1:
        raise ValueError("role_fit_share must be a number between 0 and 1.")
    # Positive values from older presets opt in to the current full role policy.
    role_share = int(role_share > 0)
    ignore_familiarity = data.get("ignore_familiarity", False)
    source = data.get("role_weight_source")
    if source not in (None, fm_role_weights.SOURCE):
        raise ValueError("Unknown role weight source.")
    if type(ignore_familiarity) is not bool:
        raise ValueError("ignore_familiarity must be true or false.")
    slots = data.get("slots")
    if not isinstance(slots, list) or len(slots) != 11:
        raise ValueError("A tactic must have exactly eleven slots.")
    shape, ids = [], set()
    for slot in slots:
        if not isinstance(slot, dict):
            raise ValueError("Each slot must be an object.")
        sid = slot.get("id", "")
        if not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,16}", sid) or sid in ids:
            raise ValueError("Slot ids must be unique, short letters/numbers.")
        ids.add(sid)
        foot = slot.get("required_foot")
        if foot not in (None, "left", "right"):
            raise ValueError(f"{sid}: required_foot must be left or right.")
        preferred = slot.get("preferred_foot")
        if preferred not in (None, "left", "right"):
            raise ValueError(f"{sid}: preferred_foot must be left or right.")
        if foot and preferred:
            raise ValueError(f"{sid}: choose either required_foot or preferred_foot.")
        oop_min = slot.get("minimum_oop_familiarity")
        if oop_min is not None and (type(oop_min) is not int or not 1 <= oop_min <= 20):
            raise ValueError(f"{sid}: minimum_oop_familiarity must be a whole number from 1 to 20.")
        partner_min = slot.get("minimum_with_natural_partner")
        if partner_min is not None and (type(partner_min) is not int or not 1 <= partner_min <= 20):
            raise ValueError(f"{sid}: minimum_with_natural_partner must be a whole number from 1 to 20.")
        phases = []
        for phase in ("ip", "oop"):
            item = slot.get(phase, {})
            if (not isinstance(item, dict) or not isinstance(item.get("position"), str)
                    or item["position"] not in POSITIONS):
                raise ValueError(f"{sid}: invalid {phase} position.")
            role = item.get("role")
            if not isinstance(role, str) or not re.fullmatch(r"[A-Za-z0-9 /()-]{1,32}", role):
                raise ValueError(f"{sid}: supply a short {phase} role label.")
            for coordinate in ("x", "y"):
                v = item.get(coordinate)
                if type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 100:
                    raise ValueError(f"{sid}: {phase} {coordinate} must be between 0 and 100.")
            phases.append(item)
        ip, op = phases
        if (ip["position"] == "GK") != (op["position"] == "GK"):
            raise ValueError("The goalkeeper must stay in goal in both phases.")
        restrictions = (foot, oop_min) if oop_min is not None else (foot,) if foot else ()
        if partner_min is not None:
            restrictions = (foot, oop_min or 0, partner_min)
        if role_share or preferred:
            restrictions = (foot, oop_min or 0, partner_min, role_share)
        if preferred:
            restrictions += (preferred,)
        if ignore_familiarity or source:
            restrictions = (foot, oop_min or 0, partner_min, role_share, preferred, ignore_familiarity, source)
        shape.append((sid, ip["role"], op["role"], [ip["position"]],
                      tactic.ROLE[ip["position"]], ip["x"], ip["y"],
                      op["x"], op["y"], [op["position"]]) + restrictions)
    if sum(s[3] == ["GK"] for s in shape) != 1:
        raise ValueError("Exactly one goalkeeper is required.")
    applies = data.get("applies_to", {})
    if (not isinstance(applies, dict) or applies.get("game") not in ("FM26", "FM27")
            or type(applies.get("club_uid")) is not int or applies["club_uid"] <= 0):
        raise ValueError("applies_to needs a game (FM26 or FM27) and positive club_uid.")
    return shape


def load_for(rose, team):
    """Only offer presets explicitly scoped to this game and club."""
    club = rose.u64(team + 48)
    raw = rose.read_at(club + 12, 4) if club else b""
    uid = int.from_bytes(raw, "little") if len(raw) == 4 else None
    game = "FM27" if rose.build and rose.build.name.startswith("FM27") else "FM26"
    presets, errors = [], []
    for path in sorted(DIRECTORY.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            shape = validate(data)
            if data["applies_to"] == {"game": game, "club_uid": uid}:
                presets.append({"index": "config:" + data["id"], "name": data["name"],
                                "shape": shape, "document": data, "configured": True,
                                "usable": True, "count": 11, "keepers": 1, "addr": None})
        except (ValueError, OSError) as exc:
            errors.append(f"{path.name}: {exc}")
    presets.sort(key=lambda preset: preset["index"] != career.DEFAULT_TACTIC)
    return presets, errors


def save(data):
    validate(data)
    DIRECTORY.mkdir(exist_ok=True)
    path = DIRECTORY / (data["id"] + ".json")
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
