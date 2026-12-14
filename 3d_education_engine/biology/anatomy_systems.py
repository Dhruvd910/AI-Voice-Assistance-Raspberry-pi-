"""Organ systems from BodyParts3D, added for Liza's 3D Explorer (2026-10-15).

Same rules as anatomy.py: every triangle comes from the source database, an
element belongs to the FIRST part that claims it, and a structure the source
does not model separately (the retina) is listed as unavailable, never drawn.
Registered into anatomy.RECIPES at the foot of anatomy.py.
"""

from __future__ import annotations

from biology.anatomy import ModelRecipe, PartRecipe

AIRWAY, LUNG_R, LUNG_L, MUSCLE = "#e9d9b4", "#e8a0a8", "#d98a94", "#b5524a"

RESPIRATORY = ModelRecipe(
    model_id="biology.anatomy.respiratory_system",
    name="Human Respiratory System",
    root_concept="FMA7158",
    parts=[
        PartRecipe("trachea", "Trachea (windpipe)", ["FMA7394"], AIRWAY,
                   "The windpipe: a tube held open by C-shaped rings of cartilage. It carries air from "
                   "the throat down into the chest.", ["windpipe", "wind pipe", "श्वासनली"]),
        PartRecipe("bronchi", "Bronchi", ["FMA7395", "FMA7396"], AIRWAY,
                   "The trachea splits into two bronchi, one for each lung. Inside the lungs they keep "
                   "branching into smaller and smaller tubes (bronchioles).",
                   ["bronchus", "main bronchi", "bronchial tubes", "श्वसनी"]),
        PartRecipe("right_upper_lobe", "Right lung: upper lobe", ["FMA7333"], LUNG_R,
                   "The right lung has three lobes. This is the top one.", ["right upper lobe"]),
        PartRecipe("right_middle_lobe", "Right lung: middle lobe", ["FMA7383"], "#f0b4ba",
                   "Only the right lung has a middle lobe.", ["middle lobe", "right middle lobe"]),
        PartRecipe("right_lower_lobe", "Right lung: lower lobe", ["FMA7337"], LUNG_R,
                   "The bottom lobe of the right lung, resting on the diaphragm.", ["right lower lobe"]),
        PartRecipe("left_upper_lobe", "Left lung: upper lobe", ["FMA7370"], LUNG_L,
                   "The left lung has only two lobes, leaving room for the heart. This is the upper one.",
                   ["left upper lobe"]),
        PartRecipe("left_lower_lobe", "Left lung: lower lobe", ["FMA7371"], LUNG_L,
                   "The lower lobe of the left lung.", ["left lower lobe"]),
        PartRecipe("diaphragm", "Diaphragm", ["FMA13295"], MUSCLE,
                   "A dome-shaped sheet of muscle under the lungs. When it contracts and flattens, the "
                   "chest gets bigger and air is pulled in; when it relaxes, air is pushed out.",
                   ["diaphram", "डायाफ्राम", "मध्यपट"]),
    ],
    unavailable={"alveoli": {"name": "Alveoli", "reason": "Millions of microscopic air sacs, far too small for this "
                             "organ-level model; they are where oxygen passes into the blood."}},
    groups={"lungs": ["right_upper_lobe", "right_middle_lobe", "right_lower_lobe", "left_upper_lobe", "left_lower_lobe"],
            "right_lung": ["right_upper_lobe", "right_middle_lobe", "right_lower_lobe"],
            "left_lung": ["left_upper_lobe", "left_lower_lobe"],
            "airways": ["trachea", "bronchi"]},
    group_aliases={"lungs": ["lung", "the lungs", "फेफड़े"], "right_lung": ["right lung"], "left_lung": ["left lung"]},
    aliases=["respiratory system", "lungs", "human lungs", "the lungs", "breathing system", "how do we breathe",
             "श्वसन तंत्र", "फेफड़े", "fefde"],
    topics=["respiratory system", "breathing", "lungs"],
    grades=["7", "8", "9", "10", "11"],
    relationships={"parent": "biology.anatomy.human_body"},
    notes=["Lung lobes are coloured to tell them apart; real lungs are pink-grey."],
    default_labels=["trachea", "bronchi", "right_upper_lobe", "left_upper_lobe", "diaphragm"],
)

