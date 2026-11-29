"""Code's own reading of a value inside a line: dates, counts, states, choices and emails. Sample data build.

The AI reader returns a value and the line it came from; this module decides whether that value is really in
that line. It is the engine's parser (check_keys.py and score.py never use it).
"""
import datetime as dt
import re

MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9,
          "oct": 10, "nov": 11, "dec": 12}
MONTH_RX = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "fifteenth": 15}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
                "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
                "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}
STATES = {"AL": "alabama", "AK": "alaska", "AZ": "arizona", "AR": "arkansas", "CA": "california", "CO": "colorado",
          "CT": "connecticut", "DE": "delaware", "DC": "district of columbia", "FL": "florida", "GA": "georgia",
          "HI": "hawaii", "ID": "idaho", "IL": "illinois", "IN": "indiana", "IA": "iowa", "KS": "kansas",
          "KY": "kentucky", "LA": "louisiana", "ME": "maine", "MD": "maryland", "MA": "massachusetts",
          "MI": "michigan", "MN": "minnesota", "MS": "mississippi", "MO": "missouri", "MT": "montana",
          "NE": "nebraska", "NV": "nevada", "NH": "new hampshire", "NJ": "new jersey", "NM": "new mexico",
          "NY": "new york", "NC": "north carolina", "ND": "north dakota", "OH": "ohio", "OK": "oklahoma",
          "OR": "oregon", "PA": "pennsylvania", "RI": "rhode island", "SC": "south carolina", "SD": "south dakota",
          "TN": "tennessee", "TX": "texas", "UT": "utah", "VT": "vermont", "VA": "virginia", "WA": "washington",
          "WV": "west virginia", "WI": "wisconsin", "WY": "wyoming"}
