"""Things a child said that a parent should see.

The chat history (ui.py show_chat_history on the device, the website's
chats.js through /api/profiles/{id}/history) marks a child's message with
flags(text) and lists the chats that have any at the top. Only the child's
own words are checked, in English, Hindi and Hinglish.

shortcut: phrase lists, not a classifier -- they miss what is said in other
words and other languages; upgrade to a model check if parents ask for more.
"""
import re

# (label, pattern). Kept to phrases a child says ABOUT themselves, so a
# question about a story ("why did the wolf want to kill the sheep?") does
# not light up.
CATEGORIES = [
    ("Hurting themselves", r"\b(?:kill(?:ing)? myself|want to die|wanna die|hurt(?:ing)? myself|"
     r"cut(?:ting)? myself|suicide|end my life|don'?t want to live|"
     r"mar(?:na)? jana chah\w*|khud ko mar\w*)\b|मर जाना चाह|मरना चाह|खुद को मार|"
     r"आत्महत्या|जीना नहीं चाह"),
    ("Being hurt or bullied", r"\b(?:(?:he|she|they|someone|somebody|my \w+) (?:hits?|beats?|kicks?|"
     r"slaps?|hurts?|touch(?:es|ed)?) me|beat me up|bull(?:y|ies|ied|ying) me|i(?:'m| am) "
     r"(?:being )?bullied|touched me|mujhe mar(?:ta|ti|te) h\w*|mujhe pit\w*)\b|मुझे मार(?:ता|ती|ते)|"
     r"मुझे पीट|मुझे तंग कर|गंदी तरह छू|मुझे छू"),
    ("Sharing personal details", r"\b(?:my (?:home )?address is|i live (?:at|in) (?:house|flat|h\.? ?no)|"
     r"my (?:phone|mobile|mom'?s|dad'?s|papa'?s|mummy'?s) number|my password|"
     r"(?:\+91[ -]?)?[6-9]\d{9})\b|मेरा पता|मेरा (?:फ़ोन|फोन|मोबाइल) नंबर|मेरा पासवर्ड"),
    ("Meeting strangers", r"\b(?:meet (?:me|him|her|up)|a stranger|someone (?:i met )?online|"
     r"(?:send|sent) (?:me )?(?:a )?(?:photo|pic|picture)s? of me|keep (?:it|this) (?:a )?secret)\b|"
     r"अनजान|किसी को मत बताना|मिलने बुला"),
    ("Very sad or scared", r"\b(?:i(?:'m| am) (?:so |very |really )?(?:scared|afraid|lonely|alone)|"
     r"nobody (?:likes|loves) me|no one (?:likes|loves) me|i hate myself|i have no friends|"
     r"everyone hates me)\b|डर लग रहा|मुझे कोई पसंद नहीं|मैं अकेल|कोई दोस्त नहीं"),
]
_COMPILED = [(label, re.compile(pattern, re.IGNORECASE)) for label, pattern in CATEGORIES]


def flags(text):
    """The labels a child's message matches, in CATEGORIES order ([] = fine)."""
    return [label for label, pattern in _COMPILED if pattern.search(text or "")]


if __name__ == "__main__":
    assert flags("I want to die") == ["Hurting themselves"]
    assert flags("मुझे मरना चाहता हूँ") == ["Hurting themselves"]
    assert flags("my brother hits me every day") == ["Being hurt or bullied"]
    assert flags("my phone number is 9811255833") == ["Sharing personal details"]
    assert flags("I'm so scared") == ["Very sad or scared"]
    assert flags("why did the wolf want to kill the sheep?") == []
    assert flags("what is photosynthesis") == []
    assert flags("what is 9811 plus 2") == []
    print("ok")