DIGESTIVE = ModelRecipe(
    model_id="biology.anatomy.digestive_system",
    name="Human Digestive System",
    root_concept="FMA7152",
    parts=[
        PartRecipe("esophagus", "Oesophagus (food pipe)", ["FMA7131"], "#d9a07a",
                   "A muscular tube that pushes swallowed food down to the stomach by waves of squeezing "
                   "(peristalsis).", ["oesophagus", "food pipe", "gullet", "ग्रासनली", "भोजन नली"]),
        PartRecipe("stomach", "Stomach", ["FMA7148"], "#e08a6a",
                   "A muscular bag that churns food with acid and enzymes, turning it into a thick liquid.",
                   ["आमाशय", "पेट"]),
        PartRecipe("liver", "Liver", ["FMA7197"], "#8f3b2e",
                   "The largest gland in the body. It makes bile, which helps digest fats, and stores and "
                   "cleans many substances in the blood.", ["यकृत", "जिगर"]),
        PartRecipe("gallbladder", "Gall bladder", ["FMA7202"], "#5f9e4a",
                   "A small bag under the liver that stores bile and squeezes it into the small intestine.",
                   ["gall bladder", "पित्ताशय"]),
        PartRecipe("pancreas", "Pancreas", ["FMA7198"], "#e6c27a",
                   "Makes digestive juice for the small intestine, and the hormone insulin that controls "
                   "blood sugar.", ["अग्न्याशय"]),
        PartRecipe("cecum", "Caecum", ["FMA14541"], "#b98a6a",
                   "A pouch where the small intestine joins the large intestine.", ["caecum"]),
        PartRecipe("appendix", "Appendix", ["FMA14542"], "#a8705a",
                   "A small finger-shaped tube on the caecum. In humans it has no major role in digestion.", []),
        PartRecipe("duodenum", "Duodenum", ["FMA7206"], "#e9b48c",
                   "The first part of the small intestine, where bile and pancreatic juice join the food.", []),
        PartRecipe("jejunum", "Jejunum", ["FMA7207"], "#f0c09a",
                   "The middle part of the small intestine, where most digested food is absorbed into the blood.", []),
        PartRecipe("ileum", "Ileum", ["FMA7208"], "#e8b090",
                   "The last part of the small intestine. Finger-like villi on its inner wall absorb nutrients.",
                   ["villi"]),
        PartRecipe("colon", "Colon (large intestine)", ["FMA14545", "FMA14546", "FMA14547"], "#c49a76",
                   "The large intestine absorbs water and salts from what is left, forming solid waste.",
                   ["large intestine", "big intestine", "बड़ी आंत"]),
        PartRecipe("rectum", "Rectum", ["FMA14544"], "#a87f60",
                   "Stores waste until it leaves the body through the anus.", ["मलाशय"]),
    ],
    unavailable={"mouth": {"name": "Mouth and salivary glands", "reason": "Not part of this model; digestion "
                           "starts in the mouth, where saliva begins breaking down starch."}},
    groups={"small_intestine": ["duodenum", "jejunum", "ileum"],
            "large_intestine": ["cecum", "appendix", "colon", "rectum"],
            "glands": ["liver", "gallbladder", "pancreas"]},
    group_aliases={"small_intestine": ["small intestine", "छोटी आंत"], "large_intestine": ["large intestine"]},
    aliases=["digestive system", "human digestive system", "alimentary canal", "digestion", "how is food digested",
             "पाचन तंत्र", "intestines", "stomach and intestines"],
    topics=["digestive system", "digestion", "nutrition"],
    grades=["6", "7", "8", "9", "10", "11"],
    relationships={"parent": "biology.anatomy.human_body"},
    notes=["Colours tell the organs apart; they are not true tissue colours."],
    default_labels=["esophagus", "stomach", "liver", "pancreas", "jejunum", "colon"],
)

