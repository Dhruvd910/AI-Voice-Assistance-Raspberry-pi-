"""More games, for every class from KG to 12, and the daily quiz.

games.py keeps the four hand-built games (pop, words, pairs, sort); this
file adds the ones made of questions, in three shapes both screens draw:

  choice     a prompt (and maybe a picture) with 2-4 answers to tap
  truefalse  statements to mark True or False against a clock
  order      things to tap into the right order

Bands: 0 KG, 1 Class 1-2, 2 Class 3-4, 3 Class 5-6, 4 Class 7-8,
5 Class 9-10, 6 Class 11-12 (games.band). Each game says which bands it
has questions for; the Play screen shows only those.
"""
import random
import re
from datetime import date

QUESTIONS = 8


def _q(prompt, answer, wrong, picture=None):
    return {"prompt": prompt, "answer": answer, "options": [answer] + list(wrong), "picture": picture}


# ---------------------------------------------------------------- Maths
def _sprint(b, level, rng):
    """One maths statement, true or false."""
    if b <= 1:
        a, c = rng.randint(1, 5 * (b + 1) + level), rng.randint(1, 5 * (b + 1) + level)
        text, value = f"{a} + {c} = ", a + c
    elif b == 2:
        a, c = rng.randint(2, 9), rng.randint(2, 10)
        text, value = f"{a} × {c} = ", a * c
    elif b == 3:
        a, c = rng.randint(11, 30), rng.randint(2, 9)
        text, value = f"{a} × {c} = ", a * c
    elif b == 4:
        a, c = rng.randint(-12, 12), rng.randint(-12, 12)
        text, value = f"({a}) + ({c}) = ", a + c
    elif b == 5:
        n = rng.randint(2, 15)
        text, value = f"{n}² = ", n * n
    else:
        n = rng.randint(2, 6)
        p = rng.randint(2, 5)
        text, value = f"d/dx (x^{p}) at x = {n} is ", p * n ** (p - 1)
    true = rng.random() < 0.5
    shown = value if true else value + rng.choice([-2, -1, 1, 2, 10])
    return {"text": f"{text}{shown}", "true": true}


def sprint_round(b, level, rng):
    return {"engine": "truefalse", "seconds": 75 - 7 * level,
            "statements": [_sprint(b, level, rng) for _ in range(12)]}


def _number_for(b, rng):
    """A number of the kind this band compares, and how to show it."""
    if b <= 1:
        n = rng.randint(1, 20 * (b + 1) * 5)
        return n, str(n)
    if b == 2:
        n = rng.randint(100, 9999)
        return n, str(n)
    if b == 3:
        d = rng.choice([2, 4, 5, 10])
        n = rng.randint(1, d - 1)
        return n / d, f"{n}/{d}"
    if b == 4:
        n = rng.randint(-50, 50)
        return n, str(n)
    n = round(rng.uniform(0, 10), 2)
    return n, f"{n:g}"


def compare_round(b, level, rng):
    questions = []
    while len(questions) < QUESTIONS:
        (x, xs), (y, ys) = _number_for(b, rng), _number_for(b, rng)
        if rng.random() < 0.12:
            y, ys = x, xs
        answer = "<" if x < y else ">" if x > y else "="
        q = _q(f"{xs}  ?  {ys}", answer, [s for s in "<=>" if s != answer])
        q["options"] = ["<", "=", ">"]
        questions.append(q)
    return {"engine": "choice", "questions": questions}


def pattern_round(b, level, rng):
    questions = []
    shapes = ["\U0001F534", "\U0001F7E6", "⭐", "\U0001F7E2", "\U0001F536"]
    while len(questions) < QUESTIONS:
        if b == 0:
            a, c = rng.sample(shapes, 2)
            seq = [a, c] * 2 + [a]
            questions.append(_q("What comes next?  " + " ".join(seq) + "  ?", c,
                                [s for s in rng.sample(shapes, 3) if s != c][:2]))
            continue
        kind = rng.choice(["add", "add", "mult", "square"] if b >= 3 else ["add"])
        start = rng.randint(1, 10 * b)
        if kind == "add":
            step = rng.randint(2, 3 + 2 * b) * (rng.choice([1, -1]) if b >= 4 else 1)
            seq = [start + step * i for i in range(5)]
        elif kind == "mult":
            factor, base = rng.choice([2, 3]), rng.randint(1, 4)
            seq = [base * factor ** i for i in range(5)]
        else:
            k = rng.randint(1, 6)
            seq = [(k + i) ** 2 for i in range(5)]
        answer = seq[-1]
        wrong = {answer + d for d in rng.sample([-3, -2, -1, 1, 2, 3, 5], 3)} - {answer}
        questions.append(_q(", ".join(map(str, seq[:-1])) + ", ?", str(answer),
                            [str(w) for w in list(wrong)[:3]]))
    return {"engine": "choice", "questions": questions}


# -------------------------------------------------------------- English
SPELLINGS = [
    # (band from, right, wrongs)
    (1, "because", ["becuase", "becose"]), (1, "friend", ["freind", "frend"]),
    (1, "school", ["scool", "skool"]), (1, "water", ["watter", "woter"]),
    (1, "little", ["litle", "littel"]), (1, "people", ["peeple", "pepole"]),
    (1, "house", ["howse", "hous"]), (1, "yellow", ["yelow", "yello"]),
    (2, "beautiful", ["beatiful", "beautifull"]), (2, "different", ["diffrent", "diferent"]),
    (2, "library", ["libary", "liberary"]), (2, "favourite", ["favorate", "favourit"]),
    (2, "February", ["Febuary", "Febrary"]), (2, "Wednesday", ["Wensday", "Wednsday"]),
    (2, "whether", ["wether", "whather"]), (2, "believe", ["beleive", "belive"]),
    (3, "necessary", ["neccessary", "necesary"]), (3, "separate", ["seperate", "separete"]),
    (3, "government", ["goverment", "govermant"]), (3, "environment", ["enviroment", "envirnment"]),
    (3, "knowledge", ["knowlege", "knoledge"]), (3, "tomorrow", ["tommorow", "tomorow"]),
    (3, "receive", ["recieve", "receve"]), (3, "argument", ["arguement", "argumant"]),
    (4, "accommodation", ["accomodation", "acommodation"]), (4, "occurred", ["occured", "ocurred"]),
    (4, "embarrass", ["embarass", "embarras"]), (4, "rhythm", ["rythm", "rhythem"]),
    (4, "conscience", ["concience", "conscence"]), (4, "definitely", ["definately", "definitly"]),
    (4, "millennium", ["millenium", "milennium"]), (4, "privilege", ["priviledge", "privelege"]),
]


def spell_round(b, level, rng):
    bank = [s for s in SPELLINGS if s[0] <= max(1, min(b, 4)) and s[0] >= max(1, min(b, 4)) - 1]
    picked = rng.sample(bank, min(QUESTIONS, len(bank)))
    return {"engine": "choice", "questions": [
        _q("Which spelling is right?", right, wrongs) for _band, right, wrongs in picked]}


BLANKS = [
    (1, "The cat ___ on the mat.", "sat", ["sit", "sits"]),
    (1, "I ___ a red ball.", "have", ["has", "having"]),
    (1, "She ___ my friend.", "is", ["am", "are"]),
    (1, "We ___ to school every day.", "go", ["goes", "going"]),
    (1, "This is ___ apple.", "an", ["a", "the a"]),
    (1, "Birds can ___.", "fly", ["flies", "flying"]),
    (2, "Yesterday I ___ a kite.", "flew", ["fly", "flown"]),
    (2, "There ___ many stars in the sky.", "are", ["is", "was"]),
    (2, "He is taller ___ his brother.", "than", ["then", "that"]),
    (2, "The book is ___ the table.", "on", ["in", "at"]),
    (2, "They ___ playing cricket now.", "are", ["is", "was"]),
    (2, "Rani ___ her homework already.", "has done", ["have done", "did done"]),
    (3, "If it rains, we ___ stay inside.", "will", ["would", "shall have"]),
    (3, "Neither Ravi nor his friends ___ late.", "were", ["was", "is"]),
    (3, "She has lived here ___ 2015.", "since", ["for", "from"]),
    (3, "This is the boy ___ won the prize.", "who", ["which", "whom"]),
    (3, "The letter ___ by Meena yesterday.", "was written", ["wrote", "has write"]),
    (3, "I wish I ___ a bird.", "were", ["was being", "am"]),
    (4, "Hardly had he arrived ___ it began to rain.", "when", ["than", "then"]),
    (4, "Each of the students ___ a book.", "has", ["have", "are having"]),
    (4, "Had I known, I ___ have helped.", "would", ["will", "shall"]),
    (4, "The committee ___ divided in its opinion.", "were", ["was being", "is been"]),
    (4, "He insisted ___ paying the bill.", "on", ["for", "to"]),
    (4, "Scarcely ___ the bell rung when they left.", "had", ["has", "did"]),
]


def blank_round(b, level, rng):
    top = max(1, min(b, 4))
    bank = [x for x in BLANKS if top - 1 <= x[0] <= top]
    picked = rng.sample(bank, min(QUESTIONS, len(bank)))
    return {"engine": "choice", "questions": [_q(s, a, w) for _b, s, a, w in picked]}


OPPOSITES = [("hot", "cold"), ("big", "small"), ("happy", "sad"), ("fast", "slow"), ("up", "down"),
             ("day", "night"), ("open", "shut"), ("full", "empty"), ("tall", "short"), ("old", "new"),
             ("wet", "dry"), ("hard", "soft"), ("early", "late"), ("heavy", "light"), ("rich", "poor")]
SYNONYMS = [("huge", "enormous"), ("begin", "commence"), ("brave", "courageous"), ("quick", "rapid"),
            ("angry", "furious"), ("tired", "exhausted"), ("clever", "intelligent"), ("calm", "tranquil"),
            ("ancient", "antique"), ("famous", "renowned"), ("hide", "conceal"), ("help", "assist"),
            ("scared", "terrified"), ("rare", "scarce"), ("praise", "commend"), ("honest", "sincere")]


def opposites_round(b, level, rng):
    pairs, word = (OPPOSITES, "opposite") if b <= 3 else (SYNONYMS, "word that means the same as")
    picked = rng.sample(pairs, QUESTIONS)
    questions = []
    for a, answer in picked:
        wrong = rng.sample([p[1] for p in pairs if p[1] != answer], 2)
        questions.append(_q(f"Which is the {word} '{a}'?" if b > 3 else f"What is the opposite of '{a}'?",
                            answer, wrong))
    return {"engine": "choice", "questions": questions}


# -------------------------------------------------------------- Science
FACTS = [
    # (band from, statement, true?)
    (1, "Plants need sunlight to grow.", True), (1, "Fish breathe with lungs.", False),
    (1, "The Sun rises in the east.", True), (1, "Ice is water that has frozen.", True),
    (1, "A spider has six legs.", False), (1, "Cows give us milk.", True),
    (1, "The Moon makes its own light.", False), (1, "We hear with our ears.", True),
    (1, "All birds can fly.", False), (1, "Rain comes from clouds.", True),
    (3, "Sound travels faster than light.", False), (3, "The heart pumps blood round the body.", True),
    (3, "Bats are mammals.", True), (3, "Water boils at 100 °C at sea level.", True),
    (3, "Plants take in oxygen to make food.", False), (3, "The Earth goes round the Sun.", True),
    (3, "A magnet attracts wood.", False), (3, "Our bones are made mostly of calcium compounds.", True),
    (3, "Mercury is the planet nearest the Sun.", True), (3, "Spinach is a good source of iron.", True),
    (5, "Light travels about 3 × 10⁸ metres every second.", True),
    (5, "An atom's nucleus holds protons and neutrons.", True),
    (5, "Mitochondria make the cell's food by photosynthesis.", False),
    (5, "Acids turn blue litmus paper red.", True), (5, "Sound can travel through a vacuum.", False),
    (5, "Diamond and graphite are both forms of carbon.", True),
    (5, "Red blood cells fight germs.", False), (5, "Newton's third law: every action has an equal and opposite reaction.", True),
    (5, "Electric current is measured in volts.", False), (5, "DNA carries genetic information.", True),
]


def truefacts_round(b, level, rng):
    top = 1 if b <= 2 else 3 if b <= 4 else 5
    bank = [f for f in FACTS if f[0] == top or (top > 1 and f[0] == top - 2 and level <= 2)]
    picked = rng.sample(bank, min(10, len(bank)))
    return {"engine": "truefalse", "seconds": 90 - 6 * level,
            "statements": [{"text": s, "true": t} for _b, s, t in picked]}


ODD_SETS = [
    # (band from, group, members, odd ones)
    (0, "fruits", ["\U0001F34E", "\U0001F34C", "\U0001F347", "\U0001F34A"], ["\U0001F697", "\U0001F415", "⚽"]),
    (0, "animals", ["\U0001F436", "\U0001F431", "\U0001F42E", "\U0001F981"], ["\U0001F34E", "☂️", "\U0001F6B2"]),
    (0, "vehicles", ["\U0001F697", "\U0001F68C", "\U0001F6B2", "✈️"], ["\U0001F438", "\U0001F352", "\U0001F3E0"]),
    (1, "vegetables", ["Carrot", "Potato", "Onion", "Peas"], ["Mango", "Chair", "Shoe"]),
    (1, "colours", ["Red", "Blue", "Green", "Yellow"], ["Circle", "Seven", "Table"]),
    (1, "body parts", ["Hand", "Nose", "Knee", "Ear"], ["Spoon", "River", "Kite"]),
    (2, "planets", ["Mars", "Venus", "Jupiter", "Saturn"], ["Moon", "Sun", "Comet"]),
    (2, "mammals", ["Whale", "Bat", "Cow", "Dolphin"], ["Shark", "Eagle", "Frog"]),
    (2, "solids", ["Ice", "Stone", "Wood", "Iron"], ["Milk", "Steam", "Oil"]),
    (3, "metals", ["Iron", "Copper", "Gold", "Aluminium"], ["Plastic", "Rubber", "Glass"]),
    (3, "prime numbers", ["2", "3", "5", "7", "11", "13"], ["9", "15", "21"]),
    (3, "rivers of India", ["Ganga", "Yamuna", "Godavari", "Narmada"], ["Himalaya", "Thar", "Deccan"]),
    (4, "gases at room temperature", ["Oxygen", "Nitrogen", "Helium", "Hydrogen"], ["Mercury", "Iron", "Sulphur"]),
    (4, "vertebrates", ["Snake", "Frog", "Sparrow", "Shark"], ["Earthworm", "Octopus", "Jellyfish"]),
    (4, "renewable sources", ["Solar", "Wind", "Tidal", "Hydro"], ["Coal", "Petrol", "Natural gas"]),
    (5, "noble gases", ["Neon", "Argon", "Krypton", "Xenon"], ["Chlorine", "Fluorine", "Oxygen"]),
    (5, "vectors", ["Velocity", "Force", "Displacement", "Acceleration"], ["Speed", "Mass", "Time"]),
    (5, "plant hormones", ["Auxin", "Gibberellin", "Cytokinin", "Abscisic acid"], ["Insulin", "Adrenaline", "Thyroxine"]),
]


def odd_round(b, level, rng):
    top = min(b, 5)
    bank = [s for s in ODD_SETS if top - 1 <= s[0] <= top] or ODD_SETS[:3]
    questions = []
    for _ in range(QUESTIONS):
        _b, group, members, odds = rng.choice(bank)
        three = rng.sample(members, 3)
        odd = rng.choice(odds)
        q = _q("Which one does not belong?", odd, three)
        q["why"] = f"The others are {group}."
        questions.append(q)
    return {"engine": "choice", "questions": questions}


# ---------------------------------------------------------- GK & World
STATE_CAPITALS = [("Maharashtra", "Mumbai"), ("Karnataka", "Bengaluru"), ("Tamil Nadu", "Chennai"),
                  ("West Bengal", "Kolkata"), ("Uttar Pradesh", "Lucknow"), ("Bihar", "Patna"),
                  ("Rajasthan", "Jaipur"), ("Gujarat", "Gandhinagar"), ("Kerala", "Thiruvananthapuram"),
                  ("Punjab", "Chandigarh"), ("Madhya Pradesh", "Bhopal"), ("Telangana", "Hyderabad"),
                  ("Odisha", "Bhubaneswar"), ("Assam", "Dispur"), ("Jharkhand", "Ranchi"),
                  ("Himachal Pradesh", "Shimla"), ("Uttarakhand", "Dehradun"), ("Goa", "Panaji"),
                  ("Haryana", "Chandigarh"), ("Chhattisgarh", "Raipur"), ("Andhra Pradesh", "Amaravati")]
WORLD_CAPITALS = [("Japan", "Tokyo"), ("France", "Paris"), ("Australia", "Canberra"), ("Canada", "Ottawa"),
                  ("Brazil", "Brasília"), ("Egypt", "Cairo"), ("Germany", "Berlin"), ("Russia", "Moscow"),
                  ("China", "Beijing"), ("Nepal", "Kathmandu"), ("Sri Lanka", "Sri Jayawardenepura Kotte"),
                  ("Bangladesh", "Dhaka"), ("USA", "Washington, D.C."), ("UK", "London"), ("Italy", "Rome"),
                  ("Kenya", "Nairobi"), ("South Africa", "Pretoria"), ("Argentina", "Buenos Aires"),
                  ("Turkey", "Ankara"), ("New Zealand", "Wellington"), ("Spain", "Madrid"), ("Bhutan", "Thimphu")]


def capitals_round(b, level, rng):
    bank = STATE_CAPITALS if b <= 3 else WORLD_CAPITALS
    picked = rng.sample(bank, QUESTIONS)
    questions = []
    for place, capital in picked:
        wrong = rng.sample(sorted({c for _p, c in bank} - {capital}), 3)
        questions.append(_q(f"What is the capital of {place}?", capital, wrong))
    return {"engine": "choice", "questions": questions}


INDIA = [
    (1, "What is the national animal of India?", "Tiger", ["Lion", "Elephant", "Peacock"]),
    (1, "What is the national bird of India?", "Peacock", ["Parrot", "Sparrow", "Eagle"]),
    (1, "How many days are there in a week?", "7", ["5", "6", "10"]),
    (1, "Which festival is called the festival of lights?", "Diwali", ["Holi", "Eid", "Onam"]),
    (1, "What is the national flower of India?", "Lotus", ["Rose", "Sunflower", "Marigold"]),
    (1, "What is the colour at the top of India's flag?", "Saffron", ["Green", "White", "Blue"]),
    (2, "How many spokes does the Ashoka Chakra have?", "24", ["12", "20", "36"]),
    (2, "Who wrote India's national anthem?", "Rabindranath Tagore", ["Mahatma Gandhi", "Bankim Chandra Chatterjee", "Sarojini Naidu"]),
    (2, "Which is the longest river in India?", "Ganga", ["Yamuna", "Godavari", "Brahmaputra"]),
    (2, "On which date is Republic Day celebrated?", "26 January", ["15 August", "2 October", "14 November"]),
    (2, "Which is the largest state of India by area?", "Rajasthan", ["Madhya Pradesh", "Maharashtra", "Uttar Pradesh"]),
    (2, "Who is known as the Father of the Nation?", "Mahatma Gandhi", ["Jawaharlal Nehru", "Sardar Patel", "B. R. Ambedkar"]),
    (3, "Who was the first Prime Minister of India?", "Jawaharlal Nehru", ["Sardar Patel", "Rajendra Prasad", "Indira Gandhi"]),
    (3, "Who is called the chief architect of the Indian Constitution?", "B. R. Ambedkar", ["Mahatma Gandhi", "Jawaharlal Nehru", "C. Rajagopalachari"]),
    (3, "In which year did India become independent?", "1947", ["1950", "1942", "1857"]),
    (3, "Which Indian mission first reached orbit around Mars?", "Mangalyaan", ["Chandrayaan-1", "Aditya-L1", "Gaganyaan"]),
    (3, "Which mountain range lies in the north of India?", "Himalayas", ["Aravallis", "Western Ghats", "Vindhyas"]),
    (3, "The Dandi March of 1930 was against a tax on what?", "Salt", ["Cotton", "Tea", "Land"]),
    (4, "Which article of the Constitution abolished untouchability?", "Article 17", ["Article 21", "Article 14", "Article 370"]),
    (4, "Who was the first President of India?", "Rajendra Prasad", ["S. Radhakrishnan", "Zakir Husain", "V. V. Giri"]),
    (4, "The Battle of Plassey was fought in which year?", "1757", ["1857", "1764", "1947"]),
    (4, "Which body elects the President of India?", "An electoral college", ["The Lok Sabha alone", "The citizens directly", "The Supreme Court"]),
    (4, "Chandrayaan-3 landed near which part of the Moon?", "The south pole", ["The north pole", "The equator", "The far side's centre"]),
    (4, "Which was the capital of the Mauryan Empire?", "Pataliputra", ["Delhi", "Ujjain", "Taxila"]),
]