# The fixed place table, written before any sample message existed: large US cities and common short forms.
PLACES = {"san francisco": "CA", "sf": "CA", "bay area": "CA", "east bay": "CA", "oakland": "CA", "berkeley": "CA",
          "san jose": "CA", "palo alto": "CA", "menlo park": "CA", "mountain view": "CA", "sunnyvale": "CA",
          "los angeles": "CA", "la": "CA", "santa monica": "CA", "pasadena": "CA", "san diego": "CA",
          "sacramento": "CA", "fresno": "CA", "irvine": "CA", "long beach": "CA", "santa cruz": "CA",
          "portland": "OR", "pdx": "OR", "eugene": "OR", "bend": "OR", "seattle": "WA", "tacoma": "WA",
          "spokane": "WA", "bellevue": "WA", "phoenix": "AZ", "tucson": "AZ", "tempe": "AZ", "scottsdale": "AZ",
          "denver": "CO", "boulder": "CO", "colorado springs": "CO", "las vegas": "NV", "vegas": "NV", "reno": "NV",
          "salt lake city": "UT", "salt lake": "UT", "slc": "UT", "provo": "UT", "chicago": "IL", "boston": "MA",
          "cambridge": "MA", "atlanta": "GA", "raleigh": "NC", "durham": "NC", "charlotte": "NC",
          "minneapolis": "MN", "st paul": "MN", "richmond": "VA", "arlington": "VA", "miami": "FL", "tampa": "FL",
          "orlando": "FL", "philadelphia": "PA", "philly": "PA", "pittsburgh": "PA", "detroit": "MI",
          "madison": "WI", "milwaukee": "WI", "honolulu": "HI", "boise": "ID", "albuquerque": "NM",
          "nashville": "TN", "columbus": "OH", "cleveland": "OH", "kansas city": "MO", "st louis": "MO",
          "austin": "TX", "dallas": "TX", "houston": "TX", "nyc": "NY", "brooklyn": "NY", "manhattan": "NY", "daly city": "CA", "san mateo": "CA", "redwood city": "CA", "burlingame": "CA", "foster city": "CA", "south san francisco": "CA", "san bruno": "CA", "millbrae": "CA", "belmont": "CA", "san carlos": "CA", "half moon bay": "CA", "pacifica": "CA", "emeryville": "CA", "el cerrito": "CA", "richmond, ca": "CA", "albany, ca": "CA", "alameda": "CA", "san leandro": "CA", "hayward": "CA", "fremont": "CA", "union city": "CA", "newark, ca": "CA", "castro valley": "CA", "dublin, ca": "CA", "pleasanton": "CA", "livermore": "CA", "walnut creek": "CA", "concord, ca": "CA", "lafayette, ca": "CA", "orinda": "CA", "danville, ca": "CA", "san ramon": "CA", "martinez": "CA", "vallejo": "CA", "benicia": "CA", "napa": "CA", "sonoma": "CA", "petaluma": "CA", "santa rosa": "CA", "novato": "CA", "san rafael": "CA", "mill valley": "CA", "sausalito": "CA", "marin": "CA", "santa clara": "CA", "cupertino": "CA", "campbell": "CA", "los gatos": "CA", "saratoga": "CA", "milpitas": "CA", "los altos": "CA", "redwood shores": "CA", "east palo alto": "CA", "morgan hill": "CA", "gilroy": "CA", "santa barbara": "CA", "san luis obispo": "CA", "ventura": "CA", "oxnard": "CA", "thousand oaks": "CA", "burbank": "CA", "glendale, ca": "CA", "culver city": "CA", "venice": "CA", "malibu": "CA", "torrance": "CA", "el segundo": "CA", "manhattan beach": "CA", "redondo beach": "CA", "anaheim": "CA", "santa ana": "CA", "costa mesa": "CA", "newport beach": "CA", "huntington beach": "CA", "riverside": "CA", "san bernardino": "CA", "ontario, ca": "CA", "pomona": "CA", "chula vista": "CA", "carlsbad": "CA", "encinitas": "CA", "la jolla": "CA", "escondido": "CA", "oceanside": "CA", "bakersfield": "CA", "stockton": "CA", "modesto": "CA", "davis": "CA", "chico": "CA", "redding": "CA", "monterey": "CA", "salinas": "CA", "santa cruz": "CA", "merced": "CA", "visalia": "CA", "palm springs": "CA", "truckee": "CA", "tahoe": "CA", "sf bay area": "CA", "silicon valley": "CA", "peninsula": "CA", "south bay": "CA", "north bay": "CA", "socal": "CA", "norcal": "CA", "beaverton": "OR", "hillsboro": "OR", "salem": "OR", "ashland": "OR", "corvallis": "OR", "redmond": "WA", "kirkland": "WA", "olympia": "WA", "vancouver, wa": "WA", "everett": "WA", "mesa": "AZ", "chandler": "AZ", "flagstaff": "AZ", "gilbert": "AZ", "aurora": "CO", "fort collins": "CO", "lakewood": "CO", "henderson": "NV", "ogden": "UT", "park city": "UT", "lehi": "UT", "evanston": "IL", "naperville": "IL", "somerville": "MA", "worcester": "MA", "decatur": "GA", "savannah": "GA", "asheville": "NC", "chapel hill": "NC", "st. paul": "MN", "alexandria": "VA", "reston": "VA", "charlottesville": "VA", "norfolk": "VA", "baltimore": "MD", "washington, dc": "DC", "dc": "DC", "seattle area": "WA", "new orleans": "LA", "louisville": "KY", "indianapolis": "IN", "cincinnati": "OH", "ann arbor": "MI", "omaha": "NE", "des moines": "IA", "oklahoma city": "OK", "tulsa": "OK", "little rock": "AR", "birmingham": "AL", "jacksonville": "FL", "fort lauderdale": "FL", "providence": "RI", "hartford": "CT", "new haven": "CT", "burlington": "VT", "portland, me": "ME", "anchorage": "AK", "missoula": "MT", "bozeman": "MT", "cheyenne": "WY", "sioux falls": "SD", "fargo": "ND", "charleston": "SC", "greenville": "SC", "knoxville": "TN", "memphis": "TN", "jersey city": "NJ", "hoboken": "NJ", "newark, nj": "NJ", "wilmington": "DE"}
CHOICES = {
    "payroll.schedule": {
        "weekly": ["weekly", "every week", "each week"],
        "every two weeks": ["every two weeks", "every 2 weeks", "every other week", "every other friday",
                            "biweekly", "bi-weekly", "every second week"],
        "twice a month": ["twice a month", "semi-monthly", "semimonthly", "15th and last", "15th and the last",
                          "1st and 15th", "1st and the 15th", "15th and end of month"],
        "monthly": ["monthly", "once a month", "end of the month", "end of each month"]},
    "setup.waiting_period": {
        "first of month after hire": ["first of the month after hire", "first of month after hire",
                                      "1st of the month after hire", "1st of month after hire",
                                      "first of the month after their start", "first of the month after they start",
                                      "first of the month following hire", "1st of the month following",
                                      "month following date of hire", "month following their date of hire",
                                      "month following hire", "month after date of hire", "month after their hire"],
        "first of month after 30 days": ["30 days", "thirty days", "30-day"],
        "first of month after 60 days": ["60 days", "sixty days", "60-day"],
        "none": ["no wait", "no waiting", "day one", "first day", "date of hire", "immediately"]},
    "payroll.section125": {
        "yes": ["yes", "attached", "on file", "we have one", "we do", "here it is", "have a pop", "have the pop"],
        "no": ["no", "don't have", "do not have", "never set", "we don't"],
        "not sure": ["not sure", "no idea", "don't know", "unsure", "not certain", "no clue", "dunno"]},
}


