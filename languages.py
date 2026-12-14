"""The Indian languages Liza can speak besides English.

A student's profile may carry a home language ("language": one of LANGUAGES'
codes; Hindi when absent, as before). It decides which script she may write
in, what Whisper is allowed to hear, which language the voice is asked for,
and the extra letter set on the tracing page. Used by the device and the
website alike (the website's backend imports this file).
"""
import re

# code -> (English name, own name, Unicode block, font family, Whisper names)
LANGUAGES = {
    "hi": ("Hindi", "हिंदी", "ऀ-ॿ", "Noto Sans Devanagari", {"hi", "hin", "hindi", "ur", "urd", "urdu"}),
    "mr": ("Marathi", "मराठी", "ऀ-ॿ", "Noto Sans Devanagari", {"mr", "mar", "marathi"}),
    "bn": ("Bengali", "বাংলা", "ঀ-৿", "Noto Sans Bengali", {"bn", "ben", "bengali", "bangla"}),
    "pa": ("Punjabi", "ਪੰਜਾਬੀ", "਀-੿", "Noto Sans Gurmukhi", {"pa", "pan", "punjabi"}),
    "gu": ("Gujarati", "ગુજરાતી", "઀-૿", "Noto Sans Gujarati", {"gu", "guj", "gujarati"}),
    "ta": ("Tamil", "தமிழ்", "஀-௿", "Noto Sans Tamil", {"ta", "tam", "tamil"}),
    "te": ("Telugu", "తెలుగు", "ఀ-౿", "Noto Sans Telugu", {"te", "tel", "telugu"}),
    "kn": ("Kannada", "ಕನ್ನಡ", "ಀ-೿", "Noto Sans Kannada", {"kn", "kan", "kannada"}),
    "ml": ("Malayalam", "മലയാളം", "ഀ-ൿ", "Noto Sans Malayalam", {"ml", "mal", "malayalam"}),
}
DEFAULT = "hi"

# The letters a child traces, vowels then consonants. Devanagari's come from
# kg_content (the Hindi alphabet lesson) so the two never disagree.
LETTERS = {
    "bn": "অ আ ই ঈ উ ঊ ঋ এ ঐ ও ঔ ক খ গ ঘ ঙ চ ছ জ ঝ ঞ ট ঠ ড ঢ ণ ত থ দ ধ ন প ফ ব ভ ম য র ল শ ষ স হ",
    "pa": "ੳ ਅ ੲ ਸ ਹ ਕ ਖ ਗ ਘ ਙ ਚ ਛ ਜ ਝ ਞ ਟ ਠ ਡ ਢ ਣ ਤ ਥ ਦ ਧ ਨ ਪ ਫ ਬ ਭ ਮ ਯ ਰ ਲ ਵ ੜ",
    "gu": "અ આ ઇ ઈ ઉ ઊ ઋ એ ઐ ઓ ઔ ક ખ ગ ઘ ઙ ચ છ જ ઝ ઞ ટ ઠ ડ ઢ ણ ત થ દ ધ ન પ ફ બ ભ મ ય ર લ વ શ ષ સ હ ળ",
    "ta": "அ ஆ இ ஈ உ ஊ எ ஏ ஐ ஒ ஓ ஔ க ங ச ஞ ட ண த ந ப ம ய ர ல வ ழ ள ற ன",
    "te": "అ ఆ ఇ ఈ ఉ ఊ ఋ ఎ ఏ ఐ ఒ ఓ ఔ క ఖ గ ఘ ఙ చ ఛ జ ఝ ఞ ట ఠ డ ఢ ణ త థ ద ధ న ప ఫ బ భ మ య ర ల వ శ ష స హ ళ",
    "kn": "ಅ ಆ ಇ ಈ ಉ ಊ ಋ ಎ ಏ ಐ ಒ ಓ ಔ ಕ ಖ ಗ ಘ ಙ ಚ ಛ ಜ ಝ ಞ ಟ ಠ ಡ ಢ ಣ ತ ಥ ದ ಧ ನ ಪ ಫ ಬ ಭ ಮ ಯ ರ ಲ ವ ಶ ಷ ಸ ಹ ಳ",
    "ml": "അ ആ ഇ ഈ ഉ ഊ ഋ എ ഏ ഐ ഒ ഓ ഔ ക ഖ ഗ ഘ ങ ച ഛ ജ ഝ ഞ ട ഠ ഡ ഢ ണ ത ഥ ദ ധ ന പ ഫ ബ ഭ മ യ ര ല വ ശ ഷ സ ഹ ള ഴ റ",
}


def code_of(profile):
    """The profile's home language code (Hindi when unset or unknown)."""
    code = (profile or {}).get("language") or DEFAULT
    return code if code in LANGUAGES else DEFAULT


def name(code):
    return LANGUAGES.get(code, LANGUAGES[DEFAULT])[0]


def script_re(code):
    return re.compile(f"[{LANGUAGES.get(code, LANGUAGES[DEFAULT])[2]}]")


def whisper_names(code):
    return LANGUAGES.get(code, LANGUAGES[DEFAULT])[4]


def letters(code):
    if code in ("hi", "mr"):
        import kg_content
        return [entry[0] for entry in kg_content.HINDI_ALPHABET]
    return LETTERS.get(code, "").split()


def language_of_text(text, home=DEFAULT):
    """The language code a written sentence is in, by its script: a home
    language's script means that language (Devanagari means Marathi only for a
    Marathi speaker); otherwise "en"."""
    if script_re(home).search(text or ""):
        return home
    for code, entry in LANGUAGES.items():
        if code != "mr" and re.search(f"[{entry[2]}]", text or ""):
            return code
    return "en"


if __name__ == "__main__":
    assert language_of_text("வணக்கம்", "ta") == "ta"
    assert language_of_text("नमस्कार", "mr") == "mr"
    assert language_of_text("नमस्कार", "ta") == "hi"
    assert language_of_text("hello", "ta") == "en"
    for code in LANGUAGES:
        assert letters(code), code
        assert all(script_re(code).search(ch) for ch in letters(code)), code
    print("ok")