def india_round(b, level, rng):
    top = max(1, min(b, 4))
    bank = [x for x in INDIA if top - 1 <= x[0] <= top]
    picked = rng.sample(bank, min(QUESTIONS, len(bank)))
    return {"engine": "choice", "questions": [_q(q, a, w) for _b, q, a, w in picked]}


# ---------------------------------------------------------------- Order
SEQUENCES = [
    # (band from, prompt, the right order)
    (0, "Smallest to biggest", ["\U0001F41C", "\U0001F42D", "\U0001F415", "\U0001F418"]),
    (1, "Put the days in order", ["Monday", "Tuesday", "Wednesday", "Thursday"]),
    (1, "Butterfly life cycle", ["Egg", "Caterpillar", "Pupa", "Butterfly"]),
    (1, "Plant growing", ["Seed", "Sprout", "Plant", "Flower"]),
    (2, "Months in order", ["March", "April", "May", "June"]),
    (2, "Planets from the Sun", ["Mercury", "Venus", "Earth", "Mars"]),
    (2, "The water cycle", ["Evaporation", "Condensation", "Precipitation", "Collection"]),
    (3, "Food chain, starting from the plant", ["Grass", "Grasshopper", "Frog", "Snake"]),
    (3, "Biggest to smallest", ["Galaxy", "Solar system", "Earth", "Continent"]),
    (3, "Digestion, in order", ["Mouth", "Oesophagus", "Stomach", "Small intestine"]),
    (4, "Indian history, earliest first", ["Indus Valley", "Mauryan Empire", "Mughal Empire", "Independence"]),
    (4, "States of matter, least to most energy", ["Solid", "Liquid", "Gas", "Plasma"]),
    (4, "Levels of organisation, smallest first", ["Cell", "Tissue", "Organ", "Organ system"]),
    (5, "Electromagnetic waves, longest wavelength first", ["Radio", "Microwave", "Visible light", "X-ray"]),
    (5, "Taxonomy, broadest first", ["Kingdom", "Phylum", "Class", "Order"]),
    (5, "Freedom struggle, earliest first", ["Revolt of 1857", "Non-Cooperation", "Dandi March", "Quit India"]),
]


def order_round(b, level, rng):
    top = min(b, 5)
    bank = [s for s in SEQUENCES if top - 1 <= s[0] <= top]
    rounds = []
    for _ in range(5):
        if rng.random() < 0.4 or not bank:          # numbers, sized to the class
            hi = [10, 50, 200, 2000, 100, 100, 100][b]
            nums = rng.sample(range(-hi if b >= 4 else 0, hi), 4 + (level >= 3))
            if b == 3:
                prompt, shown = "Smallest to biggest", [str(n / 100) for n in nums]
                answer = [str(n / 100) for n in sorted(nums)]
            else:
                prompt, shown, answer = "Smallest to biggest", [str(n) for n in nums], [str(n) for n in sorted(nums)]
        else:
            _b, prompt, answer = rng.choice(bank)
            shown = list(answer)
        items = list(shown)
        while items == answer:
            rng.shuffle(items)
        rounds.append({"prompt": prompt, "items": items, "answer": answer})
    return {"engine": "order", "rounds": rounds}


# ------------------------------------------------- new for each class
COLOURS = {"red": ["\U0001F34E", "\U0001F353", "\U0001F339", "\U0001F692"],
           "yellow": ["\U0001F34C", "\U0001F33B", "\U0001F33D", "\U0001F424"],
           "green": ["\U0001F966", "\U0001F438", "\U0001F340", "\U0001F952"],
           "blue": ["\U0001F433", "\U0001FAD0", "\U0001F4A7", "\U0001F9E2"],
           "orange": ["\U0001F34A", "\U0001F955", "\U0001F383", "\U0001F98A"],
           "purple": ["\U0001F347", "\U0001F346", "\U0001F7E3", "\U0001F52E"]}


def listen_round(b, level, rng):
    """KG: she says a word, they tap its picture."""
    import kg_content
    bank = [(w, p) for words in kg_content.ALPHABET_WORDS.values() for w, p in words if len(w) < 9]
    questions = []
    for word, picture in rng.sample(bank, QUESTIONS):
        wrong = [p for _w, p in rng.sample(bank, 6) if p != picture][:2 + (level >= 3)]
        questions.append(_q(f"Tap the {word.lower()}!", picture, wrong))
    return {"engine": "choice", "questions": questions}


def colours_round(b, level, rng):
    questions = []
    for _ in range(QUESTIONS):
        colour = rng.choice(sorted(COLOURS))
        others = [rng.choice(COLOURS[c]) for c in rng.sample([c for c in COLOURS if c != colour], 3)]
        questions.append(_q(f"Tap something {colour}!", rng.choice(COLOURS[colour]), others[:2 + (level >= 3)]))
    return {"engine": "choice", "questions": questions}


SHAPES = {"circle": "\U0001F535", "square": "\U0001F7E5", "triangle": "\U0001F53A", "star": "\u2B50",
          "heart": "\u2764\uFE0F", "diamond": "\U0001F536"}


# Shapes in colours: "Tap the green square!" -- 30 different asks, not 6.
COLOURED_SHAPES = {
    "circle": {"red": "\U0001F534", "orange": "\U0001F7E0", "yellow": "\U0001F7E1", "green": "\U0001F7E2",
               "blue": "\U0001F535", "purple": "\U0001F7E3"},
    "square": {"red": "\U0001F7E5", "orange": "\U0001F7E7", "yellow": "\U0001F7E8", "green": "\U0001F7E9",
               "blue": "\U0001F7E6", "purple": "\U0001F7EA"},
    "heart": {"red": "\u2764\uFE0F", "orange": "\U0001F9E1", "yellow": "\U0001F49B", "green": "\U0001F49A",
              "blue": "\U0001F499", "purple": "\U0001F49C"},
    "diamond": {"orange": "\U0001F536", "blue": "\U0001F537"},
    "triangle": {"red": "\U0001F53A"},
    "star": {"yellow": "\u2B50"},
}


def shapes_round(b, level, rng):
    every = [(shape, colour, pic) for shape, colours in COLOURED_SHAPES.items() for colour, pic in colours.items()]
    questions = []
    for shape, colour, pic in rng.sample(every, QUESTIONS):
        if level <= 2:      # the shape alone; others are other shapes
            prompt = f"Tap the {shape}!"
            others = [p for s2, _c, p in every if s2 != shape]
        else:               # the colour matters too
            prompt = f"Tap the {colour} {shape}!"
            others = [p for s2, c2, p in every if (s2, c2) != (shape, colour) and (s2 == shape or c2 == colour)]
            others = others or [p for s2, _c, p in every if s2 != shape]
        questions.append(_q(prompt, pic, rng.sample(others, min(3, len(others)))))
    return {"engine": "choice", "questions": questions}


RHYMES = [("cat", ["hat", "bat", "mat"], ["dog", "sun", "cup"]), ("sun", ["fun", "run", "bun"], ["hat", "pen", "top"]),
          ("bee", ["tree", "see", "free"], ["cow", "box", "leg"]), ("cake", ["lake", "make", "snake"], ["book", "milk", "door"]),
          ("star", ["car", "far", "jar"], ["moon", "fish", "red"]), ("ring", ["king", "sing", "wing"], ["sock", "nut", "bag"]),
          ("night", ["light", "kite", "white"], ["day", "ball", "cup"]), ("frog", ["log", "dog", "fog"], ["cat", "pen", "sun"]),
          ("bed", ["red", "head", "bread"], ["cup", "fish", "goat"]), ("goat", ["boat", "coat", "float"], ["shoe", "pig", "hen"]),
          ("pen", ["hen", "ten", "men"], ["cap", "rug", "box"]), ("cup", ["pup", "up"], ["dog", "fan", "egg"])]


def rhyme_round(b, level, rng):
    questions = []
    for word, rhymes, others in rng.sample(RHYMES, QUESTIONS):
        questions.append(_q(f"Which word rhymes with '{word}'?", rng.choice(rhymes), rng.sample(others, 2)))
    return {"engine": "choice", "questions": questions}


def clock_round(b, level, rng):
    """The clock faces in Unicode: o'clock at 1F550-1F55B, half past at 1F55C-1F567."""
    questions = []
    used = set()
    while len(questions) < QUESTIONS:
        hour, half = rng.randint(1, 12), level >= 2 and rng.random() < 0.5
        if (hour, half) in used:
            continue
        used.add((hour, half))
        face = chr((0x1F55C if half else 0x1F550) + hour - 1)
        name = lambda h, hf: f"half past {h}" if hf else f"{h} o'clock"
        wrong = {name(h, hf) for h, hf in ((hour % 12 + 1, half), (hour - 1 or 12, half), (hour, not half))}
        q = _q("What time is it?", name(hour, half), sorted(wrong - {name(hour, half)})[:2 + (level >= 3)])
        q["picture"] = face
        questions.append(q)
    return {"engine": "choice", "questions": questions}


NOTES = [1, 2, 5, 10, 20, 50, 100]


