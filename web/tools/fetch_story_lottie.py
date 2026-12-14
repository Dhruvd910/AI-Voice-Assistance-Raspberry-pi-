"""Download the story stage's animated characters from LottieFiles.

    python3 web/tools/fetch_story_lottie.py

Reads web/tools/story_lottie.json (character -> [search words, result number,
optional {"drop": [layer names]}]) -- drop takes out a background baked into
the animation (a sky, a ground, a white card), at any depth --
runs the same LottieFiles search, and saves each chosen animation as
web/frontend/assets/lottie/<character>.json, plus CREDITS.md naming each one's
author and page. LottieFiles' free animations are under the Lottie Simple
License, which allows use in an app without attribution; the credits are kept
anyway. Characters sharing an animation share the file. assets/lottie/crops.json (each
character's drawn area within its frame, so it fills its spot on the stage) is
measured by eye in the browser and kept by hand -- re-check it after a re-pick.
"""
import json
import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "frontend", "assets", "lottie")
API = "https://graphql.lottiefiles.com/2022-08"
UA = {"user-agent": "Mozilla/5.0 (X11; Linux aarch64) liza-story-builder"}
QUERY = """query($q:String!){searchPublicAnimations(query:$q,first:24){edges{node{
 id name jsonUrl lottieFileSize url createdBy{username}}}}}"""


def search(words, cache={}):
    if words not in cache:
        body = json.dumps({"query": QUERY, "variables": {"q": words}}).encode()
        req = urllib.request.Request(API, body, {"content-type": "application/json", **UA})
        nodes = [e["node"] for e in json.load(urllib.request.urlopen(req, timeout=30))
                 ["data"]["searchPublicAnimations"]["edges"]]
        # The same filter as the contact sheets the picks were made from.
        cache[words] = [n for n in nodes if n.get("jsonUrl")
                        and (n.get("lottieFileSize") or 0) < 400_000][:12]
    return cache[words]


def main():
    picks = {k: v for k, v in json.load(open(os.path.join(HERE, "story_lottie.json"))).items()
             if not k.startswith("_")}
    os.makedirs(OUT, exist_ok=True)
    credits = ["# Story stage animations", "",
               "From LottieFiles (Lottie Simple License). Written by tools/fetch_story_lottie.py.", ""]
    for character, (words, index, *extra) in picks.items():
        node = search(words)[index]
        req = urllib.request.Request(node["jsonUrl"], headers=UA)
        data = json.load(urllib.request.urlopen(req, timeout=30))
        assert "layers" in data, f"{character}: not a Lottie animation"
        drop = set((extra[0] if extra else {}).get("drop", []))
        for holder in [data] + [a for a in data.get("assets", []) if "layers" in a]:
            holder["layers"] = [l for l in holder["layers"] if l.get("nm") not in drop]
        with open(os.path.join(OUT, f"{character}.json"), "w") as handle:
            json.dump(data, handle, separators=(",", ":"))
        author = (node.get("createdBy") or {}).get("username") or "unknown"
        credits.append(f"- {character}: \"{node['name']}\" by {author}, {node.get('url', '')}")
        print(f"{character}: {node['name']} ({os.path.getsize(os.path.join(OUT, character + '.json')) // 1024} KB)")
    with open(os.path.join(OUT, "CREDITS.md"), "w") as handle:
        handle.write("\n".join(credits) + "\n")


if __name__ == "__main__":
    main()