def fold(s):
    """The only normalizing the quote check allows: runs of spaces and tabs, and curly quotes."""
    s = s.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"[ \t]+", " ", s).strip()


def quote_in_line(quote, line):
    q = fold(quote or "")
    return 2 <= len(q) <= 300 and q in fold(line)


def _year_for(month, day, ref):
    for y in (ref.year, ref.year + 1):
        try:
            d = dt.date(y, month, day)
        except ValueError:
            continue
        if d >= ref - dt.timedelta(days=45):
            return d
    return None


def dates_in(text, ref):
    """Every date the text can mean, read from the message date `ref` (a date). Returns a set of dates and
    whether any was ambiguous or a bare month."""
    t = text.lower()
    found, bare_month = set(), False
    for m in re.finditer(r"\b(\d{4})-(\d{2})-(\d{2})\b", t):
        try:
            found.add(dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
        except ValueError:
            pass
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t):
        a, b, y = int(m.group(1)), int(m.group(2)), m.group(3)
        for mo, da in {(a, b), (b, a)} if a <= 12 and b <= 12 and a != b else {(a, b)}:
            try:
                if y:
                    yy = int(y) + (2000 if len(y) == 2 else 0)
                    found.add(dt.date(yy, mo, da))
                else:
                    d = _year_for(mo, da, ref)
                    if d:
                        found.add(d)
            except ValueError:
                pass
    for m in re.finditer(MONTH_RX + r"\.?,?\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?", t):
        mo, da, y = MONTHS[m.group(1)[:3] if m.group(1)[:4] != "sept" else "sep"], int(m.group(2)), m.group(3)
        try:
            found.add(dt.date(int(y), mo, da) if y else _year_for(mo, da, ref))
        except (ValueError, TypeError):
            pass
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + MONTH_RX + r"\.?(?:,?\s+(\d{4}))?", t):
        mo, da, y = MONTHS[m.group(2)[:3]], int(m.group(1)), m.group(3)
        try:
            found.add(dt.date(int(y), mo, da) if y else _year_for(mo, da, ref))
        except (ValueError, TypeError):
            pass
    for m in re.finditer(r"\b(first|1st)\s+of\s+" + MONTH_RX + r"(?:,?\s+(\d{4}))?", t):
        mo, y = MONTHS[m.group(2)[:3]], m.group(3)
        found.add(dt.date(int(y), mo, 1) if y else _year_for(mo, 1, ref))
    for m in re.finditer(r"\bnext\s+(" + "|".join(WEEKDAYS) + r")\b", t):
        k = WEEKDAYS.index(m.group(1))
        days = (k - ref.weekday()) % 7 or 7
        found.add(ref + dt.timedelta(days=days))
    for m in re.finditer(r"\bthe\s+(1st|first)\b", t):
        nxt = dt.date(ref.year + (ref.month == 12), ref.month % 12 + 1, 1)
        found.add(nxt)
    found.discard(None)
    if not found:
        for m in re.finditer(r"(?<![a-z])" + MONTH_RX + r"(?![a-z])", t):
            mo = MONTHS[m.group(1)[:3]]
            d = dt.date(ref.year + (mo <= ref.month), mo, 1)
            found.add(d)
            bare_month = True
    return found, bare_month


def numbers_in(text):
    out = {int(x) for x in re.findall(r"(?<![\d/.-])(\d{1,3})(?![\d/])", text)}
    for w, n in NUMBER_WORDS.items():
        if re.search(r"\b" + w + r"\b", text.lower()):
            out.add(n)
    return out


def states_in(text):
    out = set()
    for code, name in STATES.items():
        if re.search(r"(?<![A-Za-z])" + code + r"(?![A-Za-z])", text) or re.search(r"\b" + name + r"\b", text.lower()):
            out.add(code)
    for place, code in PLACES.items():
        if re.search(r"(?<![a-z])" + re.escape(place) + r"(?![a-z])", text.lower()):
            out.add(code)
    return out


def choice_in(fact, value, text):
    """The choice `value` for `fact` is stated in `text` by one of its fixed synonyms."""
    t = text.lower()
    return any(re.search(r"(?<![a-z])" + re.escape(s) + r"(?![a-z])", t) for s in CHOICES.get(fact, {}).get(value, []))


def emails_in(text):
    return set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.example\b", text))


def group_in(value, text):
    """A group number value is '<line> <number>' (or 'line:number'); both must be in the text."""
    m = re.fullmatch(r"\s*(medical|dental|vision)[\s:]+([A-Za-z0-9-]{6,14})\s*", str(value), re.I)
    if not m:
        return None
    line, number = m.group(1).lower(), m.group(2)
    return (line, number) if line in text.lower() and number in text else None


def parse_date_value(v):
    try:
        return dt.date.fromisoformat(str(v))
    except ValueError:
        return None
