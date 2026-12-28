"""Phrase lists for danger and opt-out. They work even when the model misses something.

A false alarm goes to a human, which is acceptable. A missed danger is not,
so the lists are deliberately broad and do not try to understand "no".
"""
import re

DANGER = {
    "burning": r"burn(ing|t|ed)?\b|\bjal(ne|a|i|ta|ti|te|ra|raha|rahi)?\b.*\b(smell|badbu|bu|boo|mahak)|"
               r"\b(smell|badbu|bu|boo|mahak)\b.*\bjal|जल(ने|ी|ा|ता|ती)?.*(बदबू|गंध|महक|बू|स्मेल)|"
               r"(बदबू|गंध|महक|स्मेल).*जल|बर्निंग",
    "smoke": r"\bsmok(e|ing|y)\b|\bdhu(a|aa|an|ana|wa|aan)\b|धु(आँ|आं|आ|ऑं|वां)|स्मोक",
    "sparks": r"\bspark|\bchingari|चिंगारी|स्पार्क",
    "fire": r"\b(on|caught|catch(es|ing)?) fire\b|\bflames?\b|\baag\b|आग",
    "shock": r"\bshocks?\b|\belectrocut|\bcurrent (lag|maar|aa)|\bjhatk|झटक|करंट|करेंट|शॉक",
    "gas": r"\bgas\b.*\b(smell|leak|badbu|bu)|\b(smell|leak|badbu)\w*\b.*\bgas\b|"
           r"गैस.*(बदबू|गंध|महक|लीक|रिस|स्मेल)|(बदबू|गंध|महक|लीक).*गैस",
}

OPT_OUT = (
    r"(do not|don'?t|dont|never|stop|no more) (ever )?(call|calling|calls|phone|phoning|ring|contact)|"
    r"remove (me|my number)|take me off|"
    r"\b(call|phone|fon) (mat|na|nahi|nahin) (kar|kijiy|lag)|"
    r"\bmat (call|phone) kar|\b(dobara|phir se|firse|phirse) (call|phone|fon) (mat|na)|"
    r"(कॉल|फ़ोन|फोन|काल) (मत|ना|न|नहीं) (कर|की|लग)|(कॉल|फ़ोन|फोन) करना बंद"
)


def danger_in(text: str) -> str | None:
    """Return the kind of danger mentioned, or None."""
    lowered = text.lower()
    return next((kind for kind, pattern in DANGER.items() if re.search(pattern, lowered)), None)


def opt_out_in(text: str) -> bool:
    return re.search(OPT_OUT, text.lower().replace("’", "'")) is not None
