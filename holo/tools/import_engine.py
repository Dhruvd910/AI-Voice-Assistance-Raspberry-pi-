"""Write holo/catalog entries for the 3D engine's anatomy GLBs.

    .venv/bin/python -m holo.tools.import_engine

The engine's manifest is the source of truth for part names, descriptions,
colours and licence; this copies them and CHECKS every mesh name against the
node names really inside the GLB. A part whose mesh is missing is dropped and
reported -- the catalogue never names a mesh the file does not have.
Guided tours and the Hindi titles are added here, by hand, below.
"""

import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOLO = os.path.dirname(HERE)
ASSETS = os.path.join(os.path.dirname(HOLO), "3d_education_engine", "assets")

ENTRIES = {
    # model_id: (engine folder, glb, topic_id, title_hi, outer parts, guided tour, extra aliases)
    "heart_bp3d_v1": ("biology/heart", "runtime/heart_low.glb", "human_heart", "मानव हृदय",
                      ["right_atrium", "left_atrium", "right_ventricle", "left_ventricle"],
                      [("whole", "This is a real human heart, measured from a body. Let's follow the blood through it."),
                       ("superior_vena_cava", "Blood from the body comes back through the big veins into..."),
                       ("right_atrium", "...the right atrium, the first room."),
                       ("tricuspid_valve", "It passes the tricuspid valve, a one-way door."),
                       ("right_ventricle", "The right ventricle pumps it out to the lungs..."),
                       ("pulmonary_artery", "...through the pulmonary artery."),
                       ("pulmonary_veins", "Fresh blood full of oxygen comes back through the pulmonary veins..."),
                       ("left_atrium", "...into the left atrium."),
                       ("mitral_valve", "Through the mitral valve..."),
                       ("left_ventricle", "...to the left ventricle, the strongest chamber. Its wall is the thickest."),
                       ("aorta", "It pumps blood into the aorta, out to the whole body. That is double circulation!")],
                      ["circulatory system", "double circulation", "heart chambers", "हृदय", "दिल"]),
    "brain_bp3d_v1": ("biology/brain", "runtime/brain_low.glb", "human_brain", "मानव मस्तिष्क",
                      ["frontal_lobe", "parietal_lobe", "occipital_lobe", "temporal_lobe"],
                      [("whole", "This is a real human brain model. Let's visit its main parts."),
                       ("frontal_lobe", "The frontal lobe, at the front."),
                       ("parietal_lobe", "The parietal lobe, at the top."),
                       ("occipital_lobe", "The occipital lobe, at the back."),
                       ("temporal_lobe", "The temporal lobe, at the side."),
                       ("cerebellum", "The cerebellum, at the bottom back."),
                       ("medulla", "And the brainstem, joining the brain to the spinal cord.")],
                      ["nervous system", "parts of brain", "मस्तिष्क", "दिमाग"]),
    "skeleton_bp3d_v1": ("biology/skeleton", "runtime/skeleton_low.glb", "human_skeleton", "मानव कंकाल",
                         [],
                         [("whole", "This is the human skeleton, from a real body scan. Let's look at its main parts."),
                          ("cranium", "The skull protects the brain."),
                          ("thoracic_vertebrae", "The backbone is a column of small bones called vertebrae."),
                          ("ribs", "The ribs make a cage around the heart and lungs."),
                          ("humerus", "The arm: humerus in the upper arm..."),
                          ("femur", "...and the femur, the longest bone in the body, in the thigh.")],
                         ["skeletal system", "bones", "कंकाल", "हड्डियाँ"]),
    "respiratory_bp3d_v1": ("biology/respiratory_system", "runtime/respiratory_system_low.glb", "respiratory_system",
                            "श्वसन तंत्र",
                            ["right_upper_lobe", "right_middle_lobe", "right_lower_lobe", "left_upper_lobe", "left_lower_lobe"],
                            [("whole", "These are real human lungs and airways. Let's follow a breath of air."),
                             ("trachea", "Air goes down the windpipe, the trachea."),
                             ("bronchi", "It splits into two bronchi, one for each lung."),
                             ("right_upper_lobe", "The right lung has three lobes..."),
                             ("left_upper_lobe", "...and the left lung has two, leaving room for the heart."),
                             ("diaphragm", "The diaphragm pulls down to breathe in, and relaxes to breathe out.")],
                            []),
    "digestive_bp3d_v1": ("biology/digestive_system", "runtime/digestive_system_low.glb", "digestive_system",
                          "पाचन तंत्र", ["liver"],
                          [("whole", "This is the human digestive system. Let's follow your food."),
                           ("esophagus", "Food goes down the food pipe..."),
                           ("stomach", "...into the stomach, where acid and churning break it up."),
                           ("liver", "The liver makes bile, which the gall bladder stores, to digest fats."),
                           ("pancreas", "The pancreas adds more digestive juice."),
                           ("jejunum", "In the small intestine, digested food is absorbed into the blood."),
                           ("colon", "The large intestine takes back water."),
                           ("rectum", "What is left is stored in the rectum until it leaves the body.")],
                          []),
    "urinary_bp3d_v1": ("biology/urinary_system", "runtime/urinary_system_low.glb", "excretory_system",
                        "उत्सर्जन तंत्र", [],
                        [("whole", "This is the excretory system, which cleans your blood."),
                         ("aorta", "Blood comes to the kidneys through big arteries..."),
                         ("right_kidney", "...and the kidneys filter out waste and extra water as urine."),
                         ("ureters", "Urine flows down the ureters..."),
                         ("bladder", "...and is stored in the bladder..."),
                         ("urethra", "...until it leaves through the urethra.")],
                        ["kidney", "kidneys", "how do kidneys work", "गुर्दा", "गुर्दे", "किडनी"]),
    "eye_bp3d_v1": ("biology/eye", "runtime/eye_low.glb", "human_eye", "मानव नेत्र", ["sclera", "cornea"],
                    [("whole", "This is a real human eye. Let's follow the light in."),
                     ("cornea", "Light passes through the clear cornea, which bends it."),
                     ("iris", "The iris controls how much light gets in through the pupil."),
                     ("lens", "The lens fine-tunes the focus..."),
                     ("vitreous_body", "...through the clear jelly, onto the back of the eye, where the retina sends "
                      "signals to the brain.")],
                    []),
}