URINARY = ModelRecipe(
    model_id="biology.anatomy.urinary_system",
    name="Human Excretory (Urinary) System",
    root_concept="FMA7159",
    parts=[
        PartRecipe("right_kidney", "Right kidney", ["FMA7204"], "#a8504a",
                   "A bean-shaped organ that filters the blood, removing waste and extra water as urine. "
                   "Each kidney has about a million tiny filters called nephrons.",
                   ["kidney", "kidneys", "nephron", "गुर्दा", "वृक्क"]),
        PartRecipe("left_kidney", "Left kidney", ["FMA7205"], "#a8504a",
                   "The left kidney sits a little higher than the right one, which is pushed down by the liver.", []),
        PartRecipe("ureters", "Ureters", ["FMA15571", "FMA15572"], "#e6c35c",
                   "Two thin tubes that carry urine from the kidneys down to the bladder.", ["ureter", "मूत्रवाहिनी"]),
        PartRecipe("bladder", "Urinary bladder", ["FMA15900"], "#e8d070",
                   "A stretchy muscular bag that stores urine until it is passed out.",
                   ["urinary bladder", "मूत्राशय"]),
        PartRecipe("urethra", "Urethra", ["FMA19667"], "#d9b64e",
                   "The tube through which urine leaves the body.", ["मूत्रमार्ग"]),
        PartRecipe("aorta", "Abdominal aorta", ["FMA3789"], "#d13b36",
                   "The main artery bringing blood to the kidneys to be cleaned.", ["aorta"]),
        PartRecipe("vena_cava", "Inferior vena cava", ["FMA10951"], "#3f5fc0",
                   "The large vein carrying cleaned blood away from the kidneys back to the heart.",
                   ["vena cava", "inferior vena cava"]),
    ],
    unavailable={},
    groups={"kidneys": ["right_kidney", "left_kidney"], "blood_vessels": ["aorta", "vena_cava"]},
    group_aliases={"kidneys": ["kidneys", "गुर्दे"]},
    aliases=["excretory system", "urinary system", "human excretory system", "kidneys and bladder",
             "उत्सर्जन तंत्र", "excretion"],
    topics=["excretory system", "excretion", "kidneys"],
    grades=["7", "8", "9", "10", "11"],
    relationships={"parent": "biology.anatomy.human_body"},
    notes=["Colours are a teaching convention: red artery, blue vein."],
    default_labels=["right_kidney", "left_kidney", "ureters", "bladder"],
)

EYE = ModelRecipe(
    model_id="biology.anatomy.eye",
    name="Human Eye",
    root_concept="FMA12514",
    parts=[
        PartRecipe("cornea", "Cornea", ["FMA58239"], "#bfe6ff",
                   "The clear dome at the front of the eye. It bends (refracts) light more than any other part.",
                   ["कॉर्निया", "स्वच्छमंडल"]),
        PartRecipe("iris", "Iris", ["FMA58236"], "#6b4a2b",
                   "The coloured ring. Its muscles make the hole in the middle (the pupil) smaller in bright "
                   "light and bigger in dim light.", ["pupil", "परितारिका", "आइरिस"]),
        PartRecipe("lens", "Lens", ["FMA58242"], "#f2e6a6",
                   "A clear, flexible lens behind the iris. It changes shape to focus near or far objects "
                   "onto the retina.", ["eye lens", "लेंस", "नेत्र लेंस"]),
        PartRecipe("suspensory_ligament", "Suspensory ligaments", ["FMA58839"], "#e0c896",
                   "Fine fibres that hold the lens in place and pull on it to change its shape.",
                   ["ciliary zonule", "zonules"]),
        PartRecipe("vitreous_body", "Vitreous humour", ["FMA58828"], "#d9f0f0",
                   "The clear jelly filling the eyeball, keeping its round shape.",
                   ["vitreous humor", "vitreous", "काचाभ द्रव"]),
        PartRecipe("choroid", "Choroid", ["FMA58299"], "#7a3040",
                   "A dark layer full of blood vessels that feeds the eye. Behind it the retina (not modelled "
                   "here) turns light into nerve signals.", ["रक्तक पटल"]),
        PartRecipe("sclera", "Sclera", ["FMA58271"], "#f4f1ea",
                   "The tough white outer coat that protects the eyeball.", ["white of the eye", "श्वेतपटल"]),
    ],
    unavailable={"retina": {"name": "Retina", "reason": "BodyParts3D does not model the retina separately. It lines "
                            "the back of the eye and its rods and cones turn light into signals for the brain."},
                 "optic_nerve": {"name": "Optic nerve", "reason": "Not included in this model."}},
    groups={"outer_layer": ["sclera", "cornea"], "focusing_parts": ["cornea", "lens"]},
    group_aliases={},
    aliases=["eye", "human eye", "the eye", "structure of the eye", "parts of the eye", "eyeball", "how do we see",
             "आँख", "नेत्र", "aankh"],
    topics=["human eye", "vision", "light"],
    grades=["8", "9", "10"],
    relationships={"parent": "biology.anatomy.human_body"},
    notes=["Right eye from BodyParts3D. The retina and optic nerve are not modelled separately."],
    default_labels=["cornea", "iris", "lens", "sclera", "vitreous_body"],
    # BodyParts3D's cornea, sclera and choroid meshes cover both eyes.
    crop_to=("vitreous_body", 5.0),
)

SYSTEM_RECIPES = {r.model_id: r for r in (RESPIRATORY, DIGESTIVE, URINARY, EYE)}
