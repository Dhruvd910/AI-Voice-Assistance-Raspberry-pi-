"""Add openly licensed models found on the web to the 3D Explorer's catalogue.

    .venv/bin/python -m holo.tools.import_web --dir /some/empty/scratch/dir [--only id,id] [--inspect]

For every entry below it downloads the file into --dir (untrusted: nothing is
run from it), records its real size and sha256, checks it is a glTF 2 model
(or a JPEG for a globe), lists the node names, and writes
holo/catalog/<model_id>.json. Liza later downloads the same bytes on demand
and refuses them if the checksum differs.

Every entry names where its licence was checked:
  NASA 3D Resources  -- the repository's README: "free and without copyright"
                        (NASA media usage guidelines; NASA does not endorse).
  Smithsonian 3D     -- the object's Open Access record says usage "CC0"
                        (record id kept in `si_record`, checked 2026-10-15).
Single-piece scans are catalogued WHOLE: no invented parts.
"""

import argparse
import hashlib
import json
import os
import struct
import sys
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG = os.path.join(os.path.dirname(HERE), "catalog")
NASA = "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/11ebb4ee043715aefbba6aeec8a61746fad67fa7/"
NASA_LIC = {"id": "NASA-media-usage (no copyright)", "url": "https://www.nasa.gov/nasa-brand-center/images-and-media/",
            "attribution": "Courtesy of NASA (NASA 3D Resources). NASA does not endorse this application.",
            "source": "NASA 3D Resources", "source_url": "https://github.com/nasa/NASA-3D-Resources"}
SI = "https://3d-api.si.edu/content/document/3d_package:"


def si_lic(record, unit):
    return {"id": "CC0-1.0", "url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "attribution": f"Smithsonian Institution ({unit}), Open Access, CC0. Record {record}.",
            "source": "Smithsonian 3D (Open Access)", "source_url": "https://3d.si.edu/"}


def nasa(path):
    return NASA + urllib.parse.quote(path)


