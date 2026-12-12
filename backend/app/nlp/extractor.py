"""Read a petrol price change from one news headline.

extract_policy is pure: it does not read the database or the request.
The spaCy model is loaded once by load_model, which the app factory calls
at startup. Salary and household costs are never accepted here.
"""

import calendar
import re
from datetime import date
from decimal import Decimal

_MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

_INCREASE = {
    "raise",
    "raised",
    "raises",
    "hike",
    "hiked",
    "hikes",
    "jump",
    "jumped",
    "jumps",
    "surge",
    "surged",
    "surges",
    "rise",
    "rose",
    "risen",
    "rises",
    "up",
    "increase",
    "increased",
    "increases",
    "higher",
    "climb",
    "climbed",
}

_DECREASE = {
    "cut",
    "cuts",
    "cutting",
    "drop",
    "dropped",
    "drops",
    "reduce",
    "reduced",
    "reduces",
    "reduction",
    "slash",
    "slashed",
    "slashes",
    "relief",
    "fall",
    "fell",
    "fallen",
    "down",
    "decrease",
    "decreased",
    "decreases",
    "lower",
    "lowered",
    "cheaper",
}

_UNCERTAIN_WORDS = {
    "likely",
    "proposed",
    "proposal",
    "propose",
    "denied",
    "denies",
    "deny",
    "unlikely",
}

_UNCERTAIN_PHRASE = re.compile(
    r"\bno change\b|\bunchanged\b|\bnot changed\b|\bno relief\b",
    re.IGNORECASE,
)
_PETROL = re.compile(r"\b(petrol|gasoline|motor spirit)\b", re.IGNORECASE)
_FUEL = re.compile(r"\bfuels?\b", re.IGNORECASE)
_OTHER = re.compile(r"\b(diesel|hsd|lpg|cng|electricity)\b", re.IGNORECASE)
_TAX = re.compile(r"\b(tax|gst|levy|cess)\b", re.IGNORECASE)
_PRICE_PHRASE = re.compile(
    r"\b(petrol|gasoline|motor spirit|fuel) prices?\b"
    r"|\bprice of (?:petrol|gasoline|fuel|motor spirit)\b",
    re.IGNORECASE,
)
_RUPEE = re.compile(
    r"(?:\b(?:rs\.?|pkr|rupees?)\s*(\d+(?:\.\d+)?)"
    r"|(\d+(?:\.\d+)?)\s*(?:\brs\.?|\brupees?)\b)",
    re.IGNORECASE,
)
_PERCENT = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:%|percent\b|per\s+cent\b)",
    re.IGNORECASE,
)
_TO_FROM = re.compile(
    r"\bto\s+(?:rs\.?|pkr|rupees?)?\s*(\d+(?:\.\d+)?)\s+from\s+"
    r"(?:rs\.?|pkr|rupees?)?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_FROM_TO = re.compile(
    r"\bfrom\s+(?:rs\.?|pkr|rupees?)?\s*(\d+(?:\.\d+)?)\s+to\s+"
    r"(?:rs\.?|pkr|rupees?)?\s*(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_DMY = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+"
    r"(January|February|March|April|May|June|July|August|September|"
    r"October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|"
    r"Oct|Nov|Dec)\s+(\d{4})\b",
    re.IGNORECASE,
)
_MDY = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|"
    r"October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|"
    r"Oct|Nov|Dec)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b",
    re.IGNORECASE,
)

_MODEL_MISSING = (
    "The headline reader is unavailable because the spaCy model "
    "en_core_web_sm is not installed. Enter the petrol change manually."
)
_OTHER_LABEL = {
    "diesel": "diesel",
    "hsd": "diesel",
    "lpg": "LPG",
    "cng": "CNG",
    "electricity": "electricity",
}

_nlp = None
_load_error = None
_attempted = False


class ModelNotAvailable(RuntimeError):
    """The small English model was not loaded at startup."""


def load_model():
    """Load en_core_web_sm once per process.

    A missing model is remembered. Later requests get the same clear error
    and the rest of the app keeps running.
    """
    global _nlp, _load_error, _attempted
    if _attempted:
        return
    _attempted = True
    try:
        import spacy

        _nlp = spacy.load("en_core_web_sm")
        _load_error = None
    except Exception:
        _nlp = None
        _load_error = _MODEL_MISSING