# Everyday words for parts, beyond the engine's own aliases: what a child says
# ("focus on the head") rather than the anatomical name.
EXTRA_PART_ALIASES = {
    "skeleton_bp3d_v1": {"cranium": ["skull", "head", "face", "sir", "सिर"], "ribs": ["ribcage", "rib cage"],
                         
                         "femur": ["leg bone", "upper leg"], "hand_phalanges": ["hand", "hands"],
                         "foot_phalanges": ["foot", "feet"], "patella": ["knee"], "hip_bone": ["pelvis"]},
    "heart_bp3d_v1": {"left_ventricle": ["left side pump"], "aorta": ["main artery"]},
    "brain_bp3d_v1": {"cerebellum": ["little brain", "back of the brain"], "frontal_lobe": ["front of the brain", "forehead part"],
                      "medulla": ["brain stem", "brainstem"]},
    "respiratory_bp3d_v1": {"trachea": ["throat tube"], "right_upper_lobe": ["right lung"], "left_upper_lobe": ["left lung"]},
    "digestive_bp3d_v1": {"stomach": ["tummy", "pet"], "jejunum": ["small intestine", "छोटी आंत"]},
    "eye_bp3d_v1": {"iris": ["pupil", "coloured part", "colored part"], "sclera": ["white part"]},
}


EXTRA_GROUP_ALIASES = {
    "skeleton_bp3d_v1": {"vertebral_column": ["spine", "backbone", "back bone", "reedh ki haddi", "रीढ़ की हड्डी"]},
}