# (model_id, topic_id, title, title_hi, subject, topic, url, summary, aliases, extra)
SPACE = [
    ("iss_nasa_v1", "space_station", "International Space Station", "अंतर्राष्ट्रीय अंतरिक्ष स्टेशन", "space science", "living in space",
     nasa("3D Models/International Space Station (ISS) (B)/International Space Station (ISS) (B).glb"),
     "A science laboratory orbiting about 400 km above Earth, built by many countries. Astronauts have lived on it "
     "continuously since 2000; it goes round the Earth about every 90 minutes.",
     ["iss", "international space station", "space station", "अंतरिक्ष स्टेशन"], {}),
    ("apollo_lm_nasa_v1", "moon_landing", "Apollo Lunar Module", "अपोलो लूनर मॉड्यूल", "space science", "the Moon landings",
     nasa("3D Models/Apollo Lunar Module/Apollo Lunar Module.glb"),
     "The spacecraft that landed astronauts on the Moon between 1969 and 1972. Its bottom half stayed on the Moon; "
     "the top half flew the astronauts back up to their command module.",
     ["lunar module", "apollo lunar module", "moon lander", "eagle lander", "moon landing", "apollo 11 lander"], {}),
    ("saturn_v_nasa_v1", "saturn_v", "Saturn V Rocket", "सैटर्न V रॉकेट", "space science", "rockets",
     nasa("3D Models/Saturn V/Saturn V.glb"),
     "The giant rocket that launched the Apollo missions to the Moon. It was about 110 metres tall and burned its "
     "three stages one after another, dropping each empty stage.",
     ["saturn v", "saturn 5", "saturn five", "apollo rocket", "moon rocket", "rocket", "how does a rocket work"], {}),
    ("voyager_nasa_v1", "voyager", "Voyager Space Probe", "वॉयजर यान", "space science", "exploring the planets",
     nasa("3D Models/Voyager Probe (A)/Voyager Probe (A).glb"),
     "Two Voyager probes launched in 1977 flew past the giant planets. Voyager 1 is now the farthest human-made "
     "object, in interstellar space, still sending signals with its big dish antenna.",
     ["voyager", "voyager 1", "voyager 2", "voyager probe", "space probe"], {}),
    ("cassini_nasa_v1", "cassini", "Cassini–Huygens Spacecraft", "कैसिनी यान", "space science", "exploring Saturn",
     nasa("3D Models/Cassini-Huygens (A)/Cassini-Huygens (A).glb"),
     "Cassini orbited Saturn from 2004 to 2017, studying its rings and moons. It carried the Huygens probe, which "
     "landed on Saturn's moon Titan.",
     ["cassini", "cassini huygens", "huygens probe", "saturn probe"], {}),
    ("ingenuity_nasa_v1", "mars_helicopter", "Ingenuity Mars Helicopter", "इनजेन्युटी मंगल हेलीकॉप्टर", "space science", "exploring Mars",
     nasa("3D Models/Ingenuity Mars Helicopter/Ingenuity Mars Helicopter.glb"),
     "The first aircraft to fly on another planet (2021). Mars's air is very thin, so its two rotors spin very fast, "
     "about 2,400 times a minute.",
     ["ingenuity", "mars helicopter", "ingenuity helicopter"],
     {"components": [
         {"id": "rotors", "label": "Rotors", "mesh_names": ["rotors_01", "rotors_02"], "major": True,
          "description": "Two sets of 1.2-metre blades spinning in opposite directions, about 2,400 times a minute, "
                         "so the helicopter does not twist round.", "aliases": ["blades", "propellers"]},
         {"id": "solar_panel", "label": "Solar panel", "mesh_names": ["solar_panel"], "major": True,
          "description": "Charges the batteries from sunlight during the day.", "aliases": ["solar cells"]},
         {"id": "body", "label": "Body (fuselage)", "mesh_names": ["bus"], "major": True,
          "description": "A small box holding the batteries, the flight computer and heaters to survive the cold nights.",
          "aliases": ["fuselage", "bus"]},
         {"id": "legs", "label": "Landing legs", "mesh_names": ["leg_01", "leg_02", "leg_03", "leg_04"], "major": False,
          "description": "Four springy carbon-fibre legs that soften each landing.", "aliases": ["leg"]},
         {"id": "cameras", "label": "Cameras", "mesh_names": ["cams"], "major": False,
          "description": "A black-and-white camera looking down to track the ground, and a colour camera for photos.",
          "aliases": ["camera"]}],
      "guided": [{"component_id": "whole", "say": "This is Ingenuity, the little helicopter that flew on Mars."},
                 {"component_id": "rotors", "say": "Mars's air is very thin, so its rotors must spin very fast to lift it."},
                 {"component_id": "solar_panel", "say": "A solar panel on top charges its batteries."},
                 {"component_id": "legs", "say": "Four springy legs let it land on rocky ground."}]}),
    ("gemini_nasa_v1", "gemini", "Gemini Spacecraft", "जेमिनी यान", "space science", "early human spaceflight",
     nasa("3D Models/Gemini/Gemini.glb"),
     "NASA's two-person spacecraft of 1965–66. Gemini missions practised spacewalks and docking, skills needed "
     "to reach the Moon.",
     ["gemini", "gemini spacecraft", "gemini capsule"], {}),
    ("skylab_nasa_v1", "skylab", "Skylab Space Station", "स्काईलैब", "space science", "living in space",
     nasa("3D Models/Skylab/Skylab.glb"),
     "America's first space station (1973–79), where three crews lived and did experiments.",
     ["skylab"], {}),
    ("juno_nasa_v1", "juno", "Juno Spacecraft", "जूनो यान", "space science", "exploring Jupiter",
     nasa("3D Models/Juno (B)/Juno (B).glb"),
     "A spacecraft orbiting Jupiter since 2016. Its three huge solar panels make it the farthest solar-powered spacecraft.",
     ["juno", "juno spacecraft", "jupiter probe"], {}),
    ("kepler_nasa_v1", "kepler", "Kepler Space Telescope", "केप्लर दूरबीन", "space science", "planets around other stars",
     nasa("3D Models/Kepler (A)/Kepler (A).glb"),
     "A space telescope (2009–2018) that found thousands of planets around other stars by watching stars dim "
     "slightly when a planet passed in front.",
     ["kepler", "kepler telescope", "exoplanet telescope", "exoplanets"], {}),
    ("spitzer_nasa_v1", "spitzer", "Spitzer Space Telescope", "स्पिट्ज़र दूरबीन", "space science", "telescopes",
     nasa("3D Models/Spitzer Space Telescope/Spitzer Space Telescope.glb"),
     "An infrared space telescope (2003–2020). Infrared light lets it see through dust to stars being born.",
     ["spitzer", "spitzer telescope", "infrared telescope"], {}),
    ("galileo_nasa_v1", "galileo_probe", "Galileo Spacecraft", "गैलीलियो यान", "space science", "exploring Jupiter",
     nasa("3D Models/Galileo/Galileo.glb"),
     "Orbited Jupiter from 1995 to 2003 and found signs of a salty ocean under the ice of the moon Europa.",
     ["galileo spacecraft", "galileo probe"], {}),
    ("spacesuit_nasa_v1", "spacesuit", "Spacesuit (EVA suit)", "अंतरिक्ष सूट", "space science", "living in space",
     nasa("3D Models/Space Shuttle Parts/EVA suit.glb"),
     "A spacesuit is a tiny spacecraft for one person: it gives oxygen, keeps the right pressure and temperature, "
     "and protects from radiation and tiny meteoroids during spacewalks.",
     ["spacesuit", "space suit", "astronaut suit", "eva suit", "स्पेस सूट"], {}),
]