def model_error():
    """None when the model is ready, otherwise the message for the client."""
    if _nlp is not None:
        return None
    return _load_error or _MODEL_MISSING


def extract_policy(headline):
    """Return the petrol change named in the headline, or an unclear result.

    An unclear result has no direction, value, or unit. Nothing is guessed.
    """
    if not isinstance(headline, str) or headline.strip() == "":
        return _unclear("The headline is empty.")
    if _nlp is None:
        raise ModelNotAvailable(model_error())

    text = headline.strip()
    doc = _nlp(text)

    if _is_uncertain(doc, text):
        return _unclear(
            "The change is only proposed, denied, or said to be unchanged, "
            "so no number was taken."
        )

    subject, label = _subject(text)
    if subject == "tax":
        return _unclear("This headline is about tax, not a petrol price change.")
    if subject == "other":
        return _unclear(
            f"This headline is about {label}, not a petrol price."
        )
    if subject == "none":
        return _unclear("No petrol or fuel price was found in this headline.")

    directions = _directions(doc)
    if len(directions) > 1:
        return _unclear(
            "The headline gives conflicting directions, so no number was taken."
        )

    pair = _one_pair(text)
    if pair == "conflict":
        return _unclear(
            "The headline has conflicting amounts, so no number was taken."
        )

    rupees = _rupee_amounts(text)
    percents = _percent_amounts(text)
    word = directions[0] if directions else None

    if pair is not None:
        new_price, old_price = pair
        delta = abs(new_price - old_price)
        if delta == 0:
            return _unclear(
                "The prices in the headline are the same, so no number was taken."
            )
        extras = [amount for amount in rupees if amount not in (new_price, old_price)]
        extras = [amount for amount in extras if amount != delta]
        if extras or percents:
            return _unclear(
                "The headline has conflicting amounts, so no number was taken."
            )
        numeric = "increase" if new_price > old_price else "decrease"
        if word is not None and word != numeric:
            return _unclear(
                "The headline gives conflicting directions, so no number was taken."
            )
        return _ok(
            fuel=label,
            direction=word or numeric,
            value=delta,
            unit="rupees_per_litre",
            effective_date=_effective_date(text, doc),
            source="from_to",
        )

    distinct_rupees = _distinct(rupees)
    distinct_percents = _distinct(percents)
    if distinct_rupees and distinct_percents:
        return _unclear(
            "The headline has conflicting amounts, so no number was taken."
        )
    if len(distinct_rupees) > 1 or len(distinct_percents) > 1:
        return _unclear(
            "The headline has conflicting amounts, so no number was taken."
        )
    if not distinct_rupees and not distinct_percents:
        return _unclear(
            "A petrol or fuel price is mentioned, but no change amount was found."
        )
    if word is None:
        return _unclear(
            "A price is mentioned, but not whether it rose or fell, "
            "so no number was taken."
        )

    if distinct_rupees:
        value = distinct_rupees[0]
        unit = "rupees_per_litre"
        source = "rupees"
    else:
        value = distinct_percents[0]
        unit = "percent"
        source = "percent"
    if value <= 0:
        return _unclear(
            "The headline does not give a positive change, so no number was taken."
        )
    return _ok(
        fuel=label,
        direction=word,
        value=value,
        unit=unit,
        effective_date=_effective_date(text, doc),
        source=source,
    )


def _is_uncertain(doc, text):
    if _UNCERTAIN_PHRASE.search(text):
        return True
    for token in doc:
        surface = token.lower_
        lemma = token.lemma_.lower()
        if surface in _UNCERTAIN_WORDS or lemma in _UNCERTAIN_WORDS:
            return True
        if surface in ("may", "might") and token.pos_ in ("AUX", "VERB"):
            return True
    return False