def glb_node_names(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"glTF":
        raise ValueError(f"{path} is not a GLB")
    n = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + n])
    return {node.get("name") for node in j.get("nodes", []) if node.get("name")}


def build(model_id, spec):
    folder, glb, topic_id, title_hi, outer, tour, extra_aliases = spec
    with open(os.path.join(ASSETS, folder, "metadata", "manifest.json"), encoding="utf-8") as f:
        eng = json.load(f)
    glb_rel = os.path.join(folder, glb)
    names = glb_node_names(os.path.join(ASSETS, glb_rel))
    comps, dropped = [], []
    parts = eng.get("parts") or {}
    single = len(parts) <= 1
    for pid, p in parts.items():
        if single:
            break       # one mesh: shown whole, never as "selectable parts"
        if pid not in names or not p.get("available", True):
            dropped.append(pid)
            continue
        comps.append({"id": pid, "label": p["name"], "mesh_names": [pid],
                      "description": p.get("description", ""),
                      "aliases": p.get("aliases", []) + EXTRA_PART_ALIASES.get(model_id, {}).get(pid, []), "color": p.get("color", ""),
                      "outer": pid in outer,
                      "major": pid in (eng.get("default_labels") or outer or list(parts)[:8])})
    ids = {c["id"] for c in comps}
    src = eng["source"]
    manifest = {
        "schema": 1, "model_id": model_id, "topic_id": topic_id,
        "title": eng["name"], "title_hi": title_hi,
        "subject": "biology", "topic": (eng.get("educational") or {}).get("topics", [""])[0],
        "aliases": sorted(set(a.lower() for a in eng.get("aliases", []) + extra_aliases)),
        "visualization_type": "interactive_3d",
        "fidelity_note": (eng.get("educational") or {}).get("disclaimer", "")
        + ("" if comps else " This model is one solid piece: its inner parts cannot be selected."),
        "asset": {"kind": "bundled", "format": "glb", "path": glb_rel, "draco": False},
        "license": {"id": src.get("license"), "url": src.get("license_url"),
                    "attribution": src.get("attribution"), "source": src.get("provider"),
                    "source_url": src.get("url")},
        "reference": f"BodyParts3D {src.get('source_id', '')}; FMA (Foundational Model of Anatomy) concepts",
        "components": comps,
        "groups": {g: [m for m in members if m in ids] for g, members in (eng.get("groups") or {}).items()
                   if any(m in ids for m in members)},
        "group_aliases": {g: list(dict.fromkeys(names + EXTRA_GROUP_ALIASES.get(model_id, {}).get(g, [])))
                          for g, names in (eng.get("group_aliases") or {}).items()},
        "guided": [{"component_id": cid, "say": say} for cid, say in tour if cid == "whole" or cid in ids],
        "cutaway": {"type": "transparent_outer"} if outer and comps else {},
        "explode": bool(comps),
        # BodyParts3D is Z-up; the engine records which face looks at the viewer.
        "view": {"up": (eng.get("view") or {}).get("up", "y"),
                 "from": "side" if (eng.get("view") or {}).get("front") in ("+x", "x") else "three_quarter"},
        "verification": {"status": "verified", "checked_on": "2026-10-15",
                         "mesh_names_checked": "yes" if comps else "single mesh",
                         "dropped_parts": ", ".join(dropped) or "none"},
    }
    return manifest, dropped


def main():
    out_dir = os.path.join(HOLO, "catalog")
    os.makedirs(out_dir, exist_ok=True)
    for mid, spec in ENTRIES.items():
        manifest, dropped = build(mid, spec)
        with open(os.path.join(out_dir, mid + ".json"), "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=1, ensure_ascii=False)
        print(f"{mid}: {len(manifest['components'])} components"
              + (f", dropped {dropped}" if dropped else ""))


if __name__ == "__main__":
    sys.exit(main())