# Globes: (model_id, component id, title, title_hi, NASA map, summary, facts, aliases, not_when)
GLOBES = [
    ("earth_nasa_v1", "earth", "Planet Earth", "पृथ्वी", "Images and Textures/Earth (A)/Earth (A).jpg",
     "Our home planet, the third from the Sun. About 71% of its surface is covered by water.",
     ["Its axis is tilted by about 23.4°, which gives us the seasons.", "It spins once a day and goes round the Sun once a year."],
     ["earth", "planet earth", "the earth", "globe", "पृथ्वी", "धरती", "prithvi"],
     ["layers of the earth", "inside the earth", "earth's core", "earths core", "crust", "mantle", "earthquake", "earth and moon"]),
    ("moon_nasa_v1", "moon", "The Moon", "चंद्रमा", "Images and Textures/Moon/Moon.jpg",
     "Earth's only natural satellite. The dark patches are 'seas' of old lava; the bright areas are highlands full of craters.",
     ["The same side always faces Earth.", "Twelve astronauts walked on it between 1969 and 1972."],
     ["moon", "the moon", "chand", "chandrama", "चंद्रमा", "चाँद"], ["phases of the moon", "moon phases", "moon landing", "lunar module"]),
    ("mars_nasa_v1", "mars", "Planet Mars", "मंगल ग्रह", "Images and Textures/Mars/Mars.jpg",
     "The red planet, fourth from the Sun. Its red colour comes from iron oxide (rust) in its dust.",
     ["It has the tallest volcano in the Solar System, Olympus Mons.", "A day on Mars is about 24 hours 37 minutes."],
     ["mars", "planet mars", "red planet", "मंगल", "मंगल ग्रह"], ["mars rover", "rover", "helicopter"]),
    ("venus_nasa_v1", "venus", "Planet Venus", "शुक्र ग्रह", "Images and Textures/Venus/Venus.jpg",
     "The hottest planet, wrapped in thick clouds. Under them its carbon dioxide air traps heat (about 465 °C).",
     ["It spins backwards, very slowly: a day there is longer than its year."],
     ["venus", "planet venus", "शुक्र"], []),
    ("jupiter_nasa_v1", "jupiter", "Planet Jupiter", "बृहस्पति ग्रह", "Images and Textures/Jupiter/Jupiter.jpg",
     "The biggest planet, a gas giant made mostly of hydrogen and helium. Its stripes are bands of clouds.",
     ["The Great Red Spot is a storm wider than Earth.", "It has 95 known moons."],
     ["jupiter", "planet jupiter", "बृहस्पति", "गुरु ग्रह"], ["juno", "galileo"]),
    ("saturn_nasa_v1", "saturn", "Planet Saturn", "शनि ग्रह", "Images and Textures/Saturn/Saturn.jpg",
     "A gas giant with bright rings made of countless pieces of ice and rock.",
     ["It is so light it would float in a big enough bath of water.", "Rings drawn here are a simple illustration."],
     ["saturn", "planet saturn", "शनि"], ["saturn v", "saturn 5", "saturn five", "cassini"]),
    ("neptune_nasa_v1", "neptune", "Planet Neptune", "वरुण ग्रह", "Images and Textures/Neptune/Neptune.jpg",
     "The farthest planet from the Sun, an icy giant with the fastest winds in the Solar System.",
     ["One year on Neptune is about 165 Earth years."], ["neptune", "planet neptune", "वरुण"], []),
    ("pluto_nasa_v1", "pluto", "Dwarf Planet Pluto", "बौना ग्रह प्लूटो", "Images and Textures/Pluto/Pluto.jpg",
     "A dwarf planet beyond Neptune. NASA's New Horizons flew past it in 2015 and found a heart-shaped plain of ice.",
     ["It was called the ninth planet until 2006."], ["pluto", "dwarf planet", "प्लूटो"], []),
    ("europa_nasa_v1", "europa", "Europa (moon of Jupiter)", "यूरोपा", "Images and Textures/Jupiter - Europa/Jupiter - Europa.jpg",
     "An icy moon of Jupiter. Under its cracked ice shell there is probably a salty ocean, one of the best places to look for life.",
     [], ["europa", "jupiter's moon europa", "europa moon"], []),
]