def money_round(b, level, rng):
    questions = []
    for _ in range(QUESTIONS):
        pool = NOTES[:3 + b + level // 2]
        coins = [rng.choice(pool) for _ in range(2 + min(level, 3))]
        total = sum(coins)
        wrong = {total + d for d in rng.sample([-10, -5, -2, -1, 1, 2, 5, 10], 4)} - {total}
        q = _q("How much money is this?", f"\u20B9{total}", [f"\u20B9{w}" for w in sorted(w for w in wrong if w > 0)[:3]])
        q["picture"] = "  +  ".join(f"\u20B9{c}" for c in coins)
        questions.append(q)
    return {"engine": "choice", "questions": questions}


def fractions_round(b, level, rng):
    questions = []
    for _ in range(QUESTIONS):
        d = rng.choice([2, 3, 4, 5, 6, 8] + ([10, 12] if level >= 3 else []))
        n = rng.randint(1, d - 1)
        q = _q("What part is blue?", f"{n}/{d}",
               sorted({f"{d - n}/{d}", f"{n}/{d + 1}", f"{n + 1}/{d}" if n + 1 < d else f"{n}/{d - 1}"} - {f"{n}/{d}"})[:3])
        q["picture"] = "\U0001F7E6" * n + "\u2B1C" * (d - n)
        questions.append(q)
    return {"engine": "choice", "questions": questions}


def placevalue_round(b, level, rng):
    questions = []
    names = ["ones", "tens", "hundreds", "thousands", "ten thousands"]
    for _ in range(QUESTIONS):
        digits = 3 + min(level, 2) + (b >= 3)
        number = rng.randint(10 ** (digits - 1), 10 ** digits - 1)
        text = str(number)
        pos = rng.randrange(digits)
        digit = text[pos]
        if digit == "0" or text.count(digit) > 1:     # one place only, or it is ambiguous
            continue
        place = digits - 1 - pos
        value = int(digit) * 10 ** place
        wrong = {int(digit) * 10 ** p for p in range(digits) if p != place}
        questions.append(_q(f"What is the value of {digit} in {number:,}?", f"{value:,}",
                            [f"{w:,}" for w in sorted(wrong)[:3]]))
    while len(questions) < QUESTIONS:
        questions += placevalue_round(b, level, rng)["questions"]
    return {"engine": "choice", "questions": questions[:QUESTIONS]}


def equation_round(b, level, rng):
    questions = []
    for _ in range(QUESTIONS):
        x = rng.randint(1 if b < 5 else -9, 12)
        kind = rng.choice(["add", "times"] if b == 4 and level < 3 else ["two", "two", "times", "square"] if b >= 5 else ["add", "times", "two"])
        if kind == "add":
            a = rng.randint(2, 30)
            text = f"x + {a} = {x + a}"
        elif kind == "times":
            a = rng.randint(2, 9)
            text = f"{a}x = {a * x}"
        elif kind == "two":
            a, c = rng.randint(2, 9), rng.randint(1, 20)
            text = f"{a}x + {c} = {a * x + c}"
        else:
            x = abs(x) or 3
            text = f"x\u00B2 = {x * x}   (x > 0)"
        wrong = sorted({x + d for d in rng.sample([-3, -2, -1, 1, 2, 3], 3)} - {x})
        questions.append(_q(f"Solve:  {text}", f"x = {x}", [f"x = {w}" for w in wrong]))
    return {"engine": "choice", "questions": questions}


def angles_round(b, level, rng):
    kinds = ["acute", "right", "obtuse", "straight", "reflex"]
    questions = []
    for _ in range(QUESTIONS):
        kind = rng.choice(["type", "type", "triangle", "supplement", "complement"])
        if kind == "type":
            angle = rng.choice([rng.randint(10, 85), 90, rng.randint(95, 175), 180, rng.randint(185, 350)])
            answer = "acute" if angle < 90 else "right" if angle == 90 else "obtuse" if angle < 180 else "straight" if angle == 180 else "reflex"
            questions.append(_q(f"An angle of {angle}\u00B0 is…", answer, rng.sample([k for k in kinds if k != answer], 3)))
        elif kind == "triangle":
            a, c = rng.randint(20, 80), rng.randint(20, 80)
            questions.append(_q(f"A triangle has angles {a}\u00B0 and {c}\u00B0. The third is?", f"{180 - a - c}\u00B0",
                                [f"{180 - a - c + d}\u00B0" for d in (-10, 10, 20)]))
        elif kind == "supplement":
            a = rng.randint(20, 160)
            questions.append(_q(f"The supplement of {a}\u00B0 is?", f"{180 - a}\u00B0",
                                [f"{90 - a if a < 90 else 360 - a}\u00B0", f"{180 - a + 10}\u00B0", f"{a}\u00B0"]))
        else:
            a = rng.randint(10, 80)
            questions.append(_q(f"The complement of {a}\u00B0 is?", f"{90 - a}\u00B0",
                                [f"{180 - a}\u00B0", f"{90 - a + 10}\u00B0", f"{a + 10}\u00B0"]))
    for q in questions:   # never two the same
        q["options"] = list(dict.fromkeys(q["options"]))
    return {"engine": "choice", "questions": questions}


ELEMENTS = [("Hydrogen", "H"), ("Helium", "He"), ("Carbon", "C"), ("Nitrogen", "N"), ("Oxygen", "O"),
            ("Sodium", "Na"), ("Magnesium", "Mg"), ("Aluminium", "Al"), ("Sulphur", "S"), ("Chlorine", "Cl"),
            ("Potassium", "K"), ("Calcium", "Ca"), ("Iron", "Fe"), ("Copper", "Cu"), ("Zinc", "Zn"),
            ("Silver", "Ag"), ("Gold", "Au"), ("Lead", "Pb"), ("Mercury", "Hg"), ("Neon", "Ne"),
            ("Phosphorus", "P"), ("Silicon", "Si"), ("Iodine", "I"), ("Tin", "Sn")]


def elements_round(b, level, rng):
    questions = []
    for name, symbol in rng.sample(ELEMENTS, QUESTIONS):
        others = rng.sample([e for e in ELEMENTS if e[0] != name], 3)
        if rng.random() < 0.5:
            questions.append(_q(f"What is the symbol for {name}?", symbol, [o[1] for o in others]))
        else:
            questions.append(_q(f"Which element is '{symbol}'?", name, [o[0] for o in others]))
    return {"engine": "choice", "questions": questions}


UNITS = [("force", "newton"), ("energy", "joule"), ("power", "watt"), ("electric current", "ampere"),
         ("resistance", "ohm"), ("pressure", "pascal"), ("frequency", "hertz"), ("electric charge", "coulomb"),
         ("potential difference", "volt"), ("temperature (SI)", "kelvin"), ("mass", "kilogram"),
         ("amount of substance", "mole")]
FORMULAS = [("Speed", "distance \u00F7 time"), ("Force", "mass \u00D7 acceleration"), ("Density", "mass \u00F7 volume"),
            ("Pressure", "force \u00F7 area"), ("Work", "force \u00D7 distance"), ("Power", "work \u00F7 time"),
            ("Ohm's law: V", "I \u00D7 R"), ("Momentum", "mass \u00D7 velocity")]


def units_round(b, level, rng):
    questions = []
    for _ in range(QUESTIONS):
        if rng.random() < 0.6:
            quantity, unit = rng.choice(UNITS)
            questions.append(_q(f"The SI unit of {quantity} is…", unit,
                                rng.sample([u for _q2, u in UNITS if u != unit], 3)))
        else:
            name, formula = rng.choice(FORMULAS)
            questions.append(_q(f"{name} = ?", formula, rng.sample([f for _n, f in FORMULAS if f != formula], 3)))
    return {"engine": "choice", "questions": questions}



# ======================================================================
# More of everything (Dec 2026): the first lists were small enough that a
# child met the same dozen questions round after round. games.fresh_round
# also keeps a per-student memory so nothing repeats until a pool is spent.
# ======================================================================
SPELLINGS += [
    (1, "again", ["agen", "agian"]), (1, "every", ["evry", "evrey"]), (1, "could", ["cud", "coud"]),
    (1, "said", ["sed", "siad"]), (1, "after", ["aftr", "afer"]), (1, "teacher", ["techer", "teecher"]),
    (1, "family", ["famly", "familee"]), (1, "rabbit", ["rabit", "rabbitt"]), (1, "orange", ["orenge", "orang"]),
    (1, "pencil", ["pensil", "pencel"]), (1, "garden", ["gardan", "gardin"]), (1, "happy", ["hapy", "happi"]),
    (2, "calendar", ["calender", "calandar"]), (2, "address", ["adress", "addres"]), (2, "answer", ["anser", "answar"]),
    (2, "guard", ["gaurd", "gard"]), (2, "island", ["iland", "islend"]), (2, "surprise", ["suprise", "surprize"]),
    (2, "probably", ["probly", "probabley"]), (2, "Saturday", ["Saterday", "Satarday"]), (2, "breathe", ["breath", "breeth"]),
    (2, "minute", ["minit", "minnute"]), (2, "machine", ["masheen", "machin"]), (2, "language", ["langauge", "languge"]),
    (3, "beginning", ["begining", "beggining"]), (3, "disappear", ["dissapear", "disapear"]), (3, "achieve", ["acheive", "achive"]),
    (3, "temperature", ["temprature", "temperture"]), (3, "vegetable", ["vegtable", "vegetible"]), (3, "restaurant", ["resturant", "restaraunt"]),
    (3, "immediately", ["immediatly", "imediately"]), (3, "especially", ["especialy", "expecially"]), (3, "familiar", ["familar", "famillar"]),
    (3, "sentence", ["sentance", "sentense"]), (3, "grammar", ["grammer", "gramar"]), (3, "opportunity", ["oppurtunity", "opportunaty"]),
    (4, "occasion", ["ocassion", "occassion"]), (4, "committee", ["comittee", "commitee"]), (4, "maintenance", ["maintainance", "maintenence"]),
    (4, "pronunciation", ["pronounciation", "pronunceation"]), (4, "questionnaire", ["questionaire", "questionnair"]),
    (4, "recommend", ["reccommend", "recomend"]), (4, "exaggerate", ["exagerate", "exxagerate"]), (4, "independent", ["independant", "indipendent"]),
    (4, "Mediterranean", ["Mediteranean", "Meditterranean"]), (4, "entrepreneur", ["entrepeneur", "entreprenuer"]),
    (4, "acquaintance", ["aquaintance", "acquaintence"]), (4, "perseverance", ["perseverence", "perserverance"]),
]
BLANKS += [
    (1, "I can see ___ birds in the tree.", "two", ["to", "too"]),
    (1, "The sun ___ in the east.", "rises", ["rise", "rising"]),
    (1, "My mother ___ tea every morning.", "makes", ["make", "making"]),
    (1, "___ is your name?", "What", ["Who", "Where"]),
    (1, "The dog is ___ the box.", "under", ["over it", "between"]),
    (1, "We have ___ eyes.", "two", ["one", "three"]),
    (1, "I ___ happy today.", "am", ["is", "are"]),
    (2, "She ___ to the market yesterday.", "went", ["go", "goes"]),
    (2, "This is the ___ mango of all.", "sweetest", ["sweeter", "sweet"]),
    (2, "The children ___ in the park now.", "are playing", ["is playing", "plays"]),
    (2, "Can you lend me ___ umbrella?", "an", ["a", "the a"]),
    (2, "I have ___ my lunch.", "eaten", ["ate", "eat"]),
    (2, "Ravi and I ___ best friends.", "are", ["is", "am"]),
    (2, "The cat hid ___ the sofa.", "behind", ["between", "among"]),
    (2, "He runs ___ than me.", "faster", ["fastest", "more fast"]),
    (3, "The train had already left ___ we reached.", "when", ["since", "until"]),
    (3, "I have been waiting ___ two hours.", "for", ["since", "from"]),
    (3, "She is good ___ painting.", "at", ["in", "on"]),
    (3, "Unless you hurry, you ___ miss the bus.", "will", ["would", "did"]),
    (3, "Neither of the answers ___ correct.", "is", ["are", "were"]),
    (3, "The book ___ I borrowed was exciting.", "that", ["who", "whom"]),
    (3, "He apologised ___ being late.", "for", ["of", "to"]),
    (3, "By next year, she ___ finished school.", "will have", ["will", "has"]),
    (4, "Not only the teacher but also the students ___ present.", "were", ["was", "is"]),
    (4, "I would rather you ___ now.", "left", ["leave", "will leave"]),
    (4, "No sooner had we sat down ___ the lights went out.", "than", ["when", "then"]),
    (4, "The news ___ very encouraging.", "is", ["are", "were"]),
    (4, "He is one of those who ___ always on time.", "are", ["is", "was"]),
    (4, "She is senior ___ me by two years.", "to", ["than", "from"]),
    (4, "If he had studied, he ___ passed.", "would have", ["will have", "would"]),
]
OPPOSITES += [("near", "far"), ("thick", "thin"), ("loud", "quiet"), ("clean", "dirty"), ("push", "pull"),
              ("inside", "outside"), ("sweet", "sour"), ("first", "last"), ("win", "lose"), ("buy", "sell"),
              ("laugh", "cry"), ("strong", "weak"), ("young", "old"), ("high", "low"), ("give", "take")]
SYNONYMS += [("start", "begin"), ("end", "finish"), ("big", "large"), ("small", "tiny"), ("smart", "clever"),
             ("glad", "pleased"), ("shout", "yell"), ("look", "observe"), ("weak", "feeble"), ("strange", "peculiar"),
             ("mistake", "error"), ("brief", "concise"), ("abundant", "plentiful"), ("eager", "keen"), ("vast", "immense")]
FACTS += [
    (1, "A baby cat is called a kitten.", True), (1, "Frogs can live both in water and on land.", True),
    (1, "The Moon is bigger than the Earth.", False), (1, "Plants make their food in their leaves.", True),
    (1, "Snakes have legs.", False), (1, "Water turns into steam when it is heated.", True),
    (1, "A week has eight days.", False), (1, "Honey is made by bees.", True),
    (1, "We should brush our teeth twice a day.", True), (1, "Elephants are the smallest animals on land.", False),
    (1, "A rainbow has seven colours.", True), (1, "Penguins live in hot deserts.", False),
    (3, "Saturn is the planet with the most famous rings.", True), (3, "Whales are fish.", False),
    (3, "The skin is the largest organ of the human body.", True), (3, "Light can travel through empty space.", True),
    (3, "Plants give out oxygen during photosynthesis.", True), (3, "The Sun is a planet.", False),
    (3, "Copper is a good conductor of electricity.", True), (3, "Rust forms when iron reacts with oxygen and water.", True),
    (3, "Insects have eight legs.", False), (3, "The Earth takes about 365 days to go round the Sun.", True),
    (3, "Vitamin C deficiency can cause scurvy.", True), (3, "Bats are blind and cannot see at all.", False),
    (5, "The pH of pure water at 25 °C is 7.", True), (5, "Ohm is the unit of electric current.", False),
    (5, "Photosynthesis takes place in the chloroplasts.", True), (5, "Isotopes have the same number of neutrons.", False),
    (5, "A convex lens can form a real image.", True), (5, "Kinetic energy depends on mass and speed.", True),
    (5, "Arteries carry blood towards the heart.", False), (5, "Sodium chloride is common salt.", True),
    (5, "The SI unit of power is the watt.", True), (5, "Glucose is broken down in respiration to release energy.", True),
    (5, "Mendel did his famous experiments on pea plants.", True), (5, "An electron has a positive charge.", False),
]
ODD_SETS += [
    (0, "birds", ["\U0001F426", "\U0001F986", "\U0001F989", "\U0001F99C"], ["\U0001F41F", "\U0001F431", "\U0001F333"]),
    (0, "things to wear", ["\U0001F455", "\U0001F456", "\U0001F9E2", "\U0001F45F"], ["\U0001F34C", "\U0001F697", "\U0001F431"]),
    (0, "sea animals", ["\U0001F41F", "\U0001F419", "\U0001F433", "\U0001F980"], ["\U0001F418", "\U0001F992", "\U0001F404"]),
    (1, "fruits", ["Mango", "Apple", "Banana", "Grapes", "Papaya"], ["Potato", "Spoon", "Brick"]),
    (1, "days of the week", ["Monday", "Friday", "Sunday", "Tuesday"], ["March", "Winter", "Morning"]),
    (1, "wild animals", ["Lion", "Tiger", "Bear", "Wolf", "Fox"], ["Cow", "Cat", "Hen"]),
    (2, "musical instruments", ["Sitar", "Tabla", "Flute", "Guitar"], ["Pen", "Ladder", "Basket"]),
    (2, "insects", ["Ant", "Bee", "Butterfly", "Mosquito"], ["Spider", "Snail", "Earthworm"]),
    (2, "continents", ["Asia", "Africa", "Europe", "Australia"], ["India", "Pacific", "Sahara"]),
    (3, "oceans", ["Pacific", "Atlantic", "Indian", "Arctic"], ["Ganga", "Nile", "Amazon"]),
    (3, "parts of a flower", ["Petal", "Sepal", "Stamen", "Pistil"], ["Root", "Bark", "Gill"]),
    (3, "even numbers", ["12", "28", "36", "50", "64"], ["15", "27", "41"]),
    (4, "acids", ["Citric acid", "Acetic acid", "Hydrochloric acid", "Sulphuric acid"], ["Baking soda", "Lime water", "Soap"]),
    (4, "Indian classical dances", ["Bharatanatyam", "Kathak", "Odissi", "Kuchipudi"], ["Bhangra", "Garba", "Salsa"]),
    (4, "simple machines", ["Lever", "Pulley", "Wedge", "Screw"], ["Battery", "Magnet", "Prism"]),
    (5, "alkali metals", ["Lithium", "Sodium", "Potassium", "Caesium"], ["Calcium", "Iron", "Chlorine"]),
    (5, "fundamental rights (India)", ["Right to Equality", "Right to Freedom", "Right against Exploitation", "Right to Constitutional Remedies"], ["Right to Property", "Duty to vote", "Right to Wealth"]),
    (5, "SI base units", ["metre", "kilogram", "second", "ampere", "kelvin"], ["newton", "joule", "watt"]),
]
WORLD_CAPITALS += [("Indonesia", "Jakarta"), ("Thailand", "Bangkok"), ("Pakistan", "Islamabad"), ("Mexico", "Mexico City"),
                   ("Saudi Arabia", "Riyadh"), ("UAE", "Abu Dhabi"), ("South Korea", "Seoul"), ("Norway", "Oslo"),
                   ("Sweden", "Stockholm"), ("Portugal", "Lisbon"), ("Greece", "Athens"), ("Afghanistan", "Kabul"),
                   ("Myanmar", "Naypyidaw"), ("Maldives", "Malé"), ("Nigeria", "Abuja"), ("Iran", "Tehran"),
                   ("Ireland", "Dublin"), ("Switzerland", "Bern"), ("Vietnam", "Hanoi"), ("Singapore", "Singapore")]
STATE_CAPITALS += [("Manipur", "Imphal"), ("Meghalaya", "Shillong"), ("Mizoram", "Aizawl"), ("Nagaland", "Kohima"),
                   ("Sikkim", "Gangtok"), ("Tripura", "Agartala"), ("Arunachal Pradesh", "Itanagar")]
INDIA += [
    (1, "What is the national fruit of India?", "Mango", ["Apple", "Banana", "Orange"]),
    (1, "Which festival do we fly kites on in January?", "Makar Sankranti", ["Diwali", "Christmas", "Eid"]),
    (1, "Which animal is called the ship of the desert?", "Camel", ["Horse", "Elephant", "Donkey"]),
    (1, "How many colours are in India's flag?", "3", ["2", "4", "5"]),
    (1, "What do we call a person who grows crops?", "Farmer", ["Doctor", "Pilot", "Tailor"]),
    (2, "On which date is Independence Day celebrated?", "15 August", ["26 January", "2 October", "5 September"]),
    (2, "Teachers' Day in India is on which date?", "5 September", ["14 November", "2 October", "1 May"]),
    (2, "Which city is called the Pink City?", "Jaipur", ["Jodhpur", "Udaipur", "Agra"]),
    (2, "The Taj Mahal is in which city?", "Agra", ["Delhi", "Jaipur", "Lucknow"]),
    (2, "Which is the national aquatic animal of India?", "Ganges river dolphin", ["Crocodile", "Whale", "Turtle"]),
    (3, "Who was known as the Iron Man of India?", "Sardar Vallabhbhai Patel", ["Subhas Chandra Bose", "Bhagat Singh", "Lal Bahadur Shastri"]),
    (3, "Who was the first Indian to travel to space?", "Rakesh Sharma", ["Kalpana Chawla", "Sunita Williams", "Vikram Sarabhai"]),
    (3, "Which river is called the Dakshin Ganga?", "Godavari", ["Kaveri", "Krishna", "Narmada"]),
    (3, "Who is known as the Missile Man of India?", "A. P. J. Abdul Kalam", ["Homi Bhabha", "C. V. Raman", "Vikram Sarabhai"]),
    (3, "Which Indian scientist won the Nobel Prize for Physics in 1930?", "C. V. Raman", ["Jagadish Chandra Bose", "Homi Bhabha", "S. N. Bose"]),
    (3, "Which state is the largest producer of tea in India?", "Assam", ["Kerala", "Punjab", "Gujarat"]),
    (4, "How many members can the Rajya Sabha have at most?", "250", ["545", "300", "100"]),
    (4, "Who was the first woman Prime Minister of India?", "Indira Gandhi", ["Sarojini Naidu", "Pratibha Patil", "Sucheta Kriplani"]),
    (4, "The Jallianwala Bagh massacre happened in which year?", "1919", ["1857", "1942", "1930"]),
    (4, "Which Five-Year Plan began in 1951?", "The First", ["The Second", "The Third", "The Fifth"]),
    (4, "Which Mughal emperor built the Red Fort in Delhi?", "Shah Jahan", ["Akbar", "Babur", "Aurangzeb"]),
    (4, "Who founded the Maurya Empire?", "Chandragupta Maurya", ["Ashoka", "Bindusara", "Samudragupta"]),
    (4, "The Constitution of India came into force in which year?", "1950", ["1947", "1949", "1952"]),
]
SEQUENCES += [
    (0, "Smallest to biggest", ["\U0001F95A", "\U0001F34E", "\U0001F349", "\U0001F418"]),
    (0, "Morning to night", ["\U0001F305", "☀️", "\U0001F307", "\U0001F319"]),
    (1, "Frog life cycle", ["Egg", "Tadpole", "Froglet", "Frog"]),
    (1, "Making tea", ["Boil water", "Add tea leaves", "Add milk", "Pour in a cup"]),
    (1, "Getting ready for school", ["Wake up", "Brush teeth", "Have breakfast", "Go to school"]),
    (2, "Seasons in India, from March", ["Summer", "Monsoon", "Autumn", "Winter"]),
    (2, "Smallest to biggest", ["Village", "Town", "City", "State"]),
    (2, "Chicken life cycle", ["Egg", "Chick", "Young hen", "Hen"]),
    (3, "Planets: Mars outward", ["Mars", "Jupiter", "Saturn", "Uranus"]),
    (3, "Layers of the Earth, outside in", ["Crust", "Mantle", "Outer core", "Inner core"]),
    (3, "A bill that starts in the Lok Sabha", ["Bill drafted", "Passed by Lok Sabha", "Passed by Rajya Sabha", "President's assent"]),
    (4, "Mughal emperors, earliest first", ["Babur", "Humayun", "Akbar", "Jahangir"]),
    (4, "Blood flow from the body", ["Right atrium", "Right ventricle", "Lungs", "Left atrium"]),
    (5, "Mitosis stages", ["Prophase", "Metaphase", "Anaphase", "Telophase"]),
    (5, "Electron shells, first fills first", ["K", "L", "M", "N"]),
]
ELEMENTS += [("Argon", "Ar"), ("Fluorine", "F"), ("Lithium", "Li"), ("Boron", "B"), ("Beryllium", "Be"),
             ("Manganese", "Mn"), ("Nickel", "Ni"), ("Chromium", "Cr"), ("Platinum", "Pt"), ("Uranium", "U"),
             ("Bromine", "Br"), ("Barium", "Ba"), ("Cobalt", "Co"), ("Titanium", "Ti")]
UNITS += [("work", "joule"), ("capacitance", "farad"), ("luminous intensity", "candela"), ("magnetic flux", "weber"),
          ("time", "second"), ("length", "metre")]
FORMULAS += [("Acceleration", "change in velocity ÷ time"), ("Kinetic energy", "½ × m × v²"),
             ("Potential energy", "m × g × h"), ("Electric power", "V × I"), ("Weight", "mass × g"),
             ("Charge", "current × time")]
RHYMES += [("moon", ["spoon", "soon", "noon"], ["star", "milk", "tree"]), ("hen", ["pen", "ten", "men"], ["cat", "bus", "sun"]),
           ("ball", ["tall", "wall", "call"], ["bed", "kite", "fish"]), ("fish", ["dish", "wish"], ["cake", "door", "pen"]),
           ("rain", ["train", "brain", "chain"], ["cloud", "sun", "box"]), ("bear", ["chair", "pear", "hair"], ["lion", "milk", "toy"]),
           ("king", ["ring", "sing", "swing"], ["queen", "crown", "cat"]), ("sock", ["clock", "rock", "lock"], ["shoe", "sun", "bag"]),
           ("mouse", ["house", "blouse"], ["cheese", "cat", "tree"]), ("boat", ["goat", "coat", "float"], ["ship", "sea", "fish"])]

# ------------------------------------------------------ Liza as host
HOST = {
    "intro": ["Let's go, {name}! I picked these just for you.", "Ready, {name}? Show me what you know!",
              "Game time, {name}! Let's see how many you can get.", "Here we go, {name}! Some of these are tricky.",
              "Ooh, I love this game, {name}. Let's play!", "Okay {name}, eyes on the screen... go!"],
    "praise": ["Yes!", "Brilliant!", "Nailed it!", "Super!", "You got it!", "Wow, well done!", "Correct!",
               "Fantastic!", "That's right!", "Awesome!"],
    "streak": ["Three in a row, {name}! You're on fire!", "Another one! Unstoppable!", "Wow, what a streak!",
               "You're flying, {name}!"],
    "oops": ["Hmm, not that one. Try again!", "Close! Have another go.", "Oops! Look again.",
             "Not quite, {name}. You can do it!", "Try a different one!"],
    "lucky": ["Lucky question! Double points!", "Ooh, a lucky star! This one counts twice."],
    "boss": ["Boss question! This one's harder. Ready?", "Final boss, {name}! Show me your best!"],
    "clock": ["Beat the clock this time! Quick!", "We're racing the clock, {name}!"],
}


def host_lines(name, rng):
    """A shuffled set of her lines for one round, with the child's name in."""
    name = (name or "friend").split()[0]
    return {kind: [line.format(name=name) for line in rng.sample(lines, len(lines))]
            for kind, lines in HOST.items()}


HINT_SYSTEM = (
    "You are Liza, a warm friend who teaches children. A child is stuck on a question in a learning "
    "game. Give ONE short hint, at their class level, that helps them think their way there -- a "
    "small nudge, like a good teacher would give. Never say the answer, which option it is, or "
    "describe the answer so exactly that it gives it away. Plain text only: no markdown, no emojis.")


# After two wrong taps she asks instead of tells (Khanmigo, LearnLM): one
# question that walks the child a step closer, spoken aloud.
GUIDE_SYSTEM = (
    "You are Liza, a warm friend who teaches children. A child has tapped two wrong answers to a "
    "question in a learning game. Ask them ONE short guiding question, at their class level, that "
    "makes them think one step closer to the answer -- the way a patient teacher would. Start with a "
    "kind word, then the question. Under 25 words. Ask about HOW to work it out or what they already "
    "know; never do the working for them, never give a sum or fact that ends in the answer, never say "
    "the answer or which option it is, and never its first letter or a fact that only the answer has. "
    "Do not mention the wrong answers as wrong again. No pet names. "
    "Good: 'Nice try! If you start at 8 and count on 7 more on your fingers, where do you land?' "
    "Bad: 'What is 7 plus 7, then add one?' (that does the sum for them). "
    "Plain text only: no markdown, no emojis.")


def hint_messages(prompt, options, class_value, picture=None, guide=False, tried=()):
    shown = f" (shown: {picture})" if picture else ""
    tried_line = f"\nThey tried: {', '.join(tried)}" if tried else ""
    return [{"role": "system", "content": GUIDE_SYSTEM if guide else HINT_SYSTEM},
            {"role": "user", "content": f"Class: {class_value}. Question: {prompt}{shown}\n"
                                        f"Choices: {', '.join(options or [])}{tried_line}"}]


# ======================================================================
# New kinds of game (Dec 2026): Spelling Bee, Guess What I'm Thinking,
# Who Am I? riddles, Story Quest, Liza's Mystery Mix -- and stickers.
# The AI-written ones (question_ai) come from pools the host app keeps;
# AI_POOL(kind, band) -> [items] is set by the device / website. With no
# pool (or no internet) the small banks below still make a round.
# ======================================================================
AI_POOL = None          # set by the host: (kind, band) -> list of question_ai items
AI_KINDS = ("facts", "blank", "odd", "india", "mix", "riddle", "story", "rescue")


def ai_items(kind, band):
    try:
        return list(AI_POOL(kind, band)) if AI_POOL else []
    except Exception as exc:
        print(f"[GAMES] AI pool {kind}/{band} unreadable ({exc}).", flush=True)
        return []


def ai_question(item, rng):
    """A question_ai choice/riddle item as a round question."""
    q = _q(" ".join(item["clues"]) if "clues" in item else item["prompt"], item["answer"], item["wrong"])
    if item.get("clues"):
        q["prompt"], q["clues"] = "Who or what am I?", item["clues"]
    if item.get("why"):
        q["why"] = item["why"]
    rng.shuffle(q["options"])
    return q


# ----- Spelling Bee: she says the word, they spell it -----
BEE_WORDS = {
    1: "cat dog sun hat cup bus pen bed egg fan map box red six ten jam leg pig net rat bat fox hen".split(),
    2: ("apple happy water green house plant sleep table chair smile train paper river cloud "
        "tiger mango juice horse queen") .split(),
    3: [w for b2, w, _x in SPELLINGS if b2 in (1, 2)] + "kitchen picture morning balloon thunder".split(),
    4: [w for b2, w, _x in SPELLINGS if b2 in (2, 3)] + "science journey village festival triangle".split(),
    5: [w for b2, w, _x in SPELLINGS if b2 in (3, 4)] + "photosynthesis democracy parallel ecosystem".split(),
}


def bee_round(b, level, rng):
    pool = BEE_WORDS[max(1, min(b, 5))] + (BEE_WORDS[min(b + 1, 5)] if level >= 4 else [])
    words = rng.sample(pool, 5)
    return {"engine": "bee", "words": [{"word": w.upper(), "say": w} for w in words]}


# ----- Guess What I'm Thinking: yes/no questions, then guess -----
ANIMAL_TRAITS = ["feathers", "fur", "fly", "four_legs", "eggs", "big"]
ANIMAL_QUESTIONS = {"feathers": "Does it have feathers?", "fur": "Does it have fur?", "fly": "Can it fly?",
                    "four_legs": "Does it have four legs?", "eggs": "Does it lay eggs?",
                    "big": "Is it bigger than you?"}
ANIMALS = [  # name, picture, feathers fur fly four_legs eggs big
    ("dog", "\U0001F415", 0, 1, 0, 1, 0, 0), ("cow", "\U0001F404", 0, 1, 0, 1, 0, 1),
    ("elephant", "\U0001F418", 0, 0, 0, 1, 0, 1), ("lion", "\U0001F981", 0, 1, 0, 1, 0, 1),
    ("rabbit", "\U0001F407", 0, 1, 0, 1, 0, 0), ("fish", "\U0001F41F", 0, 0, 0, 0, 1, 0),
    ("whale", "\U0001F40B", 0, 0, 0, 0, 0, 1), ("parrot", "\U0001F99C", 1, 0, 1, 0, 1, 0),
    ("penguin", "\U0001F427", 1, 0, 0, 0, 1, 0), ("frog", "\U0001F438", 0, 0, 0, 1, 1, 0),
    ("snake", "\U0001F40D", 0, 0, 0, 0, 1, 0), ("crocodile", "\U0001F40A", 0, 0, 0, 1, 1, 1),
    ("butterfly", "\U0001F98B", 0, 0, 1, 0, 1, 0), ("ostrich", "\U0001F426", 1, 0, 0, 0, 1, 1),
]
ELEMENT_TRAITS = ["metal", "gas", "liquid", "noble", "light"]
ELEMENT_QUESTIONS = {"metal": "Is it a metal?", "gas": "Is it a gas at room temperature?",
                     "liquid": "Is it a liquid at room temperature?", "noble": "Is it a noble gas?",
                     "light": "Is its atomic number 20 or less?"}
ELEMENT_CARDS = [  # name, symbol, metal gas liquid noble light
    ("Hydrogen", "H", 0, 1, 0, 0, 1), ("Helium", "He", 0, 1, 0, 1, 1), ("Carbon", "C", 0, 0, 0, 0, 1),
    ("Oxygen", "O", 0, 1, 0, 0, 1), ("Neon", "Ne", 0, 1, 0, 1, 1), ("Sodium", "Na", 1, 0, 0, 0, 1),
    ("Chlorine", "Cl", 0, 1, 0, 0, 1), ("Argon", "Ar", 0, 1, 0, 1, 1), ("Iron", "Fe", 1, 0, 0, 0, 0),
    ("Copper", "Cu", 1, 0, 0, 0, 0), ("Mercury", "Hg", 1, 0, 1, 0, 0), ("Bromine", "Br", 0, 0, 1, 0, 0),
    ("Krypton", "Kr", 0, 1, 0, 1, 0), ("Sulphur", "S", 0, 0, 0, 0, 1), ("Gold", "Au", 1, 0, 0, 0, 0),
]


def guess_round(b, level, rng):
    """Three puzzles. Each: up to 8 cards, all different on the traits, one secret."""
    if b <= 3:
        table, traits, questions = [(n, p, dict(zip(ANIMAL_TRAITS, t))) for n, p, *t in ANIMALS], ANIMAL_TRAITS, ANIMAL_QUESTIONS
    else:
        table, traits, questions = [(n, s2, dict(zip(ELEMENT_TRAITS, t))) for n, s2, *t in ELEMENT_CARDS], ELEMENT_TRAITS, ELEMENT_QUESTIONS
    puzzles = []
    for _ in range(3):
        cards, shapes = [], set()
        for name, picture, has in rng.sample(table, len(table)):
            shape = tuple(has[t] for t in traits)
            if shape not in shapes:
                shapes.add(shape)
                cards.append({"name": name, "picture": picture, "traits": has})
            if len(cards) == 6 + min(level, 2):
                break
        secret = rng.randrange(len(cards))
        puzzles.append({"cards": cards, "secret": secret, "secret_name": cards[secret]["name"],
                        "questions": [{"trait": t, "text": questions[t]} for t in traits]})
    return {"engine": "guess", "puzzles": puzzles}


# ----- Who Am I? riddles (AI pool + this bank) -----
RIDDLES = [
    (0, ["I say moo.", "I live on a farm.", "I give you milk."], "\U0001F404", ["\U0001F415", "\U0001F414", "\U0001F418"]),
    (0, ["I am yellow.", "Monkeys love me.", "You peel me before you eat me."], "\U0001F34C", ["\U0001F34E", "\U0001F347", "\U0001F955"]),
    (0, ["I shine in the day.", "I am very hot.", "I make the sky bright."], "☀️", ["\U0001F319", "⭐", "☁️"]),
    (0, ["I have a long trunk.", "I am very big.", "I have big flappy ears."], "\U0001F418", ["\U0001F981", "\U0001F42E", "\U0001F992"]),
    (0, ["I have wheels.", "I carry many children.", "I take you to school."], "\U0001F68C", ["\U0001F6B2", "✈️", "\U0001F6A2"]),
    (1, ["I have hands but cannot clap.", "I have a face.", "I tell you the time."], "Clock", ["Doll", "Mirror", "Book"]),
    (1, ["I am full of keys but open no doors.", "You press me.", "I make music."], "Piano", ["Lock", "Box", "Car"]),
    (1, ["I fall from the sky.", "Plants love me.", "I come with clouds."], "Rain", ["Snow", "Wind", "Sun"]),
    (2, ["I have a neck but no head.", "I hold water.", "You drink from me."], "Bottle", ["Shirt", "Giraffe", "Spoon"]),
    (2, ["I am the biggest planet.", "I have a Great Red Spot.", "I come after Mars."], "Jupiter", ["Saturn", "Earth", "Venus"]),
    (3, ["I make food from sunlight.", "I am green.", "I am in a leaf."], "Chlorophyll", ["Root", "Oxygen", "Pollen"]),
    (3, ["I am the powerhouse of the cell.", "I release energy.", "I start with M."], "Mitochondria", ["Nucleus", "Ribosome", "Vacuole"]),
    (4, ["I am the most common gas in the air.", "I make up about 78% of it.", "My symbol is N."], "Nitrogen", ["Oxygen", "Carbon dioxide", "Argon"]),
    (4, ["I wrote the Gitanjali.", "I won a Nobel Prize in 1913.", "I wrote Jana Gana Mana."], "Rabindranath Tagore", ["Premchand", "Sarojini Naidu", "Kabir"]),
]


def riddle_round(b, level, rng):
    near = [r for r in RIDDLES if b - 1 <= r[0] <= b]
    top = max(r[0] for r in RIDDLES if r[0] <= b)      # older classes: the hardest there are
    bank = [{"clues": c, "answer": a, "wrong": w} for b2, c, a, w in (near or [r for r in RIDDLES if r[0] >= top - 1])]
    pool = bank + ai_items("riddle", b)
    picked = rng.sample(pool, min(6, len(pool)))
    questions = [ai_question(item, rng) for item in picked]
    for q in questions:
        q["points"] = 3          # three points with one clue, two with two, one with all
    return {"engine": "choice", "questions": questions}


# ----- Story Quest (AI pool; these if there is none) -----
STORIES = [
    (0, {"title": "Moti's Picnic", "ending": "Moti and his friends had the best picnic ever. The end!", "scenes": [
        {"text": "Moti the puppy packed a basket for a picnic.", "prompt": "Moti packs 2 apples and 1 more. How many apples?",
         "answer": "3", "wrong": ["2", "4"]},
        {"text": "On the way, Moti saw a bird in a tree.", "prompt": "What does a bird use to fly?",
         "answer": "Wings", "wrong": ["Legs", "Tail"]},
        {"text": "At the park, the grass was soft and green.", "prompt": "What colour is grass?",
         "answer": "Green", "wrong": ["Blue", "Red"]},
        {"text": "Moti shared his food with a hungry squirrel.", "prompt": "Sharing with others is...",
         "answer": "Kind", "wrong": ["Rude", "Silly"]}]}),
    (2, {"title": "The Jungle Map", "ending": "Riya found the old temple and the treasure: a library full of books!", "scenes": [
        {"text": "Riya found an old map with a compass drawn on it.", "prompt": "Which direction does the Sun rise in?",
         "answer": "East", "wrong": ["West", "North"]},
        {"text": "The path crossed a stream. Riya counted 4 stepping stones on each of 3 rows.",
         "prompt": "How many stones in all?", "answer": "12", "wrong": ["7", "10"]},
        {"text": "A tall tree blocked the way, with roots deep in the ground.", "prompt": "What do roots take in for the plant?",
         "answer": "Water", "wrong": ["Sunlight", "Smoke"]},
        {"text": "At the temple door, a riddle was carved: 'I am the opposite of ancient.'", "prompt": "What is the answer?",
         "answer": "Modern", "wrong": ["Old", "Broken"]}]}),
    (4, {"title": "Mission to the Moon Base", "ending": "Kabir docked safely at the Moon base. Mission complete!", "scenes": [
        {"text": "Kabir's rocket left Earth's atmosphere.", "prompt": "Which force pulls the rocket back towards Earth?",
         "answer": "Gravity", "wrong": ["Friction", "Magnetism"]},
        {"text": "The fuel gauge showed 3/4 of a tank, and the trip needs half.", "prompt": "How much fuel is left after the trip?",
         "answer": "1/4", "wrong": ["1/2", "3/8"]},
        {"text": "Outside, it was silent: no sound at all.", "prompt": "Why is space silent?",
         "answer": "Sound cannot travel through a vacuum", "wrong": ["It is too cold", "There is no light"]},
        {"text": "The Moon base needed oxygen for the crew.", "prompt": "What is the chemical symbol for oxygen?",
         "answer": "O", "wrong": ["Ox", "Og"]}]}),
]


def story_round(b, level, rng):
    pool = ai_items("story", b) or [st for b2, st in STORIES if b2 <= b] or [STORIES[0][1]]
    story = dict(rng.choice(pool))
    scenes = []
    for scene in story["scenes"]:
        q = _q(scene["prompt"], scene["answer"], scene["wrong"])
        rng.shuffle(q["options"])
        scenes.append({**q, "text": scene["text"]})
    return {"engine": "story", "stories": [{"title": story["title"], "scenes": scenes, "ending": story["ending"]}]}


# ----- Liza's Mystery Mix: her own questions across subjects -----
def mix_round(b, level, rng):
    pool = [ai_question(i, rng) for i in ai_items("mix", b)]
    if len(pool) < QUESTIONS:      # no pool yet: borrow from the other games
        for key in ("odd", "india", "blank", "pattern"):
            if b in EXTRA[key][4]:
                pool += EXTRA[key][5](b, level, rng)["questions"]
    return {"engine": "choice", "questions": rng.sample(pool, min(QUESTIONS, len(pool)))}


# ----- Tug of War: race Liza; each right answer pulls the rope your way -----
# (A Grade 1 classroom tug-of-war, LinkedIn 2026, made one-child: Liza is the
# other team, and her speed is the level.)
TUG_QUESTIONS = 14
TUG_WIN = 5           # rope this far your way (or hers) ends the game
TUG_LIZA_S = {1: 12.0, 2: 10.0, 3: 8.0, 4: 6.5, 5: 5.0}     # her thinking time per question


def tug_round(b, level, rng):
    import games      # games imports this module; by now both are loaded
    questions, seen = [], set()
    while len(questions) < TUG_QUESTIONS:
        if b >= 4 and rng.random() < 0.5:
            q = rng.choice(equation_round(b, level, rng)["questions"])
        else:
            question, answer = games._pop_question(min(b, 3), level, rng)
            q = _q(question, answer, games._near(answer, rng, 3))
        if q["prompt"] in seen or len(q["options"]) < 3:
            continue
        seen.add(q["prompt"])
        questions.append(q)
    return {"engine": "tug", "theme": "tug", "questions": questions, "win": TUG_WIN,
            "liza_s": TUG_LIZA_S[max(1, min(5, level))] + (4 if b == 0 else 0)}


# ----- Rocket Race and Boat Race: the tug engine as a race (duel_scene.py draws them) -----
# (Race-to-the-finish maths and word games, as on education.com and the racing
# apps, made one-child: Liza is the other racer. First to RACE_WIN wins.)
RACE_WIN = 6
RACE_BANKS = {"rocket": ("odd", "elements", "units", "capitals", "india", "shapes", "colours"),
              "boat": ("spell", "blank", "opposites", "rhyme", "pattern", "shapes")}


def _race_round(theme):
    def make_race(b, level, rng):
        pool, seen = [], set()
        for key in RACE_BANKS[theme]:
            if key in EXTRA and b in EXTRA[key][4]:
                for q in EXTRA[key][5](b, level, rng).get("questions") or []:
                    if q["prompt"] not in seen and q["answer"] in q["options"] and len(q["prompt"]) <= 70:
                        seen.add(q["prompt"])
                        pool.append(q)
        rng.shuffle(pool)
        # Long questions are read before answering: she waits a little longer for them.
        return {"engine": "tug", "theme": theme, "questions": pool[:TUG_QUESTIONS], "win": RACE_WIN,
                "liza_s": TUG_LIZA_S[max(1, min(5, level))] + (4 if b == 0 else 2)}
    return make_race


# ----- Word Rescue: a clue, a word to fill in, balloons as lives -----
# (Hangman made gentle: a wrong letter pops a balloon; the basket lands softly.)
RESCUE_WORDS = {
    # band: [(category, clue, WORD)]
    1: [("Animal", "It says moo and gives us milk", "COW"), ("Animal", "The king of the jungle", "LION"),
        ("Fruit", "A yellow fruit monkeys love", "BANANA"), ("Body", "You see with these", "EYES"),
        ("Weather", "Water that falls from the clouds", "RAIN"), ("Sky", "It shines all day and keeps us warm", "SUN"),
        ("Sky", "It shines at night and changes its shape", "MOON"), ("Home", "You sleep on it at night", "BED"),
        ("Animal", "A big grey animal with a long trunk", "ELEPHANT"), ("Colour", "The colour of grass", "GREEN"),
        ("Number", "The number after nine", "TEN"), ("Plant", "The part of a plant under the ground", "ROOT"),
        ("Food", "White grains we eat with dal", "RICE"), ("School", "You write and draw with it", "PENCIL"),
        ("Bird", "Our national bird, with colourful feathers", "PEACOCK")],
    2: [("Plant", "The green part of a plant that makes its food", "LEAF"),
        ("Science", "The gas we breathe in to stay alive", "OXYGEN"), ("Space", "The planet we live on", "EARTH"),
        ("Space", "The biggest planet in our solar system", "JUPITER"), ("Shape", "A shape with three sides", "TRIANGLE"),
        ("Maths", "Ten tens make one of these", "HUNDRED"),
        ("Grammar", "A word that names a person, place or thing", "NOUN"),
        ("Grammar", "A word for an action, like run or jump", "VERB"), ("India", "The holy river that flows past Varanasi", "GANGA"),
        ("Science", "Water when it freezes", "ICE"), ("Body", "The organ that pumps blood", "HEART"),
        ("Animal", "An animal that eats only plants", "HERBIVORE"), ("India", "Our national animal", "TIGER"),
        ("Science", "Water turning into vapour when it is heated", "EVAPORATION")],
    3: [("Biology", "The green pigment in leaves that traps sunlight", "CHLOROPHYLL"),
        ("Physics", "The force that pulls things towards the Earth", "GRAVITY"), ("Space", "The red planet", "MARS"),
        ("Maths", "A number with exactly two factors, 1 and itself", "PRIME"),
        ("Science", "The study of living things", "BIOLOGY"),
        ("Biology", "Tiny living things seen only under a microscope", "MICROBES"),
        ("Body", "The bones that protect your brain", "SKULL"),
        ("Chemistry", "Sugar fully dissolved in water makes one of these", "SOLUTION"),
        ("Geography", "The layer of air around the Earth", "ATMOSPHERE"),
        ("Geography", "The imaginary line around the middle of the Earth", "EQUATOR"),
        ("Grammar", "A word that describes a noun, like big or red", "ADJECTIVE"),
        ("Biology", "Animals that have a backbone", "VERTEBRATES"),
        ("Science", "Water vapour turning back into drops of water", "CONDENSATION"),
        ("Food", "Rice and bread are rich in this energy food", "CARBOHYDRATE")],
    4: [("Biology", "The tiniest blood vessels, joining arteries to veins", "CAPILLARIES"),
        ("Chemistry", "It turns blue litmus red", "ACID"), ("Chemistry", "It turns red litmus blue", "BASE"),
        ("Physics", "The unit of electric current", "AMPERE"),
        ("Maths", "A whole number that can also be negative", "INTEGER"),
        ("Biology", "Plants losing water through their leaves", "TRANSPIRATION"),
        ("Science", "Fuels made from plants and animals buried for millions of years", "FOSSIL"),
        ("Maths", "A triangle with all three sides equal", "EQUILATERAL"),
        ("Biology", "The part of a cell that controls what it does", "NUCLEUS"),
        ("Biology", "Animals that eat both plants and other animals", "OMNIVORES"),
        ("Civics", "The book of the basic laws of India", "CONSTITUTION"),
        ("Physics", "The force that slows things sliding over a surface", "FRICTION"),
        ("Physics", "Distance travelled in one unit of time", "SPEED")],
    5: [("Biology", "The powerhouse of the cell", "MITOCHONDRIA"), ("Physics", "The SI unit of force", "NEWTON"),
        ("Chemistry", "Particles in the nucleus with no charge", "NEUTRONS"),
        ("Physics", "Light bending as it goes from one medium into another", "REFRACTION"),
        ("Biology", "The protein in red blood cells that carries oxygen", "HAEMOGLOBIN"),
        ("Maths", "A polynomial of degree two", "QUADRATIC"),
        ("Chemistry", "Atoms of one element with different mass numbers", "ISOTOPES"),
        ("Biology", "The pancreas hormone that controls blood sugar", "INSULIN"),
        ("Physics", "Energy stored because of position or shape", "POTENTIAL"),
        ("Chemistry", "Gain of oxygen or loss of hydrogen", "OXIDATION"),
        ("Physics", "A lens that is thicker in the middle", "CONVEX"),
        ("Biology", "Water moving through a membrane to the stronger solution", "OSMOSIS")],
    6: [("Physics", "The rate of change of velocity", "ACCELERATION"),
        ("Physics", "The SI unit of electric charge", "COULOMB"),
        ("Biology", "The organelle where photosynthesis happens", "CHLOROPLAST"),
        ("Maths", "The instantaneous rate of change of a function", "DERIVATIVE"),
        ("Physics", "The SI unit of inductance", "HENRY"), ("Biology", "Proteins that speed up reactions in the body", "ENZYMES"),
        ("Chemistry", "A bond made by atoms sharing electrons", "COVALENT"),
        ("Chemistry", "Heat taken in or given out at constant pressure", "ENTHALPY"),
        ("Biology", "The study of how traits are passed on", "GENETICS"),
        ("Physics", "What opposes the flow of current in a circuit", "RESISTANCE"),
        ("Chemistry", "Moles of solute in one litre of solution", "MOLARITY"),
        ("Biology", "The copying of DNA before a cell divides", "REPLICATION")],
}
RESCUE_PER_ROUND = 5
RESCUE_LIVES = {1: 8, 2: 7, 3: 6, 4: 5, 5: 4}     # balloons: fewer as the level climbs


def rescue_round(b, level, rng):
    b = max(1, min(6, b))
    pool = [{"word": i["word"], "clue": i["clue"], "category": i.get("category", "Word")}
            for i in ai_items("rescue", b)]
    bank = [{"word": w, "clue": c, "category": cat} for cat, c, w in RESCUE_WORDS[b]]
    # Her own words when the pool has them, the bank's as well, so a round is never short.
    picks = rng.sample(pool, min(len(pool), 3)) if pool else []
    have = {p["word"] for p in picks}
    picks += rng.sample([w for w in bank if w["word"] not in have], RESCUE_PER_ROUND - len(picks))
    rng.shuffle(picks)
    level = max(1, min(5, level))
    # Easy levels give a start: the first and last letters (1), the first (2).
    return {"engine": "rescue", "words": picks, "lives": RESCUE_LIVES[level], "reveal": {1: 2, 2: 1}.get(level, 0)}


# ----- Make a Game: any topic the child names -----
MAKE_TOPICS = {
    1: ["Animals", "Fruits", "Our body", "Birds", "Space", "Festivals", "Water", "Trees", "Insects", "Colours"],
    2: ["Solar system", "Plants", "Dinosaurs", "Indian rivers", "Weather", "Food and health", "Oceans",
        "Volcanoes", "Our senses", "Wild animals"],
    3: ["Photosynthesis", "Ancient India", "Fractions", "Human skeleton", "Rainforests", "Magnets", "Space travel",
        "Mountains of India", "Inventions", "The water cycle"],
    4: ["Acids and bases", "The Mughals", "Electricity", "Cells", "Climate change", "Indian constitution",
        "Light", "Microorganisms", "Volcanoes", "Algebra"],
    5: ["Chemical reactions", "Human heart", "Newton's laws", "Indian freedom struggle", "Atoms", "Ecosystems",
        "Electricity", "Trigonometry", "Genetics", "Carbon"],
    6: ["Thermodynamics", "DNA", "Calculus", "Organic chemistry", "Electromagnetism", "Indian economy",
        "Evolution", "Quantum physics", "Ecology", "Probability"],
}
# Things a game is never made about: say so kindly and offer the chips instead.
RE_TOPIC_NO = re.compile(r"\b(?:kill\w*|murder\w*|gun\w*|bomb\w*|weapon\w*|war|blood|gore|sex\w*|naked|"
                         r"drug\w*|alcohol|beer|wine|smok\w*|cigarette\w*|suicide|horror|ghost\w*|"
                         r"swear\w*|curse\w*|hate)\b", re.I)
# "make a game about volcanoes", "can we play a game on the solar system?",
# "game about dinosaurs please", "quiz me on fractions"
RE_MAKE_GAME = re.compile(r"\b(?:make|create|start|play|give me|have|do)\b[^.?!]{0,20}?\b(?:game|quiz)\b"
                          r"\s+(?:about|on|of|for)\s+(?:the\s+)?([a-z0-9][a-z0-9 '\-]{1,40}?)"
                          r"(?:\s+(?:please|now|liza|for me))*\s*[.?!]*$|"
                          r"\bquiz me\s+(?:about|on)\s+(?:the\s+)?([a-z0-9][a-z0-9 '\-]{1,40}?)"
                          r"(?:\s+(?:please|now|liza))*\s*[.?!]*$", re.I)


def clean_topic(text):
    """A topic a child typed or said, made safe to put in a prompt: letters,
    digits and spaces, at most 40 characters. "" when it is empty or not a
    topic for a children's game."""
    topic = re.sub(r"[^A-Za-z0-9 '\-]", " ", str(text or ""))
    topic = " ".join(topic.split())[:40].strip(" '-")
    if len(topic) < 2 or RE_TOPIC_NO.search(topic):
        return ""
    return topic


def make_game_topic(said):
    """The topic in "make a game about X" (spoken), or None."""
    m = RE_MAKE_GAME.search((said or "").strip())
    if not m:
        return None
    return clean_topic(m.group(1) or m.group(2)) or None


# ----- questions from this class's own choice games (for board games) -----
def class_questions(b, level, rng, n):
    """Up to n plain choice questions from this band's own subject games."""
    out = []
    for key in CLASS_GAMES.get(b, []):
        if key not in EXTRA or EXTRA[key][3] == "liza" or key in ("mix", "fib", "ladders"):
            continue
        try:
            data = EXTRA[key][5](b, level, rng)
        except Exception:
            continue
        if data.get("engine") != "choice":
            continue
        for q in data["questions"]:
            if q.get("clues") or q.get("stack") or len(q["options"]) < 2:
                continue
            if q["options"] != ["<", "=", ">"]:
                rng.shuffle(q["options"])
            out.append(q)
    rng.shuffle(out)
    return out[:n]


# ----- Snakes & Ladders against Liza: answer to roll -----
# Boards of 30; (from, to) pairs. Lists, not dicts: JSON keys would turn into strings.
LADDER_BOARDS = [
    ([(3, 12), (8, 17), (15, 24), (20, 28)], [(14, 5), (22, 11), (26, 16), (29, 19)]),
    ([(2, 13), (9, 18), (16, 25), (21, 29)], [(12, 3), (19, 8), (24, 15), (28, 17)]),
    ([(4, 14), (7, 19), (17, 26), (11, 23)], [(13, 2), (22, 10), (25, 16), (27, 20)]),
]
LIZA_RIGHT = {1: 0.5, 2: 0.6, 3: 0.7, 4: 0.8, 5: 0.9}     # how often Liza answers right


def ladders_round(b, level, rng):
    ladders, snakes = rng.choice(LADDER_BOARDS)
    return {"engine": "board", "questions": class_questions(b, level, rng, 24), "size": 30,
            "ladders": [list(p) for p in ladders], "snakes": [list(p) for p in snakes],
            "liza_right": LIZA_RIGHT[max(1, min(5, level))]}


# ----- Liza Says: watch the pads light up, then tap them back -----
SIMON_PADS = [("Red", "#EF4444", "\U0001F34E"), ("Blue", "#3B82F6", "\U0001F433"),
              ("Green", "#22C55E", "\U0001F438"), ("Yellow", "#EAB308", "\U0001F31F")]


def simon_round(b, level, rng):
    start = 2 + (level >= 3) + (level >= 5) + (b >= 3)
    return {"engine": "simon", "rounds": 6, "start": start,
            "flash_ms": max(380, 820 - 80 * level - 30 * min(b, 4)),
            "seq": [rng.randrange(len(SIMON_PADS)) for _ in range(start + 8)]}


# ----- Hot or Cold: guess Liza's secret number -----
def guessnum_round(b, level, rng):
    high = [10, 20, 50, 100, 100, 100, 1000][b]
    if level >= 4:
        high *= 2
    elif level == 1 and b > 0:
        high //= 2
    import math
    best = math.ceil(math.log2(high))
    return {"engine": "guessnum", "low": 1, "high": high, "best": best, "most": best + (5 if b == 0 else 3),
            "secrets": [rng.randint(1, high) for _ in range(3)]}


def hotness(guess, secret, high):
    """Her answer to a guess: (direction, how warm), e.g. ("Higher", "Warm")."""
    gap = abs(guess - secret) / high
    warmth = "Very hot" if gap <= 0.05 else "Warm" if gap <= 0.15 else "Cool" if gap <= 0.35 else "Cold"
    return ("Higher" if guess < secret else "Lower", warmth)


# ----- Spot the Fib: two (or three) true facts and one she made up -----
def fib_round(b, level, rng):
    top = 1 if b <= 2 else 3 if b <= 4 else 5
    pool = [(i["text"], i["true"]) for i in ai_items("facts", b)]
    pool += [(s, t) for fb, s, t in FACTS if fb == top or (level <= 2 and fb == top - 2)]
    trues = list(dict.fromkeys(s for s, t in pool if t))
    fibs = list(dict.fromkeys(s for s, t in pool if not t))
    rng.shuffle(trues)
    rng.shuffle(fibs)
    n_true = 2 if level <= 2 else 3
    questions = []
    for fib in fibs:
        if len(questions) == QUESTIONS or len(trues) < n_true:
            break
        q = _q(f"{'Two' if n_true == 2 else 'Three'} of these are true. Which one is Liza's fib?", fib,
               [trues.pop() for _ in range(n_true)])
        q["stack"] = True       # long sentences: one per row
        questions.append(q)
    return {"engine": "choice", "questions": questions}


# ----- stickers: a surprise after every round -----
STICKERS = {
    "common": list("\U0001F436\U0001F431\U0001F430\U0001F43C\U0001F981\U0001F42F\U0001F438\U0001F422\U0001F41D\U0001F98B"
                   "\U0001F34E\U0001F353\U0001F349\U0001F369\U0001F366⚽\U0001F3C0\U0001F388\U0001F680⭐"),
    "rare": list("\U0001F984\U0001F409\U0001F996\U0001F99A\U0001F308\U0001F320\U0001F3C6\U0001F48E\U0001F451\U0001F52D"),
    "legendary": list("\U0001F31F\U0001F9DA\U0001F9DE\U0001F3F0\U0001FA90"),
}


def draw_sticker(rng, stars=1):
    """A random sticker; three-star rounds have a better chance at a rare one."""
    roll = rng.random()
    rarity = "legendary" if roll < 0.03 + 0.02 * stars else "rare" if roll < 0.22 + 0.06 * stars else "common"
    return {"sticker": rng.choice(STICKERS[rarity]), "rarity": rarity}


# ------------------------------------------------- CT & AI (CBSE, Classes 3-8)
# CBSE's Computational Thinking and AI course from 2026-27: CT puzzles from
# Class 3 (patterns, step-by-step rules, clues, ordering), AI from Class 6.
# Bands: 2 = Class 3-4, 3 = Class 5-6, 4 = Class 7-8.
def _near(answer, rng, n=4, spread=6):
    """n wrong numbers close to answer, as strings."""
    pool = [answer + d for d in range(-spread, spread + 1) if d and answer + d >= 0]
    return [str(x) for x in rng.sample(pool, min(n, len(pool)))]


DIRECTIONS = ["North", "East", "South", "West"]
NAMES = ["Asha", "Ben", "Chetan", "Diya", "Eshan", "Farah", "Gopal", "Hina"]


def _ct_turns(b, level, rng):
    """Algorithm: follow the turns."""
    face = rng.randrange(4)
    start = DIRECTIONS[face]
    moves = rng.choices(["right", "left"] + (["around"] if b >= 3 else []), k=min(5, 2 + level // 2 + max(0, b - 2)))
    for m in moves:
        face = (face + {"right": 1, "left": -1, "around": 2}[m]) % 4
    said = ", ".join("turns around" if m == "around" else f"turns {m}" for m in moves)
    q = _q(f"A robot faces {start}. It {said}. Which way does it face now?", DIRECTIONS[face],
           [d for d in DIRECTIONS if d != DIRECTIONS[face]])
    q["why"] = "Right is a quarter turn clockwise, left is anticlockwise, around is half a turn."
    q["visual"] = {"kind": "robot", "face": DIRECTIONS.index(start), "moves": moves}
    return q


def _ct_hops(b, level, rng):
    """Algorithm: moves on a number line (Class 3-4) or a grid (Class 5+)."""
    steps = 2 + level // 2 + max(0, b - 2)
    if b <= 2:
        at = start = rng.randint(3, 10)
        said, hops, top = [], [], start
        for _ in range(steps):
            n = rng.randint(1, 5)
            if at - n >= 0 and rng.random() < 0.4:
                at -= n
                said.append(f"{n} back")
                hops.append(-n)
            else:
                at += n
                said.append(f"{n} forward")
                hops.append(n)
            top = max(top, at)
        q = _q(f"Mitu stands on step {start}. She hops " + ", then ".join(said) + ". Which step is she on now?",
               str(at), _near(at, rng))
        q["why"] = "Do one hop at a time: forward adds, back takes away."
        q["visual"] = {"kind": "line", "start": start, "hops": hops, "max": max(20, top + 6 - top % 5)}
        return q
    x, y = rng.randint(1, 4), rng.randint(1, 4)
    start, said, moves = (x, y), [], []
    for _ in range(steps):
        way, n = rng.choice(["up", "down", "right", "left"]), rng.randint(1, 3)
        dx, dy = {"up": (0, 1), "down": (0, -1), "right": (1, 0), "left": (-1, 0)}[way]
        if not (0 <= x + dx * n <= 9 and 0 <= y + dy * n <= 9):      # stay on a 10 x 10 grid
            way, dx, dy = {"up": ("down", 0, -1), "down": ("up", 0, 1),
                           "right": ("left", -1, 0), "left": ("right", 1, 0)}[way]
        x, y = x + dx * n, y + dy * n
        said.append(f"{n} {way}")
        moves.append([way, n])
    answer = f"({x}, {y})"
    wrong = {f"({x + a}, {y + c})" for a, c in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (y - x, x - y)]}
    wrong = {w for w in wrong if w != answer and "-" not in w}
    q = _q(f"A robot is on square {start}. It moves " + ", ".join(said) + ". Where is it now?",
           answer, rng.sample(sorted(wrong), min(4, len(wrong))))
    q["why"] = "Right and left change the first number, up and down change the second."
    q["visual"] = {"kind": "grid", "start": list(start), "moves": moves}
    return q


def _ct_machine(b, level, rng):
    """Algorithm: a number machine; an if-then rule from Class 7."""
    if b >= 4 and rng.random() < 0.5:
        n = start = rng.randint(6, 30)
        add = rng.choice([1, 3, 5])
        times = 2 + level // 2
        for _ in range(times):
            n = n // 2 if n % 2 == 0 else n + add
        q = _q(f"Rule: if the number is even, halve it. If it is odd, add {add}. "
               f"Start at {start} and use the rule {times} times. What do you get?", str(n), _near(n, rng))
        q["why"] = "Check even or odd before every step, then use the matching half of the rule."
        q["visual"] = {"kind": "machine", "start": start, "steps": [f"even \u00F72 / odd +{add}"], "times": times}
        return q
    ops = [("add", lambda v, k: v + k), ("take away", lambda v, k: v - k)]
    if b >= 3:
        ops.append(("multiply by", lambda v, k: v * k))
    n = start = rng.randint(2, 9 + 3 * b)
    said, shown = [], []
    for _ in range(2 + (level >= 3) + (b >= 4)):
        name, f = rng.choice(ops)
        k = rng.randint(2, 3) if name == "multiply by" else rng.randint(1, 5 + 2 * b)
        if name == "take away" and n - k < 0:
            name, f = ops[0]
        n = f(n, k)
        said.append(f"{name} {k}")
        shown.append({"add": "+", "take away": "\u2212", "multiply by": "\u00D7"}[name] + str(k))
    q = _q(f"A number machine starts with {start}. It does: " + ", then ".join(said) + ". What comes out?",
           str(n), _near(n, rng))
    q["why"] = "A computer follows the steps in order, one at a time. So do we!"
    q["visual"] = {"kind": "machine", "start": start, "steps": shown}
    return q


def _ct_letters(b, level, rng):
    """Pattern recognition with letters."""
    abc = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    if b >= 3 and rng.random() < 0.5:
        i, gap, seq = rng.randint(0, 4), 1, []
        while len(seq) < 5:                      # the gap grows by one each time
            seq.append(abc[i])
            i, gap = i + gap, gap + 1
        why = "The gap grows by one letter each time."
    else:
        step = rng.randint(1, 2 + (b >= 3) + (level >= 3))
        i = rng.randint(0, 25 - 4 * step)
        seq = [abc[i + step * k] for k in range(5)]
        why = f"Each letter jumps {step} along the alphabet."
    answer = seq[-1]
    k = abc.index(answer)
    wrong = [abc[j] for j in rng.sample([j for j in range(max(0, k - 4), min(26, k + 5)) if j != k], 4)]
    q = _q("What comes next?  " + ", ".join(seq[:-1]) + ", ?", answer, wrong)
    q["why"] = why
    q["visual"] = {"kind": "tiles", "items": seq[:-1] + ["?"]}
    return q


def _ct_twosteps(b, level, rng):
    """Pattern recognition: two changes that take turns (Class 3 asks for 1 or 2 changes)."""
    up, down = rng.randint(2, 4 + b), rng.randint(1, 3)
    n, seq = rng.randint(1, 10), []
    for k in range(7):
        seq.append(n)
        n = n + up if k % 2 == 0 else n - down
    answer = seq[-1]
    q = _q(", ".join(map(str, seq[:-1])) + ", ?   What comes next?", str(answer), _near(answer, rng, spread=4))
    q["why"] = f"It goes add {up}, take away {down}, add {up}, take away {down}..."
    q["visual"] = {"kind": "tiles", "items": [str(v) for v in seq[:-1]] + ["?"]}
    return q


def _ct_clues(b, level, rng):
    """Decomposition: one clue at a time narrows it down."""
    if b <= 2:
        tens, ones = rng.randint(1, 9), rng.randint(0, 9)
        n = 10 * tens + ones
        q = _q(f"I am a 2-digit number. My tens digit is {tens}. My digits add up to {tens + ones}. Who am I?",
               str(n), list(dict.fromkeys(str(x) for x in [10 * ones + tens, n + 1, n - 1, n + 10, n - 10]
                                         if 9 < x < 100 and x != n))[:4])
        q["why"] = "Use the tens clue first, then the clue about the sum finds the ones digit."
        q["visual"] = {"kind": "digits", "places": ["Tens", "Ones"], "known": [str(tens), "?"],
                       "note": f"Digits add up to {tens + ones}"}
        return q
    while True:
        h, t, o = rng.randint(1, 9), rng.randint(0, 9), rng.randint(0, 9)
        if o % 2 == 0 and len({h, t, o}) == 3:
            break
    n = 100 * h + 10 * t + o
    wrong = {100 * h + 10 * o + t, 100 * t + 10 * h + o if t else n + 2, n + 1, n + 9, n - 2, n + 20}
    wrong = [str(x) for x in wrong if x != n and 99 < x < 1000]
    q = _q(f"I am a 3-digit even number. My hundreds digit is {h}. My tens digit is {t}. "
           f"My digits add up to {h + t + o}. Who am I?", str(n), wrong[:4])
    q["why"] = "Break it up: hundreds and tens are given, then the sum finds the ones digit."
    q["visual"] = {"kind": "digits", "places": ["Hundreds", "Tens", "Ones"], "known": [str(h), str(t), "?"],
                   "note": f"Even \u00B7 digits add up to {h + t + o}"}
    return q


def _ct_order(b, level, rng):
    """Ordering from before/after or taller/shorter clues."""
    people = rng.sample(NAMES, 3 if b <= 2 and level <= 2 else 4)
    clues = [f"{people[i]} is taller than {people[i + 1]}." for i in range(len(people) - 1)]
    rng.shuffle(clues)
    ask = rng.choice(["tallest", "shortest"])
    answer = people[0] if ask == "tallest" else people[-1]
    q = _q(" ".join(clues) + f" Who is the {ask}?", answer, [p for p in people if p != answer])
    q["why"] = "Put them in a line from tallest to shortest, one clue at a time."
    q["visual"] = {"kind": "people", "names": rng.sample(people, len(people)), "order": people}
    return q


def _ct_binary(b, level, rng):
    """Class 8: the same number in another number system."""
    n = rng.randint(3, 15 if level <= 2 else 31)
    q = _q(f"Computers count in binary, with only 0 and 1. What is {n:b} in our numbers?", str(n), _near(n, rng))
    q["why"] = "From the right, the places are worth 1, 2, 4, 8, 16. Add the places with a 1."
    q["visual"] = {"kind": "bulbs", "bits": f"{n:b}"}
    return q


def thinker_round(b, level, rng):
    b = max(2, min(b, 5))
    makers = [_ct_turns, _ct_hops, _ct_machine, _ct_letters, _ct_twosteps, _ct_clues, _ct_order]
    if b >= 4:
        makers.append(_ct_binary)
    questions, seen = [], set()
    rng.shuffle(makers)
    while len(questions) < QUESTIONS:
        q = makers[len(questions) % len(makers)](b, level, rng)
        if q["prompt"] not in seen and len(set(q["options"])) == len(q["options"]) >= 3:
            seen.add(q["prompt"])
            questions.append(q)
    return {"engine": "choice", "questions": questions}


# AI, from the Class 6-8 syllabus. (class, prompt, answer, wrong answers, why)
AI_USES = ["A music app that picks songs you may like", "A phone that unlocks when it sees your face",
           "A chatbot that answers questions in your own words", "An app that turns your speech into text",
           "A map app that predicts traffic jams", "An email filter that learns what spam looks like",
           "An app that translates Hindi into English", "A shop website that suggests what to buy next"]
AUTOMATION = ["A street light that comes on at 6 pm every day", "An alarm clock that rings at 6 am",
              "A washing machine running its fixed 40-minute cycle", "A lift that goes to the floor you press",
              "A traffic light that changes every 60 seconds", "A water pump that stops when the tank is full",
              "An automatic door that opens when someone steps near"]
LEARNING_TYPES = [
    ("A model learns from photos labelled 'cat' and 'dog'.", "Supervised"),
    ("A model learns from old exam marks, each labelled 'pass' or 'fail'.", "Supervised"),
    ("A model sorts shoppers into groups by what they buy. Nobody gave it labels.", "Unsupervised"),
    ("A model finds groups of similar songs without being told the groups.", "Unsupervised"),
    ("A game robot gets points for good moves and learns to win.", "Reinforcement"),
    ("A robot dog gets a reward each time it walks without falling.", "Reinforcement"),
]
DATA_TYPES = [("a voice message", "Sound"), ("a selfie", "Image"), ("your maths test marks", "Numbers"),
              ("a WhatsApp chat", "Text"), ("birds singing in a recording", "Sound"), ("an X-ray", "Image"),
              ("the temperature each day", "Numbers"), ("a story in a book", "Text")]
TECHNIQUES = [
    ("Predict tomorrow's temperature from past weather.", "Regression"),
    ("Predict the price of a house from its size.", "Regression"),
    ("Decide if an email is spam or not spam.", "Classification"),
    ("Sort fruit photos into apple or banana.", "Classification"),
    ("Find groups of customers who shop alike, with no labels.", "Clustering"),
    ("Group news stories that are about the same thing.", "Clustering"),
]
DOMAINS = [
    ("A self-driving car spots a stop sign.", "Computer Vision"),
    ("A phone camera finds the faces in a photo.", "Computer Vision"),
    ("A chatbot answers your questions.", "Natural Language Processing"),
    ("An app translates a sign from Tamil to English.", "Natural Language Processing"),
    ("A shop studies its sales to see which month sells most ice cream.", "Data Science"),
    ("Farmers use rainfall records to predict their crop.", "Data Science"),
]
CYCLE = ["Define the problem", "Collect data", "Test AI tools", "Reflect and improve"]
WEAK = ["123456", "password", "aarav2014", "qwerty", "myname", "11111111"]
AI_FACTS = [
    (6, "What is the main difference between AI and automation?", "AI learns from data; automation follows fixed rules",
     ["Automation is always smarter than AI", "AI only works on phones", "There is no difference"],
     "Automation repeats the same rules. AI learns patterns from data and can handle new cases."),
    (6, "What is a digital footprint?", "The trail of everything you do online",
     ["A photo of your foot", "A kind of computer virus", "The size of your phone"],
     "Posts, searches and likes stay online, so think before you share."),
    (6, "A stranger online asks for your home address. What should you do?",
     "Don't share it and tell a trusted adult",
     ["Share it if they seem nice", "Send a photo of your house instead", "Ask them for their address first"],
     "Personal details stay private online. A trusted adult can help."),
    (6, "Which is something humans can do better than today's AI?", "Feel emotions and understand kindness",
     ["Multiply huge numbers fast", "Search millions of pages in a second", "Remember every word of a book"],
     "Machines are fast at data, but feelings, values and common sense are human strengths."),
    (6, "What does an AI need to learn?", "Lots of data", ["A keyboard", "Sleep", "A bigger screen"],
     "AI finds patterns in data. More good data, better learning."),
    (7, "What is bias in AI?", "When AI gives unfair results because of unfair or one-sided data",
     ["When AI runs too slowly", "When AI uses too much battery", "When AI speaks two languages"],
     "If the data leaves some people out, the AI can be unfair to them."),
    (7, "An app trained on adults' photos often fails for children. Why?",
     "Its training data had too few children", ["Children's faces are too small for cameras",
                                                 "Phones do not like children", "The app is too new"],
     "That is bias from the data: the AI never learnt enough about children's faces."),
    (7, "Which chart shows parts of a whole best?", "Pie chart", ["Line graph", "Bar graph", "Table of names"],
     "A pie chart shows how a whole is split into parts."),
    (7, "Which chart shows how something changes over time?", "Line graph", ["Pie chart", "Bar graph", "Venn diagram"],
     "A line graph joins the points in time order, so you see the rise and fall."),
    (7, "Before an app collects your data, what should it ask for?", "Your consent",
     ["Your password", "Your school marks", "Nothing at all"],
     "Informed consent means you know and agree to how your data will be used."),
    (7, "How does AI help doctors?", "It can spot signs of illness in X-rays and scans",
     ["It replaces all hospitals", "It makes medicine taste better", "It cooks food for patients"],
     "AI helps doctors look at scans faster, but doctors still decide."),
    (8, "What is AI ethics?", "Values and rules so AI is made and used responsibly",
     ["A way to make AI faster", "A type of robot", "A computer language"],
     "Ethics means fairness, privacy, safety and taking responsibility."),
    (8, "A video shows a famous person saying something they never said. What could it be?", "A deepfake",
     ["A weather report", "A spreadsheet", "A password"],
     "AI can fake faces and voices. Check trusted sources before you believe or share."),
    (8, "An AI's answer caused a problem. Who should be accountable?", "The people who built and use the AI",
     ["Nobody, because a machine did it", "The computer's keyboard", "Whoever reads the news about it"],
     "Machines don't take responsibility. People who make and use AI do."),
    (8, "How can we make an AI dataset fairer?", "Include data from all kinds of people",
     ["Use only data from one city", "Delete data we don't like", "Use less data"],
     "A fair dataset represents everyone the AI will be used for."),
]


# A picture for each AI example: (emoji shown at once, what to search the web for).
AI_PICTURES = {
    "A music app that picks songs you may like": ("\U0001F3B5\U0001F4F1", "music streaming app on smartphone"),
    "A phone that unlocks when it sees your face": ("\U0001F933\U0001F513", "face unlock smartphone"),
    "A chatbot that answers questions in your own words": ("\U0001F4AC\U0001F916", "chatbot conversation on phone screen"),
    "An app that turns your speech into text": ("\U0001F5E3\uFE0F\U0001F4DD", "voice typing microphone on phone"),
    "A map app that predicts traffic jams": ("\U0001F5FA\uFE0F\U0001F697", "map app showing traffic jam"),
    "An email filter that learns what spam looks like": ("\U0001F4E7\U0001F6AB", "spam email folder"),
    "An app that translates Hindi into English": ("\U0001F524\U0001F310", "translate app on phone"),
    "A shop website that suggests what to buy next": ("\U0001F6D2\U0001F4A1", "online shopping recommendations"),
    "A street light that comes on at 6 pm every day": ("\U0001F4A1\U0001F306", "street light at night"),
    "An alarm clock that rings at 6 am": ("\u23F0", "alarm clock"),
    "A washing machine running its fixed 40-minute cycle": ("\U0001F9FA", "front load washing machine"),
    "A lift that goes to the floor you press": ("\U0001F6D7", "elevator buttons"),
    "A traffic light that changes every 60 seconds": ("\U0001F6A6", "traffic light"),
    "A water pump that stops when the tank is full": ("\U0001F6B0", "water tank on roof"),
    "An automatic door that opens when someone steps near": ("\U0001F6AA", "automatic sliding glass door"),
    "A model learns from photos labelled 'cat' and 'dog'.": ("\U0001F431\U0001F3F7\uFE0F\U0001F436", "cat and dog together"),
    "A model learns from old exam marks, each labelled 'pass' or 'fail'.": ("\U0001F4DD\u2705\u274C", "exam answer sheet marks"),
    "A model sorts shoppers into groups by what they buy. Nobody gave it labels.": ("\U0001F6CD\uFE0F\U0001F465", "shoppers in a supermarket"),
    "A model finds groups of similar songs without being told the groups.": ("\U0001F3B6\U0001F4DA", "music playlist"),
    "A game robot gets points for good moves and learns to win.": ("\U0001F3AE\U0001F3C6", "robot playing chess"),
    "A robot dog gets a reward each time it walks without falling.": ("\U0001F415\U0001F916", "robot dog"),
    "a voice message": ("\U0001F3A4", "voice message on phone"),
    "a selfie": ("\U0001F933", "child taking a selfie"),
    "your maths test marks": ("\U0001F4AF", "maths test paper with marks"),
    "a WhatsApp chat": ("\U0001F4AC", "text chat on smartphone"),
    "birds singing in a recording": ("\U0001F426\U0001F3B5", "bird singing on a branch"),
    "an X-ray": ("\U0001FA7B", "chest x-ray"),
    "the temperature each day": ("\U0001F321\uFE0F", "thermometer weather"),
    "a story in a book": ("\U0001F4D6", "open story book"),
    "Predict tomorrow's temperature from past weather.": ("\U0001F321\uFE0F\U0001F4C8", "weather forecast chart"),
    "Predict the price of a house from its size.": ("\U0001F3E0\U0001F4B0", "house for sale"),
    "Decide if an email is spam or not spam.": ("\U0001F4E7\U0001F6AB", "spam email folder"),
    "Sort fruit photos into apple or banana.": ("\U0001F34E\U0001F34C", "apples and bananas"),
    "Find groups of customers who shop alike, with no labels.": ("\U0001F6D2\U0001F465", "shoppers in a supermarket"),
    "Group news stories that are about the same thing.": ("\U0001F4F0", "newspapers"),
    "A self-driving car spots a stop sign.": ("\U0001F697\U0001F6D1", "self driving car"),
    "A phone camera finds the faces in a photo.": ("\U0001F4F8\U0001F642", "face detection on camera"),
    "A chatbot answers your questions.": ("\U0001F4AC\U0001F916", "chatbot conversation on phone screen"),
    "An app translates a sign from Tamil to English.": ("\U0001FAA7\U0001F524", "translate app on phone"),
    "A shop studies its sales to see which month sells most ice cream.": ("\U0001F366\U0001F4CA", "ice cream shop"),
    "Farmers use rainfall records to predict their crop.": ("\U0001F33E\U0001F327\uFE0F", "indian farmer in a field"),
    "Which is the strongest password?": ("\U0001F510", "padlock"),
    "What is a digital footprint?": ("\U0001F463\U0001F4BB", "footprints"),
    "A stranger online asks for your home address. What should you do?": ("\U0001F6AB\U0001F3E0", "child using laptop with parent"),
    "What does an AI need to learn?": ("\U0001F4CA\U0001F916", "robot reading books"),
    "An app trained on adults' photos often fails for children. Why?": ("\U0001F9D1\U0001F9D2", "face recognition"),
    "Which chart shows parts of a whole best?": ("\U0001F967", None),
    "Which chart shows how something changes over time?": ("\U0001F4C8", None),
    "Before an app collects your data, what should it ask for?": ("\u270B\U0001F4F1", "app permission request on phone"),
    "How does AI help doctors?": ("\U0001FA7A\U0001FA7B", "doctor looking at x-ray"),
    "A video shows a famous person saying something they never said. What could it be?": ("\U0001F3AD\U0001F4F9", None),
    "How can we make an AI dataset fairer?": ("\U0001F30F\U0001F465", "diverse group of children"),
}


def ai_visual(text):
    """The picture for one AI example, or None."""
    emoji, query = AI_PICTURES.get(text, (None, None))
    if not emoji:
        return None
    return {"kind": "photo", "emoji": emoji, "query": query} if query else {"kind": "emoji", "items": [emoji]}

def _ai_pick(prompt, answer, wrong, why, stack=False, about=None):
    q = _q(prompt, answer, wrong)
    q["why"] = why
    visual = ai_visual(about or prompt)
    if visual:
        q["visual"] = visual
    if stack:
        q["stack"] = True       # whole sentences: one per row
    return q


def _ai_question(cls, rng):
    """One AI question for a CBSE class (6, 7 or 8)."""
    kinds = ["uses", "auto", "learning", "data", "password", "fact"]
    if cls >= 7:
        kinds += ["technique", "domain", "fact"]
    if cls >= 8:
        kinds += ["cycle", "fact"]
    kind = rng.choice(kinds)
    if kind == "uses":
        q = _ai_pick("Which one of these uses AI?", rng.choice(AI_USES), rng.sample(AUTOMATION, 3),
                     "It learns from data to decide. The others just follow fixed rules.", stack=True)
        q["option_pictures"] = {o: AI_PICTURES[o][0] for o in q["options"]}
        return q
    if kind == "auto":
        thing = rng.choice(AI_USES + AUTOMATION)
        answer = "AI" if thing in AI_USES else "Automation"
        return _ai_pick(f"{thing}. Is that AI or automation?", answer, ["Automation" if answer == "AI" else "AI"],
                        "AI learns and predicts. Automation repeats the same fixed steps.", about=thing)
    if kind == "learning":
        text, answer = rng.choice(LEARNING_TYPES)
        return _ai_pick(f"{text} Which type of learning is this?", answer,
                        [t for t in ("Supervised", "Unsupervised", "Reinforcement") if t != answer],
                        "Labels: supervised. No labels, find groups: unsupervised. Rewards: reinforcement.", about=text)
    if kind == "data":
        thing, answer = rng.choice(DATA_TYPES)
        return _ai_pick(f"Which type of data is this: {thing}?", answer,
                        [t for t in ("Text", "Numbers", "Image", "Sound") if t != answer],
                        "Data can be text, numbers, images or sound.", about=thing)
    if kind == "password":
        word = rng.choice(["Mango", "River", "Tiger", "Cloud", "Rocket"])
        strong = f"{word}#{rng.choice(['Blue', 'Sun', 'Moon'])}{rng.randint(10, 99)}!"
        return _ai_pick("Which is the strongest password?", strong, rng.sample(WEAK, 3),
                        "Strong passwords are long and mix capitals, small letters, numbers and symbols.")
    if kind == "technique":
        text, answer = rng.choice(TECHNIQUES)
        return _ai_pick(f"{text} Which technique is this?", answer,
                        [t for t in ("Regression", "Classification", "Clustering") if t != answer],
                        "Regression predicts a number, classification picks a group, clustering finds groups.",
                        about=text)
    if kind == "domain":
        text, answer = rng.choice(DOMAINS)
        return _ai_pick(f"{text} Which area of AI is this?", answer,
                        [t for t in ("Computer Vision", "Natural Language Processing", "Data Science")
                         if t != answer],
                        "Seeing is Computer Vision, language is NLP, finding insights in data is Data Science.",
                        about=text)
    if kind == "cycle":
        i = rng.randrange(len(CYCLE))
        if i == 0:
            q = _ai_pick("What is the first stage of an AI project?", CYCLE[0], CYCLE[1:],
                         "First define the problem, then collect data, test AI tools, reflect and improve.")
        else:
            q = _ai_pick(f"In an AI project, what comes after '{CYCLE[i - 1]}'?", CYCLE[i],
                         [c for c in CYCLE if c != CYCLE[i]],
                         "Define the problem, collect data, test AI tools, then reflect and improve.")
        q["visual"] = {"kind": "cycle", "stages": ["?" if j == i else c for j, c in enumerate(CYCLE)]}
        return q
    fact = rng.choice([f for f in AI_FACTS if f[0] <= cls])
    return _ai_pick(fact[1], fact[2], fact[3], fact[4], stack=max(map(len, [fact[2]] + fact[3])) > 24)


def aiwise_round(b, level, rng):
    classes = {3: [6], 4: [6, 7, 7, 8, 8]}.get(max(3, min(b, 5)), [6, 7, 8])
    questions, seen = [], set()
    for _ in range(200):
        if len(questions) == QUESTIONS:
            break
        q = _ai_question(rng.choice(classes), rng)
        if q["prompt"] not in seen:
            seen.add(q["prompt"])
            questions.append(q)
    return {"engine": "choice", "questions": questions}



# ------------------------------------------------- pictures with the words
# Children who cannot read yet learn from the picture beside the word (Mayer's
# multimedia principle). Only plain, unambiguous nouns are listed, so a verb
# like "fly" never turns into a housefly.
_MORE_EMOJI = {
    "sun": "\u2600\uFE0F", "sky": "\U0001F324\uFE0F", "cloud": "\u2601\uFE0F", "rain": "\U0001F327\uFE0F",
    "puddle": "\U0001F4A7", "water": "\U0001F4A7", "river": "\U0001F3DE\uFE0F", "sea": "\U0001F30A",
    "beach": "\U0001F3D6\uFE0F", "mountain": "\u26F0\uFE0F", "snow": "\u2744\uFE0F", "boat": "\u26F5",
    "canoe": "\U0001F6F6", "bicycle": "\U0001F6B2", "cycle": "\U0001F6B2", "kite": "\U0001FA81",
    "ball": "\u26BD", "football": "\u26BD", "cricket": "\U0001F3CF", "school": "\U0001F3EB",
    "garden": "\U0001F33B", "plant": "\U0001FAB4", "plants": "\U0001FAB4", "seed": "\U0001F331",
    "apple": "\U0001F34E", "orange": "\U0001F34A", "grapes": "\U0001F347", "cherry": "\U0001F352",
    "bread": "\U0001F35E", "rice": "\U0001F35A", "mango": "\U0001F96D", "coconut": "\U0001F965",
    "cat": "\U0001F408", "dog": "\U0001F415", "bird": "\U0001F426", "fish": "\U0001F41F",
    "monkey": "\U0001F412", "tiger": "\U0001F405", "lion": "\U0001F981", "elephant": "\U0001F418",
    "rabbit": "\U0001F407", "butterfly": "\U0001F98B", "peacock": "\U0001F99A", "parrot": "\U0001F99C",
    "camel": "\U0001F42B", "squirrel": "\U0001F43F\uFE0F", "ant": "\U0001F41C", "bee": "\U0001F41D",
    "eyes": "\U0001F440", "eye": "\U0001F441\uFE0F", "ear": "\U0001F442", "ears": "\U0001F442",
    "nose": "\U0001F443", "hand": "\u270B", "hands": "\U0001F450", "foot": "\U0001F9B6",
    "feet": "\U0001F9B6", "mouth": "\U0001F444", "tongue": "\U0001F445", "teeth": "\U0001F9B7",
    "tooth": "\U0001F9B7", "leg": "\U0001F9B5", "legs": "\U0001F9B5", "head": "\U0001F5E3\uFE0F",
    "umbrella": "\u2602\uFE0F", "boots": "\U0001F462", "shoes": "\U0001F45F", "hat": "\U0001F452",
    "crayon": "\U0001F58D\uFE0F", "pencil": "\u270F\uFE0F", "scissors": "\u2702\uFE0F",
    "paper": "\U0001F4C4", "bag": "\U0001F392", "clock": "\U0001F570\uFE0F", "bed": "\U0001F6CF\uFE0F",
    "chair": "\U0001FA91", "door": "\U0001F6AA", "window": "\U0001FA9F", "lamp": "\U0001FA94",
    "candle": "\U0001F56F\uFE0F", "phone": "\U0001F4F1", "computer": "\U0001F4BB", "television": "\U0001F4FA",
    "milk": "\U0001F95B", "ice cream": "\U0001F366", "cake": "\U0001F382", "sweets": "\U0001F36C",
    "tea": "\U0001F375", "kitchen": "\U0001F373", "farm": "\U0001F69C", "tractor": "\U0001F69C",
    "bus": "\U0001F68C", "car": "\U0001F697", "auto": "\U0001F6FA", "rickshaw": "\U0001F6FA",
    "night": "\U0001F319", "star": "\u2B50", "stars": "\u2728", "moon": "\U0001F319",
    "leaves": "\U0001F343", "leaf": "\U0001F343", "trees": "\U0001F333", "tree": "\U0001F333",
    "flowers": "\U0001F338", "flower": "\U0001F338", "grass": "\U0001F33F", "mud": "\U0001F7EB",
    "rainbow": "\U0001F308", "wind": "\U0001F32C\uFE0F", "fire": "\U0001F525", "doctor": "\U0001F9D1\u200D\u2695\uFE0F",
    "teacher": "\U0001F9D1\u200D\U0001F3EB", "baby": "\U0001F476", "grandmother": "\U0001F475",
    "grandfather": "\U0001F474", "mother": "\U0001F469", "father": "\U0001F468", "friend": "\U0001F9D2",
    "book": "\U0001F4D6", "books": "\U0001F4DA", "letter": "\u2709\uFE0F", "gift": "\U0001F381",
    "balloon": "\U0001F388", "balloons": "\U0001F388", "drum": "\U0001F941", "music": "\U0001F3B5",
    "song": "\U0001F3B6", "diya": "\U0001FA94", "temple": "\U0001F6D5",
    "one": "1\uFE0F\u20E3", "two": "2\uFE0F\u20E3", "three": "3\uFE0F\u20E3", "four": "4\uFE0F\u20E3",
    "five": "5\uFE0F\u20E3", "six": "6\uFE0F\u20E3", "seven": "7\uFE0F\u20E3", "eight": "8\uFE0F\u20E3",
    "nine": "9\uFE0F\u20E3", "ten": "\U0001F51F",
    "red": "\U0001F534", "blue": "\U0001F535", "green": "\U0001F7E2", "yellow": "\U0001F7E1",
    "purple": "\U0001F7E3", "brown": "\U0001F7E4", "black": "\u26AB", "white": "\u26AA", "pink": "\U0001F338",
    "rectangle": "\U0001F7E9", "oval": "\U0001F95A", "hexagon": "\u2B22",
    "happy": "\U0001F600", "sad": "\U0001F622", "hot": "\U0001F525", "cold": "\U0001F976",
    "big": "\U0001F418", "small": "\U0001F41C", "morning": "\U0001F305", "evening": "\U0001F307",
}
_EMOJI_WORDS = None


def emoji_for(word):
    """A picture for one word or short answer, or None."""
    global _EMOJI_WORDS
    if _EMOJI_WORDS is None:
        import kg_content
        table = {w.lower(): pic for words in kg_content.ALPHABET_WORDS.values() for w, pic in words}
        table.update({name: pic for name, pic, *_ in ANIMALS})
        table.update(SHAPES)
        table.update(_MORE_EMOJI)
        _EMOJI_WORDS = table
    w = re.sub(r"[^a-z \-]", "", str(word).lower()).strip()
    w = re.sub(r"^(a|an|the) ", "", w)
    return _EMOJI_WORDS.get(w) or (_EMOJI_WORDS.get(w[:-1]) if w.endswith("s") else None)


def _is_picture(text):
    return not re.search(r"[A-Za-z0-9\u0900-\u097F]", str(text))


def _scene_emoji(text, avoid, limit=4):
    """Emoji for the nouns in a sentence, in order, leaving out any answer's."""
    out = []
    words = re.findall(r"[a-z]+(?: cream)?", text.lower())
    for w in words:
        e = emoji_for(w)
        if e and e not in avoid and e not in out and w not in ("one", "two", "three", "four", "five", "six",
                                                                  "seven", "eight", "nine", "ten", "big", "small",
                                                                  "hot", "cold", "happy", "sad"):
            out.append(e)
        if len(out) == limit:
            break
    return out


def _option_pictures(options):
    if any(_is_picture(o) for o in options):
        return None
    pics = {o: emoji_for(o) for o in options}
    return pics if all(pics.values()) and len(set(pics.values())) == len(pics) else None


def illustrate(data, b):
    """Pictures for a round: answer pictures where every answer has one, and
    for young classes an emoji scene from the question (never an answer's own
    picture, so it cannot give the answer away). Story scenes also get a drawn
    picture ("scene"), made in the background by pictures.py."""
    young = b <= 2
    for q in data.get("questions") or []:
        if q.get("clues") or not q.get("options"):
            continue
        pics = q.get("option_pictures") or _option_pictures(q["options"])
        if pics:
            q["option_pictures"] = pics
        # Picture answers ("Tap the avocado!") would be given away by a picture of the ask.
        if young and not q.get("visual") and not q.get("picture") and not any(map(_is_picture, q["options"])):
            items = _scene_emoji(q["prompt"], set((pics or {}).values()))
            if items:
                q["visual"] = {"kind": "emoji", "items": items}
    for story in data.get("stories") or []:
        for scene in story.get("scenes") or []:
            options = scene.get("options") or [scene["answer"]] + list(scene.get("wrong") or [])
            pics = _option_pictures(options)
            if pics:
                scene["option_pictures"] = pics
            scene["visual"] = {"kind": "scene", "query": scene_prompt(story, scene["text"], b),
                               "emoji": "".join(_scene_emoji(scene["text"], set((pics or {}).values())))}
    return data



# ------------------------------------------------- reading aloud (Ello-style)
# The child reads the scene to Liza. She waits until they have finished the
# whole page (a long end-of-turn pause, set by the screens), counts a word as
# read when it is near enough (an accent, a dropped ending), and answers
# kindly: never "wrong", at most two words to practise, and when it was hard
# she reads it first so they can read along.
def reading_feedback(text, heard, name=""):
    """{"score": 0..1, "missed": [words], "line": what she says}."""
    import difflib
    words = re.findall(r"[A-Za-z']+", text)
    said = [w.lower().strip("'") for w in re.findall(r"[A-Za-z']+", heard or "")]
    if not said:
        return {"score": 0.0, "missed": [], "line": "I couldn't hear you. Tap the microphone and read when you're ready."}
    plain = [w.lower().strip("'") for w in words]
    matched = set()
    for a, _b, n in difflib.SequenceMatcher(None, plain, said, autojunk=False).get_matching_blocks():
        matched.update(range(a, a + n))
    for i, w in enumerate(plain):          # near enough counts
        if i not in matched and difflib.get_close_matches(w, said, n=1, cutoff=0.72):
            matched.add(i)
    score = len(matched) / max(1, len(plain))
    hard = [words[i] for i in range(len(words)) if i not in matched and len(words[i]) > 3]
    missed = list(dict.fromkeys(hard))[:2]
    who = f", {name}" if name else ""
    if not missed:
        line = f"Wonderful reading{who}! You read every bit of it."
    elif score >= 0.85:
        line = f"Wonderful reading{who}! Just one word to practise: {missed[0]}."
        missed = missed[:1]
    elif score >= 0.55:
        line = (f"Great reading{who}! Let's say this word together: {missed[0]}." if len(missed) == 1 else
                f"Great reading{who}! Let's say these two together: {missed[0]}, and {missed[1]}.")
    else:
        line = "Good try! Let me read it first, and then you read it with me."
    return {"score": round(score, 2), "missed": missed, "line": line}


# ------------------------------------------------- Say It (Buddy.ai-style speaking)
# A picture and a word: Liza says it, the child says it, she gives 0-3 stars
# for how close it was. Two goes a word; the best go counts. Words said badly
# go to the word book (games.word_result) and come back days later.
SAY_WORDS = 6


def say_round(b, level, rng):
    import kg_content
    if b == 0:
        pool = [(w, p) for ws in kg_content.ALPHABET_WORDS.values() for w, p in ws if len(w) < 10]
    else:
        words = BEE_WORDS[min(b, 5)] + (BEE_WORDS[min(b + 1, 5)] if level >= 4 else [])
        pool = [(w, emoji_for(w)) for w in dict.fromkeys(words)]
        if b == 1:      # the youngest readers say things they can see
            pool = [(w, p) for w, p in pool if p] + [(w, p) for ws in kg_content.ALPHABET_WORDS.values()
                                                       for w, p in ws if len(w) > 4]
    picked = rng.sample(pool, min(SAY_WORDS, len(pool)))
    return {"engine": "say", "words": [{"word": w, "picture": p or "", "points": 3}
                                       for w, p in picked]}


SOUNDS_SAME = {"whether": "weather", "weather": "whether", "minute": "minit"}    # Whisper writes one for the other


def say_score(word, heard):
    """0-3 stars: 3 said it, 2 very close, 1 on the way, 0 not heard / not it."""
    import difflib
    target = re.sub(r"[^a-z]", "", word.lower())
    said = [w for w in (re.sub(r"[^a-z]", "", t) for t in (heard or "").lower().split()) if w]
    if not said or not target:
        return 0
    if target in said or target == "".join(said) or SOUNDS_SAME.get(target, "") in said:
        return 3
    best = max(difflib.SequenceMatcher(None, target, w).ratio() for w in said + ["".join(said)])
    return 3 if best >= 0.86 else 2 if best >= 0.7 else 1 if best >= 0.5 else 0


def say_line(word, stars, heard, last_go, name=""):
    """What Liza says after a go: [(text, mood)]."""
    who = f", {name}" if name else ""
    if not heard:
        return [(f"I couldn't hear you. Tap the microphone and say: {word}.", "gentle")]
    if stars == 3:
        return [(random.choice([f"Perfect{who}! {word}!", f"Yes! {word}! Lovely.", f"Super! You said {word}!"]),
                 "excited")]
    if last_go:
        return [(f"Good try! It's {word}. We'll practise it again another day.", "gentle")]
    if stars == 2:
        return [(f"Very close! Listen once more: {word}.", "warm"), ("Your turn!", "warm")]
    return [("Nice try! Listen carefully...", "gentle"), (f"{word}.", "gentle"), ("Now you say it!", "warm")]

# The hero of a story looks the same in every scene: one fixed description
# (from the name, so the same story always gets the same child) goes first in
# every scene's prompt, and pictures.py seeds the drawing from it.
_HAIR = ["short black hair", "two black plaits", "curly black hair", "a black ponytail", "neat side-parted black hair"]
_TOPS = ["a yellow t-shirt", "a red kurta", "a green t-shirt", "a blue striped shirt", "an orange frock",
         "a purple t-shirt", "a white school shirt"]
_BOTTOMS = ["blue shorts", "brown trousers", "denim shorts", "grey trousers", "a blue skirt"]
_AGE = {0: 5, 1: 7, 2: 9, 3: 11}


def story_hero(story, band=0):
    """'Kabir, a 7-year-old Indian boy with short black hair, wearing a red
    kurta and blue shorts' -- or 'Moti, a small friendly puppy'."""
    text = " ".join(sc.get("text", "") for sc in story.get("scenes") or [])
    name = re.split(r"['\u2019 ]", (story.get("title") or "").strip() + " ")[0]
    # A person's name is followed by 's or a verb somewhere ("Kabir's rocket",
    # "Riya found"); "The" or "Earth" is not.
    stop = {"The", "She", "He", "They", "His", "Her", "One", "When", "Then", "After", "Which", "What", "How", "Its",
            "Earth", "Moon", "Sun", "Mars", "India", "Today", "Every", "Once", "Mission", "Monday", "Sunday", "Saturday"}
    named = lambda w: w not in stop and re.search(rf"\b{re.escape(w)}(?:['\u2019]s\b| [a-z])", text)
    if not name or not named(name):
        found = [w for w in re.findall(r"\b([A-Z][a-z]{2,})\b", text) if named(w)]
        name = max(set(found), key=found.count) if found else ""
    if not name:
        return "a friendly Indian child"
    animal = re.search(rf"\b{re.escape(name)},? the (?:little |small |brave |clever |tiny )?([a-z]+)", text)
    if animal and animal.group(1) not in ("boy", "girl", "child", "kid"):
        return f"{name}, a small friendly cartoon {animal.group(1)}"
    words = re.findall(r"\b(he|him|his|she|her|hers)\b", text.lower())
    she, he = sum(w in ("she", "her", "hers") for w in words), sum(w in ("he", "him", "his") for w in words)
    # No pronouns at all: most Indian girls' names end in -a or -i (Riya, Diya, Priya).
    girl = she > he or (she == he and name[-1] in "ai")
    pick = sum(map(ord, name))
    hair = _HAIR[pick % len(_HAIR)] if girl else _HAIR[(0, 2, 4)[pick % 3]]
    top = _TOPS[pick % len(_TOPS)]
    if not girl and top == "an orange frock":
        top = "an orange t-shirt"
    bottom = _BOTTOMS[pick % len(_BOTTOMS)] if girl else _BOTTOMS[(0, 1, 2, 3)[pick % 4]]
    age = _AGE.get(band, 13)
    return (f"{name}, {'an' if age in (8, 11, 18) else 'a'} {age}-year-old Indian {'girl' if girl else 'boy'} with {hair}, "
            f"wearing {top} and {bottom}")


def scene_prompt(story, text, band=0):
    """What to draw for one scene: the hero, then the scene without its
    question (a question is not something a picture can show)."""
    sentences = [x for x in re.split(r"(?<=[.!?])\s+", text.strip()) if x and not x.endswith("?")]
    # Speech ("her uncle explained that...") makes the model write it out as
    # garbled letters in the picture, so only what can be seen is kept.
    seen = [x for x in sentences if not re.search(r"[\"“”]|\b(said|says|explained|explains|told|tells|asked|asks|"
                                                   r"wondered|thought|replied|shouted|whispered|reminded)\b", x, re.I)]
    return f"{story_hero(story, band)}. " + " ".join((seen or sentences[:1])[:3])

# -------------------------------------------------------- the catalogue
CATEGORIES = [
    ("liza", "Liza's Picks", "\U0001F31F", "#EC4899"),
    ("maths", "Maths", "\U0001F522", "#E11D48"),
    ("english", "English", "\U0001F524", "#2563EB"),
    ("science", "Science", "\U0001F52C", "#059669"),
    ("world", "GK & World", "\U0001F30D", "#D97706"),
    ("brain", "Brain", "\U0001F9E0", "#7C3AED"),
    ("ctai", "CT & AI", "\U0001F916", "#0891B2"),
    ("play", "Play Time", "\U0001F3AA", "#F97316"),       # KG only: pretend play, puzzles, music
]
# ------------------------------------------- KG play time (Kiddopia-style)
# Pretend play and good habits: picture choices with a little story around
# them, so they play on the choice screens both sides already draw.
# (prompt, answer, picture of the answer, wrong answers with their pictures)
PRETEND = {
    "doctor": {
        "scene": ["\U0001F9D1\u200D\u2695\uFE0F", "\U0001F3E5"],
        "intro": "Welcome to Doctor {name}'s clinic! Our patients need help.",
        "patients": [("Teddy", "\U0001F9F8"), ("Puppy", "\U0001F436"), ("Kitty", "\U0001F431"), ("Bunny", "\U0001F430"),
                     ("Ducky", "\U0001F986"), ("Panda", "\U0001F43C")],
        "items": [("{p} feels very hot. Let's check for fever with a...", "thermometer", "\U0001F321\uFE0F"),
                  ("{p} has a cut on the knee. Let's put on a...", "bandage", "\U0001FA79"),
                  ("{p} has a cough. The doctor gives some...", "medicine", "\U0001F48A"),
                  ("Let's listen to {p}'s heartbeat with a...", "stethoscope", "\U0001FA7A"),
                  ("{p} keeps sneezing. Let's give a...", "tissue", "\U0001F9FB"),
                  ("{p} has a toothache. Let's look at the teeth with a...", "toothbrush", "\U0001FAA5"),
                  ("{p} is very tired. {p} needs to rest in...", "bed", "\U0001F6CF\uFE0F"),
                  ("{p} can't see the board. {p} needs...", "glasses", "\U0001F453"),
                  ("{p} must wash before eating. Let's use...", "soap", "\U0001F9FC"),
                  ("{p} needs some fresh fruit to get strong. Let's give an...", "apple", "\U0001F34E")]},
    "chef": {
        "scene": ["\U0001F9D1\u200D\U0001F373", "\U0001F373"],
        "intro": "Chef {name}, the kitchen is open! Let's cook together.",
        "items": [("To make tea, we need hot water and...", "milk", "\U0001F95B"),
                  ("For a sandwich we need two slices of...", "bread", "\U0001F35E"),
                  ("Let's make fruit salad! Which one is a fruit?", "banana", "\U0001F34C"),
                  ("We stir the soup with a...", "spoon", "\U0001F944"),
                  ("We crack an... to make an omelette.", "egg", "\U0001F95A"),
                  ("Which food is cold and sweet?", "ice cream", "\U0001F366"),
                  ("We cook rice in a...", "pot", "\U0001F372"),
                  ("Which vegetable is orange and crunchy?", "carrot", "\U0001F955"),
                  ("We bake a birthday...", "cake", "\U0001F382"),
                  ("Pancakes taste yummy with sweet...", "honey", "\U0001F36F")]},
    "shop": {
        "scene": ["\U0001F6D2", "\U0001F3EA"],
        "intro": "Shopkeeper {name}, Liza's shop is open! Help the customers.",
        "items": [("A customer wants something to drink. Give them...", "juice", "\U0001F9C3"),
                  ("Someone wants a yellow fruit. Give them a...", "banana", "\U0001F34C"),
                  ("A child wants a toy to kick. Give them a...", "football", "\u26BD"),
                  ("It's raining! The customer needs an...", "umbrella", "\u2602\uFE0F"),
                  ("Someone wants to write a letter. Give them a...", "pencil", "\u270F\uFE0F"),
                  ("A customer is cold. Give them a warm...", "sweater", "\U0001F9E5"),
                  ("Someone wants something to read. Give them a...", "book", "\U0001F4D5"),
                  ("A baby wants a soft toy. Give a...", "teddy", "\U0001F9F8"),
                  ("We pay at the shop with...", "money", "\U0001FA99"),
                  ("Someone wants to carry the shopping in a...", "bag", "\U0001F45C")]},
    "habits": {
        "scene": ["\U0001F31E", "\U0001F9D2"],
        "intro": "Let's learn good habits, {name}!",
        "items": [("After the toilet, we wash our hands with...", "soap", "\U0001F9FC"),
                  ("Morning and night, we brush our teeth with a...", "toothbrush", "\U0001FAA5"),
                  ("When we sneeze, we cover our nose with a...", "tissue", "\U0001F9FB"),
                  ("Rubbish goes in the...", "dustbin", "\U0001F5D1\uFE0F"),
                  ("When we are thirsty, the best drink is...", "water", "\U0001F4A7"),
                  ("Which snack keeps us healthy?", "apple", "\U0001F34E"),
                  ("At night we go to sleep in our...", "bed", "\U0001F6CF\uFE0F"),
                  ("Before crossing the road, we look at the...", "traffic light", "\U0001F6A6"),
                  ("When someone helps us, we say thank you with...", "folded hands", "\U0001F64F"),
                  ("We put our toys back in the...", "toy box", "\U0001F4E6")]},
}


def _pretend_round(theme):
    def make_pretend(b, level, rng):
        data = PRETEND[theme]
        items = rng.sample(data["items"], 6)
        pool = {a: pic for _q, a, pic in (data["items"] + [it for t in PRETEND.values() for it in t["items"]])}
        questions = []
        for prompt, answer, picture in items:
            who = rng.choice(data.get("patients") or [("", "")])
            wrong = rng.sample([w for w in pool if w != answer and pool[w] != picture], 2 + (level >= 3))
            q = _q(prompt.format(p=who[0]), answer, wrong)
            q["option_pictures"] = {o: pool[o] for o in q["options"]}
            q["visual"] = {"kind": "emoji", "items": ([who[1]] if who[1] else []) + data["scene"]}
            questions.append(q)
        return {"engine": "choice", "questions": questions, "intro": data["intro"]}
    return make_pretend


# Picture Puzzle: scenes drawn for Liza (UI/jigsaw, web assets/jigsaw); tap two pieces to swap them.
JIGSAW_PICTURES = ["farm", "sea", "space", "jungle", "village", "park"]


def jigsaw_round(b, level, rng):
    grid = 2 if level <= 2 else 3
    return {"engine": "jigsaw", "puzzles": [{"picture": p, "grid": grid, "points": 1}
                                            for p in rng.sample(JIGSAW_PICTURES, 3)]}


# Music Time: tap the glowing key to play a song (C D E F G A B C).
SONGS = [("Twinkle, Twinkle", "C C G G A A G F F E E D D C"), ("Mary Had a Little Lamb", "E D C D E E E D D D E G G"),
         ("Old MacDonald", "G G G D E E D B B A A G"), ("Happy Birthday", "C C D C F E C C D C G F"),
         ("Baa Baa Black Sheep", "C C G G A A A A G F F E E D D C"), ("Row, Row, Row Your Boat", "C C C D E E D E F G")]
MUSIC_KEYS = ["C", "D", "E", "F", "G", "A", "B", "C2"]     # (NOTES is the money game's rupee notes)


def music_round(b, level, rng):
    songs = rng.sample(SONGS, 2)
    return {"engine": "music", "instrument": "xylophone" if level <= 2 else "piano",
            "songs": [{"name": n, "notes": notes.split(), "points": 1} for n, notes in songs]}


# Move with Liza: she says a move, the camera (or the child's honest tap) checks it.
MOVES = [("Touch your nose!", "\U0001F443", "the child is touching their own nose with a finger"),
         ("Put both hands up high!", "\U0001F64C", "the child has both hands raised above their head"),
         ("Clap your hands!", "\U0001F44F", "the child's hands are together or clapping in front of them"),
         ("Wave hello!", "\U0001F44B", "the child is waving with one hand raised"),
         ("Put your hands on your head!", "\U0001F646", "the child has their hands on top of their head"),
         ("Touch your ears!", "\U0001F442", "the child is touching their ears with their hands"),
         ("Show me a big smile!", "\U0001F601", "the child is smiling widely"),
         ("Cover your eyes!", "\U0001F648", "the child is covering their eyes with their hands"),
         ("Thumbs up!", "\U0001F44D", "the child is showing a thumbs up"),
         ("Hands on your tummy!", "\U0001F917", "the child has their hands on their tummy"),
         ("Stretch your arms out wide like a plane!", "\u2708\uFE0F", "the child has both arms stretched out to the sides"),
         ("Show me five fingers!", "\U0001F590\uFE0F", "the child is holding up one open hand with five fingers")]
MOVE_CHECK = ("You check a children's movement game. Look at the photo from the game's camera and answer with "
              "one word, YES or NO: is it true that {what}? If no child is visible, answer NO.")


def move_round(b, level, rng):
    return {"engine": "move", "moves": [{"say": s, "picture": p, "check": c, "points": 1}
                                        for s, p, c in rng.sample(MOVES, 6)]}


# English Lessons (Buddy-style): warm-up chat, learn four words, practise, use them.
# Starter (levels 1-2): say the word. Beginner (3-4): "It is a ...". Elementary (5): a whole sentence.
LESSONS = {
    "Animals": ("Do you like animals? Which animal do you like?", "What is this?", "It is a {w}.",
                [("cat", "\U0001F431"), ("dog", "\U0001F436"), ("cow", "\U0001F42E"), ("lion", "\U0001F981"),
                 ("duck", "\U0001F986"), ("fish", "\U0001F41F"), ("monkey", "\U0001F435"), ("elephant", "\U0001F418")]),
    "Food": ("Are you hungry? What do you like to eat?", "What is this food?", "I like {w}.",
             [("apple", "\U0001F34E"), ("banana", "\U0001F34C"), ("rice", "\U0001F35A"), ("milk", "\U0001F95B"),
              ("bread", "\U0001F35E"), ("egg", "\U0001F95A"), ("mango", "\U0001F96D"), ("carrot", "\U0001F955")]),
    "Colours": ("What colour is your shirt today?", "What colour is it?", "It is {w}.",
                [("red", "\U0001F534"), ("blue", "\U0001F535"), ("green", "\U0001F7E2"), ("yellow", "\U0001F7E1"),
                 ("orange", "\U0001F7E0"), ("purple", "\U0001F7E3"), ("black", "\u26AB"), ("white", "\u26AA")]),
    "My Body": ("Can you wiggle your fingers? Let's learn body words!", "What is this?", "This is my {w}.",
                [("nose", "\U0001F443"), ("ear", "\U0001F442"), ("eye", "\U0001F441\uFE0F"), ("hand", "\u270B"),
                 ("foot", "\U0001F9B6"), ("mouth", "\U0001F444"), ("leg", "\U0001F9B5"), ("tooth", "\U0001F9B7")]),
    "Toys": ("Do you have a favourite toy? What is it?", "What toy is this?", "I play with a {w}.",
             [("ball", "\u26BD"), ("doll", "\U0001FA86"), ("kite", "\U0001FA81"), ("car", "\U0001F697"),
              ("teddy", "\U0001F9F8"), ("drum", "\U0001F941"), ("train", "\U0001F682"), ("balloon", "\U0001F388")]),
    "Weather": ("Look outside! Is it sunny today?", "What is the weather?", "It is {w}.",
                [("sunny", "\u2600\uFE0F"), ("rainy", "\U0001F327\uFE0F"), ("cloudy", "\u2601\uFE0F"),
                 ("windy", "\U0001F32C\uFE0F"), ("snowy", "\u2744\uFE0F"), ("hot", "\U0001F975"), ("cold", "\U0001F976")]),
}
LESSON_LEVELS = {1: "Starter", 2: "Starter", 3: "Beginner", 4: "Beginner", 5: "Elementary"}


def lesson_round(b, level, rng):
    topic = rng.choice(sorted(LESSONS))
    warm, ask, frame, words = LESSONS[topic]
    four = rng.sample(words, 4)
    stage = LESSON_LEVELS[max(1, min(5, level))]
    practice = []
    for w, p in rng.sample(four, 3):
        q = _q(f"Tap the {w}!", p, [x for _w, x in rng.sample([f for f in four if f[1] != p], 2)])
        practice.append(q)
    use = [{"word": w, "picture": p, "ask": ask,
            "model": w if stage == "Starter" else frame.format(w=w)} for w, p in rng.sample(four, 2)]
    return {"engine": "lesson", "topic": topic, "stage": stage, "warmup": warm,
            "steps": ([{"kind": "warmup", "points": 0}] + [{"kind": "learn", "word": w, "picture": p, "points": 1} for w, p in four]
                      + [dict(q, kind="tap", points=1) for q in practice] + [dict(u, kind="use", points=1) for u in use])}


# key: (title, subtitle, picture, category, bands it has questions for, maker)
EXTRA = {
    "sprint": ("Maths Sprint", "True or false? Be quick!", "⚡", "maths", range(1, 7), sprint_round),
    "compare": ("Bigger or Smaller", "Tap <, = or >", "⚖️", "maths", range(1, 7), compare_round),
    "spell": ("Spot the Spelling", "Pick the right one", "\U0001F50D", "english", range(1, 7), spell_round),
    "blank": ("Fill the Gap", "The word that fits", "✍️", "english", range(1, 7), blank_round),
    "opposites": ("Word Twins", "Opposites and synonyms", "\U0001F503", "english", range(1, 7), opposites_round),
    "facts": ("True or False?", "Science facts", "✅", "science", range(1, 7), truefacts_round),
    "odd": ("Odd One Out", "Which does not belong?", "\U0001F914", "science", range(0, 7), odd_round),
    "capitals": ("Capital Cities", "States and countries", "\U0001F3DB️", "world", range(2, 7), capitals_round),
    "india": ("India Quiz", "Our country", "\U0001F1EE\U0001F1F3", "world", range(1, 7), india_round),
    "pattern": ("What Comes Next?", "Spot the pattern", "\U0001F501", "brain", range(0, 7), pattern_round),
    "order": ("Put in Order", "Tap them in order", "\U0001F4CA", "brain", range(0, 7), order_round),
    "listen": ("Listen & Tap", "Hear it, tap it", "\U0001F442", "english", range(0, 1), listen_round),
    "colours": ("Colour Hunt", "Find the colour", "\U0001F3A8", "brain", range(0, 1), colours_round),
    "shapes": ("Shape Spotter", "Circle, square, star...", "\U0001F537", "maths", range(0, 1), shapes_round),
    "rhyme": ("Rhyme Time", "Words that sound alike", "\U0001F3B5", "english", range(1, 3), rhyme_round),
    "clock": ("What's the Time?", "Read the clock", "\U0001F570\uFE0F", "maths", range(1, 3), clock_round),
    "money": ("Money Counter", "Add up the rupees", "\U0001FA99", "maths", range(1, 3), money_round),
    "fractions": ("Fraction Bars", "What part is coloured?", "\U0001F36B", "maths", range(2, 4), fractions_round),
    "placevalue": ("Place Value", "Ones, tens, hundreds", "\U0001F522", "maths", range(2, 4), placevalue_round),
    "equation": ("Solve for x", "Balance the equation", "\u2696\uFE0F", "maths", range(4, 7), equation_round),
    "angles": ("Angle Expert", "Acute, obtuse, reflex", "\U0001F4D0", "maths", range(4, 6), angles_round),
    "elements": ("Element Match", "Symbols of the elements", "\U0001F9EA", "science", range(4, 7), elements_round),
    "units": ("Units & Formulas", "Physics you must know", "\u26A1", "science", range(5, 7), units_round),
    "make": ("Make a Game", "Any topic you like!", "\U0001FA84", "liza", range(1, 7), mix_round),
    "tug": ("Tug of War", "Race Liza! Pull the rope", "\U0001F4AA", "liza", range(0, 7), tug_round),
    "rocket": ("Rocket Race", "Fly to the Moon first!", "\U0001F680", "science", range(0, 7), _race_round("rocket")),
    "boat": ("Boat Race", "Row past Liza with words", "\U0001F6F6", "english", range(0, 7), _race_round("boat")),
    "rescue": ("Word Rescue", "Save the basket!", "\U0001F388", "english", range(1, 7),
               rescue_round),
    "mix": ("Mystery Mix", "Liza's own questions", "\U0001F3B2", "brain", range(1, 7), mix_round),
    "ladders": ("Snakes & Ladders", "Answer, roll, race Liza!", "\U0001F40D", "brain", range(0, 7), ladders_round),
    "simon": ("Liza Says", "Watch, remember, repeat", "\U0001F534", "brain", range(0, 7), simon_round),
    "hotcold": ("Hot or Cold", "Guess Liza's number", "\U0001F321\uFE0F", "maths", range(0, 7), guessnum_round),
    "fib": ("Spot the Fib", "Two truths and one fib", "\U0001F50E", "science", range(1, 7), fib_round),
    "story": ("Story Quest", "A story with questions", "\U0001F4D6", "liza", range(0, 7), story_round),
    "riddle": ("Who Am I?", "Riddles, clue by clue", "\U0001F3AD", "liza", range(0, 7), riddle_round),
    "guess": ("Guess My Secret", "Ask yes or no, then guess", "\U0001F914", "liza", range(0, 7), guess_round),
    "bee": ("Spelling Bee", "Hear it, spell it", "\U0001F41D", "english", range(1, 7), bee_round),
    "sayit": ("Say It!", "Speak, and Liza listens", "\U0001F5E3\uFE0F", "english", range(0, 7), say_round),
    "thinker": ("Robot Puzzles", "Patterns, steps, clues", "\U0001F9E9", "ctai", range(2, 5),
                thinker_round),
    "aiwise": ("AI Smart", "Learn AI, use it wisely", "\U0001F916", "ctai", range(3, 5),
               aiwise_round),
    "chats": ("From Our Chats", "Questions from our chats", "\U0001F4AC", "liza", range(1, 7), mix_round),
    # KG play time (batch 3) and Buddy-style lessons (batch 4): KG only.
    "doctor": ("Doctor Clinic", "Help the patients", "\U0001FA7A", "play", range(0, 1), _pretend_round("doctor")),
    "chef": ("Little Chef", "Cook with Liza", "\U0001F373", "play", range(0, 1), _pretend_round("chef")),
    "shop": ("Liza's Shop", "Help the customers", "\U0001F6D2", "play", range(0, 1), _pretend_round("shop")),
    "habits": ("Good Habits", "Clean, healthy, kind", "\U0001FAA5", "play", range(0, 1), _pretend_round("habits")),
    "jigsaw": ("Picture Puzzle", "Swap the pieces", "\U0001F9E9", "play", range(0, 1), jigsaw_round),
    "music": ("Music Time", "Play a song", "\U0001F3B9", "play", range(0, 1), music_round),
    "move": ("Move with Liza", "Copy the moves!", "\U0001F57A", "liza", range(0, 1), move_round),
    "lesson": ("English Lessons", "Talk, learn, practise", "\U0001F4D8", "english", range(0, 1), lesson_round),
}

# Which games each class sees: its own set, not the same list for everyone.
# 0 KG, 1 Class 1-2, 2 Class 3-4, 3 Class 5-6, 4 Class 7-8, 5 Class 9-10, 6 Class 11-12
# Liza's Picks hold six (one page); Mystery Mix, the Bee and Word Rescue are filed under their subjects.
LIZA_PICKS = {0: ["move", "tug", "story", "riddle", "guess"],
              **{b: ["make", "tug", "chats", "story", "riddle", "guess", "mix", "bee", "rescue"] for b in range(1, 7)}}
CLASS_GAMES = {
    0: ["lesson", "listen", "colours", "shapes", "pop", "pairs", "sort", "pattern", "order",
        "doctor", "chef", "shop", "habits", "jigsaw", "music"],
    1: ["pop", "clock", "money", "compare", "words", "rhyme", "sort", "odd", "pairs"],
    2: ["pop", "sprint", "fractions", "placevalue", "clock", "spell", "blank", "facts", "capitals", "order"],
    3: ["sprint", "fractions", "placevalue", "compare", "blank", "opposites", "facts", "odd", "capitals", "india", "pattern"],
    4: ["equation", "angles", "sprint", "compare", "blank", "opposites", "elements", "facts", "capitals", "india", "order"],
    5: ["equation", "sprint", "blank", "opposites", "elements", "units", "facts", "odd", "india", "order", "pattern"],
    6: ["equation", "sprint", "blank", "opposites", "elements", "units", "facts", "odd", "india", "order", "pattern"],
}
for _b, _keys in LIZA_PICKS.items():
    CLASS_GAMES[_b] = ["sayit"] + _keys + ["rocket", "boat"] + CLASS_GAMES[_b] + ["ladders", "simon", "hotcold"] + (["fib"] if _b else [])
    # CBSE CT & AI: puzzles from Class 3 (band 2), AI from Class 6 (band 3), up to Class 8 (band 4).
    CLASS_GAMES[_b] += [k for k in ("thinker", "aiwise") if _b in EXTRA[k][4]]
# The four from games.py, filed under their subjects.
CLASSIC = {"pop": "maths", "words": "english", "sort": "science", "pairs": "brain"}


def make(key, band, level, seed=None):
    rng = random.Random(seed)
    data = EXTRA[key][5](band, level, rng)
    for q in data.get("questions", []):
        if q["options"] != ["<", "=", ">"]:     # those stay in reading order
            rng.shuffle(q["options"])
    return {"game": key, "level": level, **data}


# ------------------------------------------------------ Liza explains
EXPLAIN_SYSTEM = (
    "You are Liza, a warm friend who teaches children. A child just picked a wrong answer in a "
    "learning game. In at most two short sentences, pitched at their class, say why the right "
    "answer is right -- and, if it helps, what makes their pick wrong. Be kind and encouraging, "
    "never scold. Plain text only: no markdown, no emojis, no lists.")


def explain_messages(prompt, answer, chosen, class_value, picture=None):
    """The messages for Liza's "Why?" after a wrong answer (both screens)."""
    shown = f" (shown: {picture})" if picture else ""
    return [{"role": "system", "content": EXPLAIN_SYSTEM},
            {"role": "user", "content": f"Class: {class_value}. Question: {prompt}{shown}\n"
                                        f"Right answer: {answer}\nThey picked: {chosen}"}]


# ----------------------------------------------------------- daily quiz
QUIZ_FROM = {0: ["odd", "pattern"], 1: ["india", "blank", "odd", "pattern"],
             2: ["india", "blank", "odd", "capitals", "spell"]}


def daily_quiz(band, user_id, day=None):
    """Five questions, the same all day for this student: one from each of a
    mix of subjects, plus maths. The seed is the day and the student, so
    coming back later shows the same quiz, and tomorrow a new one."""
    day = day or date.today()
    rng = random.Random(f"{day.isoformat()}:{user_id}")
    sources = QUIZ_FROM.get(band, ["india", "blank", "odd", "capitals", "spell", "pattern"])
    keys = rng.sample(sources, min(4, len(sources)))
    questions = []
    for key in keys:
        q = rng.choice(make(key, band, 2, seed=rng.random())["questions"])
        q["subject"] = EXTRA[key][0]
        questions.append(q)
    if band >= 1:
        cmp = make("compare", band, 2, seed=rng.random())["questions"][0]
        cmp["subject"] = "Maths"
        questions.append(cmp)
    while len(questions) < 5:
        q = rng.choice(make("odd", band, 1, seed=rng.random())["questions"])
        q["subject"] = "Odd One Out"
        questions.append(q)
    return illustrate({"engine": "choice", "day": day.isoformat(), "questions": questions[:5]}, band)


if __name__ == "__main__":
    for b, keys in CLASS_GAMES.items():
        for key in keys:
            assert key in EXTRA and b in EXTRA[key][4] or key in ("pop", "words", "pairs", "sort"), (b, key)
    for b in range(7):
        for key, (title, _s, _p, _c, bands, _m) in EXTRA.items():
            if b not in bands:
                continue
            for level in (1, 3, 5):
                r = make(key, b, level, seed=level)
                if r["engine"] in ("choice", "tug"):
                    assert r["questions"], (key, b)
                    for q in r["questions"]:
                        assert q["answer"] in q["options"] and len(set(q["options"])) == len(q["options"]), (key, b, q)
                elif r["engine"] == "truefalse":
                    assert len(r["statements"]) >= 6, (key, b)
                elif r["engine"] == "board":
                    assert len(r["questions"]) >= 12 and all(q["answer"] in q["options"] for q in r["questions"]), (key, b)
                    squares = [a for a, _ in r["ladders"]] + [a for a, _ in r["snakes"]]
                    assert len(set(squares)) == len(squares) and all(1 < a < r["size"] for a in squares)
                elif r["engine"] == "simon":
                    assert len(r["seq"]) >= r["start"] + r["rounds"] - 1
                elif r["engine"] == "guessnum":
                    assert all(r["low"] <= x <= r["high"] for x in r["secrets"]) and r["most"] > r["best"]
                elif r["engine"] in ("bee", "rescue"):
                    assert all(w["word"].isalpha() for w in r["words"]), r
                elif r["engine"] in ("jigsaw", "music", "move", "lesson"):
                    assert r.get("puzzles") or r.get("songs") or r.get("moves") or r.get("steps"), key
                elif r["engine"] == "say":
                    assert len(r["words"]) == SAY_WORDS and all(w["word"].isalpha() for w in r["words"]), r
                elif r["engine"] == "guess":
                    for pz in r["puzzles"]:
                        shapes = {tuple(sorted(c["traits"].items())) for c in pz["cards"]}
                        assert len(shapes) == len(pz["cards"]) >= 5, (key, b)
                elif r["engine"] == "story":
                    assert all(sc["answer"] in sc["options"] for sc in r["stories"][0]["scenes"])
                else:
                    for rnd in r["rounds"]:
                        assert sorted(rnd["items"]) == sorted(rnd["answer"]) and rnd["items"] != rnd["answer"]
        quiz = daily_quiz(b, "u1", date(2026, 12, 1))
        assert len(quiz["questions"]) == 5, b
        assert quiz == daily_quiz(b, "u1", date(2026, 12, 1))
        assert quiz != daily_quiz(b, "u1", date(2026, 12, 2))
    for q in make("pattern", 4, 3, seed=7)["questions"]:
        print(q["prompt"], q["answer"])
    for seed in range(50):
        for q in make("placevalue", 3, 5, seed=seed)["questions"]:
            digit = q["prompt"].split()[5]
            assert q["prompt"].split(" in ")[1].count(digit) == 1, q
    for b in range(1, 7):
        for _c, clue, word in RESCUE_WORDS[b]:
            assert word.isalpha() and word.isupper() and 3 <= len(word) <= 13 and word.lower() not in clue.lower()
    assert hotness(40, 50, 100) == ("Higher", "Warm") and hotness(99, 3, 100)[1] == "Cold"
    fib = make("fib", 3, 3, seed=2)["questions"]
    assert fib and all(len(q["options"]) == 4 and q["stack"] for q in fib)
    assert make_game_topic("can we play a game on the solar system please") == "solar system"
    assert make_game_topic("quiz me on fractions") == "fractions"
    assert make_game_topic("make a game about guns") is None and make_game_topic("play some music") is None
    assert clean_topic("  Volcanoes!!  ") == "Volcanoes" and clean_topic("<script>") == "script"
    print(make("blank", 3, 2, seed=1)["questions"][0])
    print(daily_quiz(4, "u1")["questions"][0])
    print("ok")