def _subject(text):
    petrol = _PETROL.search(text) is not None
    generic_fuel = _FUEL.search(text) is not None
    others = []
    for match in _OTHER.finditer(text):
        label = _OTHER_LABEL[match.group(1).lower()]
        if label not in others:
            others.append(label)
    tax = _TAX.search(text) is not None
    price_phrase = _PRICE_PHRASE.search(text) is not None
    if tax and not price_phrase:
        return "tax", None
    if petrol:
        return "petrol", "petrol"
    if others:
        return "other", others[0]
    if generic_fuel:
        return "fuel", "fuel"
    return "none", None


def _directions(doc):
    found = []
    for index, token in enumerate(doc):
        surface = token.lower_
        lemma = token.lemma_.lower()
        if surface == "up" and index + 1 < len(doc) and doc[index + 1].lower_ == "to":
            continue
        if surface in _INCREASE or lemma in _INCREASE:
            if "increase" not in found:
                found.append("increase")
        if surface in _DECREASE or lemma in _DECREASE:
            if "decrease" not in found:
                found.append("decrease")
    return found


def _one_pair(text):
    pairs = []
    for match in _TO_FROM.finditer(text):
        pairs.append((Decimal(match.group(1)), Decimal(match.group(2))))
    for match in _FROM_TO.finditer(text):
        pairs.append((Decimal(match.group(2)), Decimal(match.group(1))))
    unique = []
    for pair in pairs:
        if pair not in unique:
            unique.append(pair)
    if len(unique) > 1:
        return "conflict"
    if not unique:
        return None
    return unique[0]


def _rupee_amounts(text):
    amounts = []
    for match in _RUPEE.finditer(text):
        raw = match.group(1) or match.group(2)
        amounts.append(Decimal(raw))
    return amounts


def _percent_amounts(text):
    return [Decimal(match.group(1)) for match in _PERCENT.finditer(text)]


def _distinct(amounts):
    unique = []
    for amount in amounts:
        if amount not in unique:
            unique.append(amount)
    return unique


def _effective_date(text, doc):
    found = []
    for candidate in (text, *(ent.text for ent in doc.ents if ent.label_ == "DATE")):
        found.extend(_dates_in(candidate))
    unique = []
    for item in found:
        if item not in unique:
            unique.append(item)
    if len(unique) != 1:
        return None
    return unique[0].isoformat()


def _dates_in(text):
    found = []
    for match in _ISO_DATE.finditer(text):
        found.extend(_safe_date(int(match.group(1)), int(match.group(2)), int(match.group(3))))
    for match in _DMY.finditer(text):
        month = _MONTHS.get(match.group(2).lower())
        if month is not None:
            found.extend(_safe_date(int(match.group(3)), month, int(match.group(1))))
    for match in _MDY.finditer(text):
        month = _MONTHS.get(match.group(1).lower())
        if month is not None:
            found.extend(_safe_date(int(match.group(3)), month, int(match.group(2))))
    return found


def _safe_date(year, month, day):
    if month < 1 or month > 12:
        return []
    if day < 1 or day > calendar.monthrange(year, month)[1]:
        return []
    try:
        return [date(year, month, day)]
    except ValueError:
        return []


def _ok(fuel, direction, value, unit, effective_date, source):
    number = _json_number(value)
    unit_text = "rupees per litre" if unit == "rupees_per_litre" else "percent"
    fuel_text = "petrol" if fuel == "petrol" else "fuel"
    return {
        "status": "ok",
        "fuel": fuel,
        "direction": direction,
        "value": number,
        "unit": unit,
        "effective_date": effective_date,
        "confidence": _confidence(source, fuel),
        "message": (
            f"Understood as a {fuel_text} price {direction} of "
            f"{_num_text(value)} {unit_text}."
        ),
    }


def _unclear(message):
    return {
        "status": "unclear",
        "fuel": None,
        "direction": None,
        "value": None,
        "unit": None,
        "effective_date": None,
        "confidence": 0,
        "message": message,
    }


def _confidence(source, fuel):
    if source == "from_to":
        score = 0.86
    elif source == "percent":
        score = 0.91
    else:
        score = 0.93
    if fuel == "fuel":
        score -= 0.05
    return round(score, 2)


def _json_number(number):
    if number == number.to_integral_value():
        return int(number)
    return float(number)


def _num_text(number):
    if number == number.to_integral_value():
        return str(int(number))
    return format(number.normalize(), "f")