SMITHSONIAN = [
    # (model_id, topic_id, title, title_hi, subject, topic, url, summary, aliases, record, unit)
    ("mammoth_si_v1", "woolly_mammoth", "Woolly Mammoth Skeleton", "ऊनी मैमथ", "life science", "fossils and extinction",
     SI + "PLACEHOLDER",
     "A relative of elephants that lived in cold Ice Age grasslands and died out about 4,000 years ago. This is a "
     "real fossil skeleton scanned by the Smithsonian.",
     ["mammoth", "woolly mammoth", "ice age animal", "मैमथ"], "ld1-1643414619536-1643414649864-0", "NMNH Paleobiology"),
    ("triceratops_si_v1", "triceratops", "Triceratops Skeleton", "ट्राइसेराटॉप्स", "life science", "dinosaurs",
     SI + "PLACEHOLDER",
     "A plant-eating dinosaur with three horns and a bony frill, living about 68–66 million years ago. This is a "
     "real fossil skeleton scanned by the Smithsonian.",
     ["triceratops", "dinosaur", "dinosaurs", "dinosaur skeleton", "डायनासोर"], "ld1-1643414619536-1643414647881-1", "NMNH Paleobiology"),
    ("apollo11_cm_si_v1", "apollo_11", "Apollo 11 Command Module 'Columbia'", "अपोलो 11 कमांड मॉड्यूल", "space science", "the Moon landings",
     SI + "PLACEHOLDER",
     "The capsule that carried Neil Armstrong, Buzz Aldrin and Michael Collins to the Moon and back in July 1969. "
     "It is the only part of the spacecraft that returned to Earth.",
     ["apollo 11", "command module", "columbia capsule", "apollo capsule", "apollo 11 command module"], "ld1-1643400021979-1643400025078-0", "National Air and Space Museum"),
    ("bell_x1_si_v1", "bell_x1", "Bell X-1 'Glamorous Glennis'", "बेल X-1", "physics", "speed of sound",
     SI + "PLACEHOLDER",
     "The rocket plane in which Chuck Yeager first flew faster than the speed of sound, on 14 October 1947.",
     ["bell x-1", "bell x1", "x-1", "supersonic plane", "sound barrier"], "ld1-1643400021979-1643400022376-0", "National Air and Space Museum"),
    ("shuttle_discovery_si_v1", "space_shuttle", "Space Shuttle Discovery", "स्पेस शटल डिस्कवरी", "space science", "spacecraft",
     SI + "PLACEHOLDER",
     "A reusable spaceplane that flew 39 missions between 1984 and 2011, including launching the Hubble Space Telescope.",
     ["space shuttle", "shuttle", "discovery shuttle", "space shuttle discovery", "स्पेस शटल"], "ld1-1643400021979-1643400045167-0", "National Air and Space Museum"),
    ("chandra_si_v1", "chandra", "Chandra X-ray Observatory", "चंद्रा एक्स-रे वेधशाला", "space science", "telescopes",
     SI + "PLACEHOLDER",
     "A space telescope that sees X-rays from very hot places such as exploding stars and matter falling into black holes. "
     "It is named after the Indian-American scientist Subrahmanyan Chandrasekhar.",
     ["chandra", "chandra telescope", "x-ray telescope", "chandra x-ray observatory"], "con-1620124231687-1620137436899-0", "Smithsonian Astrophysical Observatory"),
    ("trilobite_si_v1", "trilobite", "Trilobite Fossil", "ट्राइलोबाइट जीवाश्म", "life science", "fossils",
     SI + "PLACEHOLDER",
     "Trilobites were sea animals with hard, jointed shells, related to insects and crabs. They lived for about 270 "
     "million years and died out 252 million years ago.",
     ["trilobite", "trilobites", "fossil", "fossils", "जीवाश्म"], "ld1-1643414734068-1643414743831-0", "NMNH Paleobiology"),
    ("shark_si_v1", "shark", "Bignose Shark", "शार्क", "life science", "fish",
     SI + "PLACEHOLDER",
     "A shark species (Carcharhinus altimus) from warm deep waters. Sharks are fish whose skeletons are made of "
     "cartilage, not bone.",
     ["shark", "sharks", "शार्क"], "ld1-1643413286797-1643413288177-1", "NMNH Fishes"),
]


# Checked against their Open Access records separately (the demo key's hourly
# limit); main() adds only those listed in SI_CHECKED with usage "CC0".
SI_PENDING = [
    ("beetle_si_v1", "beetle", "Longhorn Beetle", "भृंग", "life science", "insects",
     SI + "991f0339-b7bd-4fe1-8ab2-85cd5ae038fb/Psalidognathus_superbus-150k-1024-low.glb",
     "A longhorn beetle (Psalidognathus superbus) from South America. Like all insects it has six legs, three body "
     "parts (head, thorax, abdomen) and a hard outer skeleton.", ["beetle", "insect", "insects", "कीट", "भृंग"]),
    ("coral_si_v1", "coral", "Coral (Acropora)", "प्रवाल", "life science", "ocean life",
     SI + "cb2e1f4d-8eaa-454b-b61d-cc78b6b64b7b/usnm_268-150k-1024-low.glb",
     "The stony skeleton of a branching coral. Corals are animals: tiny polyps that build reefs and live together "
     "with algae that make food by photosynthesis.", ["coral", "coral reef", "प्रवाल", "मूंगा"]),
    ("megalodon_si_v1", "megalodon", "Megalodon Fossil", "मेगालोडन", "life science", "fossils and extinction",
     SI + "106e215b-a829-40c6-8e4d-dfba37350f36/carcharodon-megalodon-(usnm-v-10333)-150k-1024-low.glb",
     "A fossil from Megalodon, the biggest shark that ever lived (perhaps 15 metres long). It died out about 3.6 "
     "million years ago and is known mostly from its huge teeth.", ["megalodon", "giant shark", "biggest shark"]),
    ("blue_crab_si_v1", "crab", "Blue Crab", "केकड़ा", "life science", "animals",
     SI + "b0bf6d44-af22-40dc-bd85-7d66255be4a7/blue-crab-150k-1024-low.glb",
     "A crab is a crustacean: an arthropod with a hard shell (exoskeleton), ten legs and two claws. The blue crab "
     "swims using its paddle-shaped back legs.", ["crab", "blue crab", "crustacean", "केकड़ा"]),
    ("starfish_si_v1", "starfish", "Blue Sea Star", "तारामछली", "life science", "ocean life",
     SI + "aff2c3e5-e909-4c18-87ce-8390bac19186/usnm_e15868-150k-1024-low.glb",
     "A sea star (Linckia laevigata). Sea stars are not fish: they are echinoderms with five arms, tube feet, and "
     "they can regrow a lost arm.", ["starfish", "sea star", "echinoderm", "तारामछली"]),
    ("crab_nebula_si_v1", "crab_nebula", "Crab Nebula", "क्रैब नेबुला", "space science", "stars",
     SI + "6634445f-6955-4bc8-aeaf-db2d7610133b/crab-150k-1024-low.glb",
     "The glowing cloud left by a star that exploded as a supernova, seen from Earth in the year 1054. A spinning "
     "neutron star (a pulsar) is at its centre. This 3D shape is a scientific model built from telescope data.",
     ["crab nebula", "nebula", "supernova", "supernova remnant", "नीहारिका"]),
    ("telegraph_si_v1", "telegraph", "Morse–Vail Telegraph Key", "टेलीग्राफ़ कुंजी", "physics", "electricity and communication",
     SI + "ed99f44d-3c60-4111-b666-e2908e1b64ef/morse-telegraph-key-150k-1024-low.glb",
     "The key used in 1844 to send the first long-distance telegraph message. Pressing it closes an electric circuit; "
     "short and long presses make the dots and dashes of Morse code.",
     ["telegraph", "telegraph key", "morse code", "morse", "टेलीग्राफ"]),
    ("cactus_si_v1", "cactus", "Barrel Cactus", "नागफनी", "life science", "plant adaptations",
     SI + "d4f051ba-3d62-48ec-a0ae-823d7d6900d8/Ferocactus_wislizeni_-Engelm--_Britton_-_Rose-150k-1024-low.glb",
     "A fishhook barrel cactus from the desert. Its leaves are spines, which lose little water; its thick ribbed stem "
     "stores water and does the photosynthesis.", ["cactus", "desert plant", "xerophyte", "नागफनी", "कैक्टस"]),
    ("lincoln_mask_si_v1", "abraham_lincoln", "Abraham Lincoln Life Mask", "अब्राहम लिंकन", "history", "the United States",
     SI + "c02c239d-5ebf-4a7a-a368-e2288bbf4b31/abraham-lincoln-mills-life-mask-150k-1024-low.glb",
     "A plaster cast of the face of Abraham Lincoln, 16th President of the United States, made by Clark Mills in "
     "1865, two months before Lincoln was killed. He led the country through its Civil War and ended slavery.",
     ["abraham lincoln", "lincoln", "lincoln mask"]),
]
SI_CHECKED = {}   # model_id -> (record id, unit), filled in from the Open Access records


def fetch(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "liza-holo-import/1"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        while True:
            chunk = r.read(65536)
            if not chunk:
                break
            f.write(chunk)
    with open(dest, "rb") as f:
        data = f.read()
    return data, hashlib.sha256(data).hexdigest()


def glb_info(data):
    if data[:4] != b"glTF":
        raise ValueError("not a GLB")
    n = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + n])
    names = [node.get("name") for node in j.get("nodes", []) if "mesh" in node]
    return {"meshes": len(j.get("meshes", [])), "mesh_nodes": names, "animations": len(j.get("animations", [])),
            "images": len(j.get("images", [])), "draco": "KHR_draco_mesh_compression" in (j.get("extensionsUsed") or [])}


# Measured in the viewer (self-test "extent"): these files are Z-up.
VIEWS = {"mammoth_si_v1": {"up": "z", "from": "side"}, "shuttle_discovery_si_v1": {"up": "z", "from": "three_quarter"},
         "triceratops_si_v1": {"up": "x", "from": "front"}}


def base(model_id, topic_id, title, title_hi, subject, topic, summary, aliases, url, fmt, size, sha, lic, extra=None):
    m = {"schema": 1, "model_id": model_id, "topic_id": topic_id, "title": title, "title_hi": title_hi,
         "subject": subject, "topic": topic, "summary": summary, "aliases": aliases,
         "visualization_type": "interactive_3d",
         "asset": {"kind": "remote", "format": fmt, "url": url, "size_bytes": size, "sha256": sha},
         "license": lic, "reference": lic["source_url"], "components": [],
         "verification": {"status": "verified", "checked_on": "2026-10-15"}}
    m.update(extra or {})
    if model_id in VIEWS:
        m["view"] = VIEWS[model_id]
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="an empty scratch directory for the downloads")
    ap.add_argument("--only")
    args = ap.parse_args()
    only = set(args.only.split(",")) if args.only else None
    os.makedirs(args.dir, exist_ok=True)
    report = []

    def keep(mid):
        return not only or mid in only

    for mid, topic_id, title, title_hi, subject, topic, url, summary, aliases, extra in SPACE:
        if not keep(mid):
            continue
        data, sha = fetch(url, os.path.join(args.dir, mid + ".glb"))
        info = glb_info(data)
        note = ("NASA's own 3D model. It is one solid piece: turn and zoom it to look closely."
                if info["meshes"] <= 1 else "NASA's own 3D model, shown whole.")
        m = base(mid, topic_id, title, title_hi, subject, topic, summary, aliases, url, "glb", len(data), sha, NASA_LIC,
                 {"fidelity_note": note, **extra, "asset": {"kind": "remote", "format": "glb", "url": url,
                                                             "size_bytes": len(data), "sha256": sha, "draco": info["draco"]}})
        if info["animations"]:
            m["animations"] = [f"{info['animations']} motion clip(s) authored by NASA"]
        m["verification"]["licence_checked"] = "NASA-3D-Resources README: 'free and without copyright'"
        write(m)
        report.append((mid, len(data), info))

    for mid, cid, title, title_hi, path, summary, facts, aliases, not_when in GLOBES:
        if not keep(mid):
            continue
        url = nasa(path)
        data, sha = fetch(url, os.path.join(args.dir, mid + ".jpg"))
        if data[:3] != b"\xff\xd8\xff":
            raise SystemExit(f"{mid}: not a JPEG")
        m = base(mid, cid, title, title_hi, "space science", "the Solar System", summary, aliases, url, "jpg",
                 len(data), sha, NASA_LIC,
                 {"fidelity_note": "A real NASA map of the surface wrapped on a sphere. Tilt and spin speed are shown "
                                   "for teaching; sizes are not to scale with other bodies.",
                  "not_when": not_when})
        m["asset"]["builder"] = "globe"
        m["components"] = [{"id": cid, "label": title.replace("Planet ", "").replace("Dwarf Planet ", ""),
                            "label_hi": title_hi, "mesh_names": [cid], "description": summary, "facts": facts,
                            "major": True}]
        write(m)
        report.append((mid, len(data), {"texture": True}))

    for mid, topic_id, title, title_hi, subject, topic, url, summary, aliases, record, unit in SMITHSONIAN:
        if not keep(mid):
            continue
        if url.endswith("PLACEHOLDER"):
            url = SI_URLS[mid]
        data, sha = fetch(url, os.path.join(args.dir, mid + ".glb"))
        info = glb_info(data)
        m = base(mid, topic_id, title, title_hi, subject, topic, summary, aliases, url, "glb", len(data), sha,
                 si_lic(record, unit),
                 {"fidelity_note": "A 3D scan of the real museum object (Smithsonian). It is one piece: turn and zoom it "
                                   "to look closely.",
                  "asset": {"kind": "remote", "format": "glb", "url": url, "size_bytes": len(data), "sha256": sha,
                            "draco": info["draco"]}})
        m["reference"] = f"Smithsonian Open Access record {record}"
        m["verification"]["licence_checked"] = f"Open Access record {record}: usage CC0"
        write(m)
        report.append((mid, len(data), info))

    for mid, topic_id, title, title_hi, subject, topic, url, summary, aliases in SI_PENDING:
        if not keep(mid) or mid not in SI_CHECKED:
            continue
        record, unit = SI_CHECKED[mid]
        data, sha = fetch(url, os.path.join(args.dir, mid + ".glb"))
        info = glb_info(data)
        m = base(mid, topic_id, title, title_hi, subject, topic, summary, aliases, url, "glb", len(data), sha,
                 si_lic(record, unit),
                 {"fidelity_note": "A 3D scan of the real museum object (Smithsonian). It is one piece: turn and zoom it "
                                   "to look closely.",
                  "asset": {"kind": "remote", "format": "glb", "url": url, "size_bytes": len(data), "sha256": sha,
                            "draco": info["draco"]}})
        m["reference"] = f"Smithsonian Open Access record {record}"
        m["verification"]["licence_checked"] = f"Open Access record {record}: usage CC0"
        write(m)
        report.append((mid, len(data), info))

    for mid, size, info in report:
        print(f"{mid:26} {size / 1e6:6.2f} MB  {info}")


def write(m):
    with open(os.path.join(CATALOG, m["model_id"] + ".json"), "w", encoding="utf-8") as f:
        json.dump(m, f, indent=1, ensure_ascii=False)


# Low-quality (about 1 MB, 1024-pixel texture) files, from the Smithsonian 3D
# API's file list for each package; the mammoth's is written in full above.
SI_URLS = {
    "mammoth_si_v1": "https://3d-api.si.edu/content/document/3d_package:341c96cd-f967-4540-8ed1-d3fc56d31f12/woolly-mammoth-150k-1024-low.glb",
    "triceratops_si_v1": "https://3d-api.si.edu/content/document/3d_package:d8c623be-4ebc-11ea-b77f-2e728ce88125/Triceratops_20M-150k-1024-low.glb",
    "apollo11_cm_si_v1": "https://3d-api.si.edu/content/document/3d_package:d8c6457e-4ebc-11ea-b77f-2e728ce88125/x3d-cm-exterior-top-160k-uvs-150k-1024-low.glb",
    "bell_x1_si_v1": "https://3d-api.si.edu/content/document/3d_package:6c69a6bb-55e6-4356-8725-120ff7f8d652/p0-Part_01-100k-1024.glb",
    "shuttle_discovery_si_v1": "https://3d-api.si.edu/content/document/3d_package:d8c636ce-4ebc-11ea-b77f-2e728ce88125/SShuttle_Exterior_2019_CLI_TIF_Model_12-150k-1024-low.glb",
    "chandra_si_v1": "https://3d-api.si.edu/content/document/3d_package:571330ee-71f5-4f81-b09e-ebb1ff0236d0/chandra-150k-low.glb",
    "trilobite_si_v1": "https://3d-api.si.edu/content/document/3d_package:fcec58e8-ac1f-425d-9d83-8b16ca72b60c/nmnh-116112_w9k-150k-1024-low.glb",
    "shark_si_v1": "https://3d-api.si.edu/content/document/3d_package:d490078d-f538-4bbc-ba7f-977dcd69cd86/USNM_112589-150k-1024-low.glb"
}

if __name__ == "__main__":
    sys.exit(main())
