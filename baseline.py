"""No-AI yardstick for the client-message reader. Sample data only.

Plain keyword and pattern rules that do the same reading job as the AI reader:
the facts a message states, the employee rows it lists, the questions it asks
and the open requests it answers, each with the exact line it came from.
Written from tests/LABELING.md, facts.json and sample/WRITING-RULES.md before
any sample message was seen, then revised once (the same single tuning round the
AI reader got) from the 10 practice clients' messages and this file's own misses
on them; the revision widened general patterns, it adds no per-message strings.
Python 3 standard library only; nothing is sent.
"""
# RULES (one per line)
# R1  Lines starting with ">" are quoted: a fact there counts only if it is not on record and not stated unquoted.
# R2  After the "Forwarded message" marker, From/Date/To lines give nothing and Subject gives only the notice; the forwarded text counts.
# R3  A sentence that is a hypothetical ("if we hire...", "assuming") gives no fact.
# R4  A promise line ("I'll", "will send", "tomorrow") gives no event fact; it can mark a request promised.
# R5  sure is false for a hedge in the clause (I think, probably, should be, maybe, ~, about/around N), a "?" in the sentence, or a bare-month/quarter renewal.
# R6  kind: same if the value is on record; correction if another value is on record and the line says actually/moved/now/instead/correction; else new.
# R7  W-2 count: a number (digits or words) before W-2/employees/people/of us/on payroll, or after headcount/we're; not before hires or contractors, not after "plus".
# R8  Carrier: "carrier/insurer is X", "medical (only,) is with/through X", or a capitalized name ending in Health/Mutual/Assurance/Care on a plan line.
# R9  Renewal date: a full date on a renew/renewal/plan year/effective line, a first of month within 13 months; not after "dated"/"by"/"sent";
#     a bare month or quarter only right after the renewal word (or right before "renewal"), with no document word between ("renewal PDF + March census" is not a date).
# R10 Renewal notice: received when a forwarded subject, an attachment or a notice-forward message names it; a forward of other mail is not a notice.
# R11 Census: received only when a census file is attached (file name has census, or "attached" + census with attachments).
# R12 Audit call: held only in call notes, on a line with audit + walked/went through/presented/reviewed, not a planned call.
# R13 Legal name: "legal name is/: X" (X a name, not "I'd rather...") or a capitalized name ending in Inc/LLC/Corp/Co./PBC that is not a carrier or agency.
# R14 Group number: medical/dental/vision, then group/number/no./#/is/on it words, then a 6-12 letter-digit token with a digit; value "medical 12345678".
# R15 Current broker: "broker/agency is X" or a capitalized name ending in Benefit(s) Group/Partners/Advisors, Insurance Services, Advisors, Agency, Brokerage.
# R16 Signer: "X (aside) will sign/signs/is signing", "have X sign", "signer (for the letter) is/: (me,) X", "Signed by X"; "I'll sign/I'm the one signing"
#     names the writer when the writer's name is on the line. Title: a title word (CEO, founder, head of...) on a signing/title line.
# R17 Signed letter: received from a signing-service line or a signed copy attached; keyed from the line naming the signer.
# R18 New-hire wait: wait words + first of month after hire / 30 days / 60 days / no wait; other day counts as written; "not sure" is firm.
# R19 Payroll tool: Gusto, Rippling, Deel or ADP stated as the payroll tool ("payroll is/runs through X", "we're on X", "runs payroll in X", "X for payroll");
#     a passing mention ("copied out of X", "X-related", "anything in X") is not a fact.
# R20 Payroll admin: "X runs/handles/owns payroll", "payroll ... X (aside) runs it", "payroll is run by X", or "I run payroll" with the writer's name on the line;
#     payroll email: an email on a line naming payroll, the payroll tool or the payroll person.
# R21 Pay schedule: a facts.json schedule synonym on a pay/payroll line (or its continued sentence); a negated one ("stopped doing X") is skipped; first in the line wins.
# R22 Section 125: section 125/POP/premium only/pre-tax + not sure, then no, then yes words.
# R23 Work states: each state name, code or known city in prose with a place word (in, based, remote), also on a line that continues the sentence
#     and on a row-change line ("moved to Reno"); not after "not"/"instead of"; not in list rows or forwarded text.
# R24 Team list: kind team_list or 3+ rows; a row is a name plus a state, type, date or email; contractor if contractor/1099, else w2; start date only if after the message date.
#     The column separator is the first of tab | , ; " - " " / " that splits the row into a name column ("Park City, UT" in a " - " row does not split on the comma).
# R25 Row changes in other messages: "Name's (work) email is x", "Name's email is set up now: x", "Name moved to place", "Name starts date"; only the fields given.
# R26 Questions: each "?" sentence outside quotes and forwarded text unless it only hedges a fact, minus a leading "X asked:" and quote mark;
#     in call notes also "asked/wants to know" with content ("asked a few q's" is not a question).
# R27 Question kind: advice keywords (incl. price judgments like overpaying, staying on the plan) -> advice; setup keywords -> setup; other plan words -> unsure; else setup.
# R28 Requests: answered when the message gives a fact of the request's fact id or ask group (team-list rows answer list, count, states, emails, start dates); promised when a promise line names it or "the rest".
import json
import os
import re
from datetime import date, timedelta

try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "facts.json")) as _f:
        FACTS = {x["id"]: x for x in json.load(_f)["facts"]}
except (OSError, ValueError, KeyError):
    FACTS = {}

MON = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
STATES = dict(x.replace("_", " ").split(":") for x in (
    "alabama:AL alaska:AK arizona:AZ arkansas:AR california:CA colorado:CO connecticut:CT delaware:DE "
    "florida:FL georgia:GA hawaii:HI idaho:ID illinois:IL indiana:IN iowa:IA kansas:KS kentucky:KY "
    "louisiana:LA maine:ME maryland:MD massachusetts:MA michigan:MI minnesota:MN mississippi:MS "
    "missouri:MO montana:MT nebraska:NE nevada:NV new_hampshire:NH new_jersey:NJ new_mexico:NM "
    "new_york:NY north_carolina:NC north_dakota:ND ohio:OH oklahoma:OK oregon:OR pennsylvania:PA "
    "rhode_island:RI south_carolina:SC south_dakota:SD tennessee:TN texas:TX utah:UT vermont:VT "
    "virginia:VA washington:WA west_virginia:WV wisconsin:WI wyoming:WY").split())
CITIES = dict(x.split(":") for x in (
    "san francisco:CA,oakland:CA,berkeley:CA,los angeles:CA,san diego:CA,san jose:CA,sacramento:CA,"
    "palo alto:CA,mountain view:CA,sunnyvale:CA,santa monica:CA,pasadena:CA,irvine:CA,fremont:CA,"
    "santa clara:CA,redwood city:CA,menlo park:CA,long beach:CA,emeryville:CA,san mateo:CA,culver city:CA,"
    "phoenix:AZ,tucson:AZ,scottsdale:AZ,tempe:AZ,seattle:WA,tacoma:WA,spokane:WA,bellevue:WA,portland:OR,"
    "denver:CO,boulder:CO,salt lake city:UT,las vegas:NV,reno:NV,boise:ID,chicago:IL,boston:MA,atlanta:GA,"
    "miami:FL,austin:TX,dallas:TX,houston:TX,nyc:NY,brooklyn:NY,philadelphia:PA,minneapolis:MN,"
    "nashville:TN,raleigh:NC,charlotte:NC,madison:WI,albuquerque:NM,honolulu:HI,"
    # added in the revision: regions and more cities (ambiguous names such as Richmond, Arlington, Dublin, Concord left out)
    "bay area:CA,east bay:CA,silicon valley:CA,alameda:CA,san leandro:CA,hayward:CA,walnut creek:CA,el cerrito:CA,"
    "daly city:CA,pleasanton:CA,livermore:CA,san ramon:CA,castro valley:CA,union city:CA,milpitas:CA,cupertino:CA,"
    "los gatos:CA,campbell:CA,south san francisco:CA,burlingame:CA,san bruno:CA,foster city:CA,san rafael:CA,"
    "novato:CA,petaluma:CA,santa rosa:CA,napa:CA,vallejo:CA,santa cruz:CA,santa barbara:CA,fresno:CA,bakersfield:CA,"
    "riverside:CA,anaheim:CA,burbank:CA,park city:UT,provo:UT,ogden:UT,fort collins:CO,colorado springs:CO,"
    "st paul:MN,saint paul:MN,duluth:MN,durham:NC,norfolk:VA,redmond:WA,kirkland:WA,olympia:WA,eugene:OR,"
    "jersey city:NJ,hoboken:NJ,new york city:NY,manhattan:NY,providence:RI,baltimore:MD,pittsburgh:PA,cleveland:OH,"
    "cincinnati:OH,detroit:MI,ann arbor:MI,milwaukee:WI,st louis:MO,omaha:NE,indianapolis:IN,louisville:KY,"
    "memphis:TN,new orleans:LA,san antonio:TX,fort worth:TX,el paso:TX,oklahoma city:OK,tulsa:OK,orlando:FL,"
    "tampa:FL,jacksonville:FL,anchorage:AK,des moines:IA").split(","))
CODES = set(STATES.values())
CODE_ALIAS = {"SF": "CA", "LA": "CA"}          # in a California startup, "LA" is Los Angeles
AMBIG = {"OK", "ME", "IN", "HI", "ID", "OR", "AL", "DE", "PA", "MA", "MD", "OH"}   # in prose only after "in"
PLACE_RE = re.compile(r"\b(" + "|".join(sorted(map(re.escape, list(STATES) + list(CITIES)), key=len, reverse=True)) + r")\b", re.I)
ABROAD_RE = re.compile(r"\b(abroad|overseas|canada|mexico|uk|london|india|germany|berlin|brazil|portugal|lisbon|spain|"
                       r"poland|philippines|argentina|colombia|toronto|ireland|france|netherlands|ukraine)\b", re.I)
PLACE_WORD = re.compile(r"\b(in|based|remote|from|out of|lives?|living|works?|working|office|moved|moving|relocat\w*|located)\b", re.I)

EMAIL_RE = re.compile(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+")
NAME = r"[A-Z][a-z'’-]+(?:\s+[A-Z][a-z'’-]+){0,2}"
STOP = {"I", "We", "Our", "The", "They", "He", "She", "It", "Also", "And", "So", "Then", "Hi", "Hey", "Thanks", "Please",
        "Just", "Who", "Dear", "Your", "My", "This", "That", "Yes", "No", "Ok", "Okay", "Plus", "But", "Payroll", "Email", "Note", "Fyi", "Me"}
TOOLS = {"gusto": "Gusto", "rippling": "Rippling", "deel": "Deel", "adp": "ADP"}
# the tool counts only as the object of a payroll statement: "payroll is / runs through X", "we're on X", "runs payroll in X"
TOOL_FRAME = re.compile(r"(?:\bpayroll(?:['’]s|\s+is|\s+are|\s+runs?|\s+goes|\s+(?:tool|system|provider|platform|software)\s+is)?|"
                        r"\bwe(?:['’]re|\s+are)|\bwe\s+(?:use|run\s+payroll)|\busing|\b(?:runs?|does|do)\s+payroll)"
                        r"(?:\s+(?:in|on|with|through|thru|via|using))?\s*$", re.I)
TOOL_AFTER = re.compile(r"^\s*(?:for|is our|handles|runs|does)\s+(?:our\s+|the\s+)?payroll", re.I)
AGENCY = r"(?:Benefits?\s+(?:Group|Partners|Advisors|Solutions|Consulting)|Benefits|Insurance\s+(?:Services|Agency|Brokers)|Advisors|Agency|Brokerage)"
CARRIER_END = r"(?:Health(?:care|\s+Plans?)?|HealthCare|Mutual|Assurance|Care)"
CAPNAME = r"[A-Z][\w&'’-]*(?:\s+(?:of\s+|&\s+)?[A-Z][\w&'’-]*){0,3}"
NOT_ENTITY = re.compile(r"\b(Inc|LLC|Corp|Benefits|Advisors|Agency|Brokerage|Insurance Services|Gusto|Rippling|Deel|ADP)\b")
TITLE = (r"(?:co-?founder\s*(?:&|and|/)\s*ceo|founder\s*(?:&|and|/)\s*ceo|ceo\s*(?:&|and|/)\s*co-?founder|co-?founder|"
         r"founder|ceo|coo|cfo|cto|president|vp of [a-z]+|head of [a-z]+(?: (?:&|and) [a-z]+)?|"
         r"(?:managing |executive )?director(?: of [a-z]+)?|chief [a-z]+ officer|managing partner|general manager|owner)")
NUMWORDS = dict({w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                            "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())},
                thirty=30, forty=40, fifty=50)

HEDGE_RE = re.compile(r"\b(i think|i believe|probably|should be|maybe|might be|i guess|if i recall|iirc|not 100|"
                      r"pretty sure|roughly|approx\w*|give or take|or so)\b|\d\s*ish\b", re.I)
NEAR_HEDGE = re.compile(r"(\b(?:about|around)\s*|~\s*)$", re.I)
CORRECTION_RE = re.compile(r"\b(actually|correction|corrected|moved|now|instead|changed?|updated?|scratch that|typo|wrong|rather)\b|\bnot\s+\S+,?\s+it'?s\b", re.I)
PROMISE_RE = re.compile(r"\b(i'll|i will|we'll|we will|will (?:send|forward|get|share|dig|find|grab|follow|sign|confirm|check|ask)|"
                        r"gonna|going to send|let me (?:dig|find|check|grab|get|ask)|tomorrow|next week|later today|"
                        r"later this week|tonight|by (?:mon|tue|wed|thu|fri)\w*|by eod|end of (?:the )?(?:day|week)|shortly|asap|get back to you)\b", re.I)
HYPO_RE = re.compile(r"\bif\s+(?:we|they|you|i)\s+(?:\w+\s+){0,2}?(?:hire|add|grow|get|bring|switch|go)\w*|\bassuming\b|\bsuppose\b", re.I)
ADVICE_RE = re.compile(r"should (?:we|i)|which (?:plan|option|one|carrier|tier)|is it worth|worth it|worth adding|recommend|"
                       r"can (?:\w+\s+){0,3}(?:join|enroll|be added|be covered|get on)|\bcover(?:ed|s|age)?\b|\bnormal\b|better off|"
                       r"good deal|is (?:this|that|it) (?:a )?(?:good|bad|high|ok|okay|reasonable)|make sense to|"
                       r"add (?:dental|vision|an? hsa|hsa|fsa)|drop (?:dental|vision|the)|switch(?:ing)? (?:to|plans|carriers)|"
                       r"\bhsa\b|\bppo\b|\bhmo\b|eligib|qualif|deductible|premium|increase|going up|too (?:high|much|expensive)|"
                       r"cheaper|compare|what happens to|required to offer|have to offer|dependents?|spouse|domestic partner|kids|"
                       r"overpa\w*|over-pa\w*|paying too much|too much for|pric(?:e|es|ing)\b|\brates?\b|stay on|remain on", re.I)
SETUP_RE = re.compile(r"\bwhen\b|how long|timeline|what (?:else )?do you need|do you need|\bsend\b|\bsign|\bdocs?\b|document|"
                      r"\bform\b|deadline|next step|\bwhere\b|who should|how do (?:i|we)|what time|\bcall\b|schedule|census|"
                      r"\blist\b|email|group number|legal name|status|did you get|receive", re.I)
TOPIC_RE = re.compile(r"plan|dental|vision|medical|benefit|insurance|carrier|broker", re.I)
QWORD_RE = re.compile(r"^\W*(what|when|how|should|can|could|do|does|did|is|are|will|would|which|who|why|any)\b", re.I)

def places(text, prose):
    """State codes found in text, as (start, end, code); prose mode is stricter."""
    out, taken, paired = [], set(), set()
    for m in PLACE_RE.finditer(text):
        name = m.group(1).lower()
        if prose and name in STATES and re.match(r"\s+[A-Z][a-z]", text[m.end():]):
            continue                                    # "Georgia Lee" is a person
        code = STATES.get(name) or CITIES[name]
        pair = re.match(r",?\s+([A-Z]{2})\b", text[m.end():])
        if name in CITIES and pair and pair.group(1) == code:
            paired.add(m.end() + pair.start(1))         # "Durham, NC": the code is the shortest span that states the state
            continue
        out.append((m.start(), m.end(), code))
        taken.update(range(m.start(), m.end()))
    for m in re.finditer(r"\b([A-Z]{2})\b", text):
        tok = m.group(1)
        code = CODE_ALIAS.get(tok) or (tok if tok in CODES else None)
        if code and m.start() not in taken and (m.start() in paired or not (prose and tok in AMBIG and not re.search(r"\bin\s+$", text[:m.start()]))):
            out.append((m.start(), m.end(), code))
    return sorted(out)

DATE_PATTERNS = [
    ("iso", re.compile(r"\b(20\d\d)-(\d{1,2})-(\d{1,2})\b")),
    ("slash", re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b")),
    ("of", re.compile(r"\b(?:the\s+)?(first|1st|\d{1,2})(?:st|nd|rd|th)?\s+of\s+" + MON + r"(?:,?\s+(20\d\d))?", re.I)),
    ("md", re.compile(r"\b" + MON + r",?\s+(?:the\s+)?(\d{1,2}|first)(?:st|nd|rd|th)?(?!\d)(?:,?\s+(20\d\d))?", re.I)),   # "March, the 1st"
    ("dm", re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+" + MON + r"(?:,?\s+(20\d\d))?\b", re.I)),
    ("my", re.compile(r"\b" + MON + r"\s+(20\d\d)\b", re.I)),
    ("mon", re.compile(r"\b" + MON + r"(?![a-z])", re.I)),
    ("q", re.compile(r"\bQ([1-4])\b")),
    ("wd", re.compile(r"\b(?:next|this)\s+(" + "|".join(WEEKDAYS) + r")\b", re.I))]

def _mon(word):
    return "jan feb mar apr may jun jul aug sep oct nov dec".split().index(word.lower()[:3]) + 1

def _ymd(kind, g):
    """(month, day, year or None, loose) for one date match; loose = bare month or quarter."""
    return {"iso": lambda: (int(g[1]), int(g[2]), g[0], False), "slash": lambda: (int(g[0]), int(g[1]), g[2], False),
            "of": lambda: (_mon(g[1]), 1 if g[0].lower() in ("first", "1st") else int(g[0]), g[2], False),
            "md": lambda: (_mon(g[0]), 1 if g[1].lower() == "first" else int(g[1]), g[2], False),
            "dm": lambda: (_mon(g[1]), int(g[0]), g[2], False),
            "my": lambda: (_mon(g[0]), 1, g[1], True), "mon": lambda: (_mon(g[0]), 1, None, True),
            "q": lambda: (3 * int(g[0]) - 2, 1, None, True)}[kind]()

def find_dates(text, ref, strict=False):
    """All dates in text as (start, end, date, loose). A missing year is the next occurrence (strict: after ref)."""
    out, taken = [], set()
    for kind, rx in DATE_PATTERNS:
        for m in rx.finditer(text):
            if taken & set(range(m.start(), m.end())) or (kind == "mon" and m.group(1).lower() == "may" and m.group(1) != "May"):
                continue                                # overlap, or the verb "may"
            if kind == "wd":
                dt, loose = ref + timedelta(days=((WEEKDAYS.index(m.group(1).lower()) - ref.weekday()) % 7) or 7), False
            else:
                mo, d, y, loose = _ymd(kind, m.groups())
                try:
                    dt = date(int(y) + (2000 if int(y) < 100 else 0) if y else ref.year, mo, d)
                    if not y and (dt <= ref if strict or loose else dt < ref):
                        dt = date(dt.year + 1, mo, d)
                except ValueError:
                    continue
            out.append((m.start(), m.end(), dt, loose))
            taken.update(range(m.start(), m.end()))
    return sorted(out)

def sentence(text, start, end, commas=False):
    """The sentence (or, with commas, the clause) around a span, keeping a trailing '?'."""
    stops = (". ", "; ", "! ", "? ", " - ") + ((", ",) if commas else ())
    left = max([text.rfind(b, 0, start) + len(b) for b in stops if text.rfind(b, 0, start) >= 0] + [0])
    rights = [i for i in [text.find(b.strip() if b != " - " else b, end) for b in stops] if i >= 0]
    return text[left:min(rights) + 1 if rights else len(text)]

def clean_name(s):
    """Drop leading and trailing stop words and a trailing 's, keeping the text exactly as written."""
    s = re.sub(r"['’]s$", "", s.strip())
    while re.match(r"(\S+)\s+", s) and re.match(r"(\S+)", s).group(1) in STOP:
        s = s[re.match(r"\S+\s+", s).end():]
    while re.search(r"\s+(\S+)$", s) and re.search(r"\s+(\S+)$", s).group(1) in STOP:     # "Ambervane Health I (think)"
        s = s[:re.search(r"\s+(\S+)$", s).start()]
    return "" if s in STOP else s

def named(fid, m, v):
    """A fact tuple whose quote is the cleaned value v inside group 1 of match m."""
    s = m.start(1) + m.group(1).find(v)
    return fid, v, s, s + len(v), False

def first_entity(fid, pats, t, ok):
    """The first capitalized name any pattern captures that passes ok(value, match)."""
    for m in (m for p in pats for m in re.finditer(p, t)):
        v = clean_name(m.group(1).rstrip(".,"))
        if v and ok(v, m):
            yield named(fid, m, v)
            return

# ---------- facts: one extractor per family, each yields (fact, value, start, end, loose) ----------
def x_count(t, c):
    rx = (r"(?<![\w/-])(\d{1,3}|" + "|".join(NUMWORDS) + r")\s*\+?\s*(?:full[- ]time\s+)?(?:w-?2s?\b(?:\s+employees)?|employees|"
          r"people|staff|folks|of us|on payroll|team members|ftes?\b|-?person team|heads\b)")
    for m in re.finditer(rx, t, re.I):
        before, after = t[max(0, m.start() - 16):m.start()].lower(), t[m.end():m.end() + 14].lower()
        if re.search(r"(hire|hiring|adding|add|another|more|new|plus)\s*$", before) or re.match(r"\s*(starting|start|joining|contractor)", after):
            continue
        n = int(m.group(1)) if m.group(1).isdigit() else NUMWORDS[m.group(1).lower()]
        if 1 <= n <= 200:
            yield "audit.w2_count", n, m.start() - (t[m.start() - 1:m.start()] == "~"), m.end(), False
    for m in re.finditer(r"\b(?:headcount|w-?2 count|team size|employee count|we're|we are)\s*(?:now\s+)?(?:is|of|:|-|=|at)?\s*"
                         r"(~?\s*(\d{1,3}))\b(?!\s*(?:days|weeks|months|years|min))", t, re.I):
        yield "audit.w2_count", int(m.group(2)), m.start(), m.end(), False

def x_carrier(t, c):
    pats = [r"\b(?i:carrier|insurer)\s*(?i:is|:|-|=)\s*(" + CAPNAME + ")",
            r"\b(?i:medical|health plan|health insurance|insurance|plan|coverage|we're|we are|currently)(?i:\s+only)?,?\s+"
            r"(?i:it['’]s\s+|is\s+|are\s+)?(?i:with|through|via)\s+(" + CAPNAME + ")"]
    if re.search(r"carrier|medical|plan|insur|renew|coverage", t, re.I):
        pats.append(r"\b((?:[A-Z][\w&'’-]*\s+){1,3}" + CARRIER_END + r")\b(?!,?\s+(?:Inc|LLC))")
    yield from first_entity("audit.carrier", pats, t, lambda v, m: not NOT_ENTITY.search(v) and v.lower() not in TOOLS and not re.match(MON + "$", v, re.I))

RENEW_WORD = r"renew\w*|plan year|effective|anniversary"
DOC_WORD = re.compile(r"notice|letter|packet|pdf|email|sent|mailed|dated|paperwork|census|end of|since|ago|last", re.I)

def x_renewal(t, c):
    if not re.search(RENEW_WORD, t, re.I):
        return
    for s, e, dt, loose in find_dates(t, c["ref"], strict=True):
        if re.search(r"\b(dated|by|before|until|sent|mailed|emailed|received|out)\s+(?:on\s+)?$", t[:s], re.I) or \
                not (dt.day == 1 and c["ref"] < dt <= c["ref"] + timedelta(days=400)):
            continue
        if loose:                                       # a bare month must sit right after the renewal word, or right before "renewal"
            gap = re.search(r"(?:" + RENEW_WORD + r")\b([^.;]{0,30})$", t[:s], re.I)
            if not re.match(r"\s+(?:renewal|plan year)", t[e:], re.I) and not (gap and not DOC_WORD.search(gap.group(1))):
                continue
        yield "audit.renewal_date", dt.isoformat(), s, e, loose
        return

def x_events(t, c):
    low = t.lower()
    if c["promise"]:
        return
    if not c["notice_done"] and (c["fwd_subject"] == c["i"] or (not c["fwd_subject"] and c["notice_attached"] and "renewal" in low and not c["header"])):
        m = re.search(r"renewal(?:\s+notice|\s+letter)?", t, re.I)
        if m:
            c["notice_done"] = True
            yield "audit.renewal_notice", "received", m.start(), m.end(), False
    if "census" in low and ("census" in c["attach"] or (c["attach"] and re.search(r"attach|here'?s|here is|enclosed", low))):
        m = re.search(r"census(?:\s+file)?", t, re.I)
        yield "audit.census", "received", m.start(), m.end(), False
    a = re.search(r"walked|walk(?:ed)? (?:through|thru)|went (?:through|over)|presented|reviewed|walkthrough|walk-through|showed", low)
    if c["call_notes"] and a and "audit" in low and not re.search(r"\b(will|next|schedul\w*|booked|plan to|tomorrow)\b", low):
        b = re.search(r"(?:cost\s+)?audit", low)
        yield "audit.call_held", "held", min(a.start(), b.start()), max(a.end(), b.end()), False
    signed_msg = c["kind"] == "signed_letter" or c["channel"] == "esign" or "signed" in c["attach"]
    if signed_msg and not c["signed_done"] and c["signed_line"] in (None, c["i"]) and \
            re.search(r"signed by|all parties have signed|signed (?:copy|letter|bor)", low):
        m = re.search(r"[Ss]igned by\s+" + NAME, t) or re.search(r"(?:all parties have )?signed(?: copy| letter)?", t, re.I)
        c["signed_done"] = True
        yield "bor.signed_letter", "received", m.start(), m.end(), False

def x_legal(t, c):
    m = re.search(r"\b(?i:legal name)(?:\s+(?:is|reads)|\s*[:=-])\s*([A-Z](?:[^;()]*?(?:Inc|Co|Corp|Ltd)\.|[^.;()]*))", t)
    if m and not re.match(r"(?:I|I['’]\w+|We|It|That|This|They|She|He)\b", m.group(1)):     # "Legal name I'd rather..." is not a name
        yield named("bor.legal_name", m, m.group(1).rstrip(" ,"))
        return
    for m in re.finditer(r"\b((?:[A-Z][\w&'’.-]*\s+){0,5}[A-Z][\w&'’.-]*,?\s+(?:Inc\.?|LLC|L\.L\.C\.|Corp\.?|Corporation|Co\.|PBC))(?!\w)", t):
        v = clean_name(m.group(1))
        if v and not re.search(r"Health|Insurance|Benefits|Advisors|Mutual|Agency|Brokerage|Assurance", v):
            yield named("bor.legal_name", m, v)
            return

def x_groups(t, c):
    found, sep = False, r"[\s,:#().=-]*"
    words = r"(?:plan|coverage|group|grp|number|num|no|id|is|was|on|it)\b\.?"   # "Medical, group number", "group number on it is"
    rx = r"\b(medical|dental|vision)\b" + sep + r"(?:" + words + sep + r"){0,6}([A-Za-z0-9]{6,12})\b"
    for m in re.finditer(rx, t, re.I):
        if re.search(r"\d", m.group(2)):
            found = True
            yield "bor.group_numbers", m.group(1).lower() + " " + m.group(2), m.start(), m.end(), False
    cov = re.findall(r"\b(medical|dental|vision)\b", t, re.I) or c["prev_cov"]     # a coverage word here or just above
    m = None if found else re.search(r"\bgroup\b[^0-9A-Za-z]*(?:number|no\.?|#|id)?[\s:#.-]*([A-Za-z0-9]{6,12})\b", t, re.I)
    if m and re.search(r"\d", m.group(1)) and len(set(x.lower() for x in cov)) == 1:
        here = re.search(r"\b(medical|dental|vision)\b", t[:m.start()], re.I)       # quote from the coverage word when it is on this line
        yield "bor.group_numbers", cov[0].lower() + " " + m.group(1), here.start() if here else m.start(), m.end(), False

def x_broker(t, c):
    pats = [r"\b(?i:current\s+broker|our\s+broker|broker|agency)\s*(?i:is|:|-|=)\s*(" + CAPNAME + ")",
            r"\b((?:[A-Z][\w&'’-]*\s+){1,3}" + AGENCY + r"(?:,?\s+(?:LLC|Inc\.?))?)(?!\w)"]
    yield from first_entity("bor.current_broker", pats, t, lambda v, m: not re.search(r"(?:\bto|with you|joining)\s+$", t[:m.start(1)], re.I))

def x_signer(t, c):
    if not re.search(r"\bsign|title", t, re.I):
        return
    aside = r"(?:\s*\([^)]{1,40}\))?"                   # "Henrike Ashcombe (also cc) signs"
    found = False
    for p in (r"(" + NAME + r")" + aside + r",?(?:\s*(?:our\s+|the\s+)?[^,]{1,40},)?\s+(?:will|can|would|is going to|should)\s+(?:be\s+)?(?:sign|signing|the signer|the one signing)\b",
              r"(" + NAME + r")" + aside + r"(?:'ll|\s+signs|\s+is signing|\s+is the signer|\s+to sign)\b",
              r"\b(?:have|let|get)\s+(" + NAME + r")\s+sign\b",
              r"\b(?i:signer|signatory)\b[^.:;]{0,40}?(?:\s+(?i:is|will be|would be)|\s*[:=-])\s*(?:(?i:me|myself),?\s+)?(" + NAME + ")",   # "signer for the broker letter is me, X"
              r"\b(?i:signing)\s*(?i:is|:|-|=|will be|would be)\s*(" + NAME + ")",
              r"\b[Ss]igned by\s+(" + NAME + ")"):
        m = re.search(p, t)
        v = clean_name(m.group(1)) if m else ""
        if len(v) > 1 and v not in STOP:
            found = True
            yield named("bor.signer_name", m, v)
            break
    me = c.get("from_name") or ""
    if not found and me and not c["call_notes"] and me in t and \
            re.search(r"\bI(?:['’]ll|\s+will|['’]m|\s+am)\s+(?:be\s+)?(?:the\s+one\s+)?(?:sign|signing|the\s+signer)\b|\b(?i:signer)\b[^.:;]{0,40}?(?:\s+is|:)\s*(?i:me)\b", t):
        s = t.index(me)                                 # "I'll be the one signing... Ingrith Treloar, CEO."
        yield "bor.signer_name", me, s, s + len(me), False
    m = None if c["kind"] == "signed_letter" else re.search(r"\b(" + TITLE + r")\b", t, re.I)
    if m:
        yield named("bor.signer_title", m, m.group(1).strip())

def x_wait(t, c):
    if not re.search(r"\bwait|new hires?|eligib|benefits start|coverage start", t, re.I):
        return
    for rx, val in ((r"not sure|no idea|don'?t know|unsure", "not sure"),
                    (r"first of (?:the )?month (?:after|following) (?:the )?(?:date of )?(?:hire|start|hiring)", "first of month after hire"),
                    (r"\b(?:30|thirty)\s*days", "first of month after 30 days"), (r"\b(?:60|sixty)\s*days", "first of month after 60 days"),
                    (r"\b\d{2,3}\s*days", None), (r"no wait\w*|no waiting|immediately|day one|first day", "none")):
        m = re.search(rx, t, re.I)
        if m:
            yield "setup.waiting_period", val or m.group(0), m.start(), m.end(), False
            return

def x_payroll(t, c):
    low = t.lower()
    for m in re.finditer(r"\b(gusto|rippling|deel|adp)\b", t, re.I):
        if TOOL_FRAME.search(t[max(0, m.start() - 40):m.start()]) or TOOL_AFTER.match(t[m.end():]):
            yield "payroll.tool", TOOLS[m.group(1).lower()], m.start(), m.end(), False
            break
    verb = r"(?:runs|handles|does|manages|owns|is in charge of|takes care of|processes)"
    found = False
    for p in (r"(" + NAME + r")(?:\s*\([^)]*\))?\s+" + verb + r"\s+(?:our\s+|the\s+)?payroll",
              r"(?i:payroll)\b.*?\b(" + NAME + r")(?:\s*\([^)]*\))?,?\s+" + verb + r"\s+it\b",     # "payroll is Gusto. X (cc'd) runs it"
              r"(?i:payroll)\s+(?:is\s+)?(?:run|handled|done|managed|owned)\s+by\s+(" + NAME + ")",
              r"(?i:payroll)\s*(?i:person|admin|contact|lead)?\s*(?i:is|:|-|=)\s*(" + NAME + ")"):
        m = re.search(p, t)
        v = clean_name(m.group(1)) if m else ""
        if v and v.lower() not in TOOLS and not re.match(MON, v, re.I):
            c["admin"], found = v, True
            yield named("payroll.admin_name", m, v)
            break
    me = c.get("from_name") or ""
    if not found and me and me in t and not c["call_notes"] and \
            re.search(r"\bI\s+(?:run|handle|do|manage|own|process)\s+(?:our\s+|the\s+)?payroll\b|(?i:payroll)\b.*\bI\s+(?:run|handle|do|manage|own)\s+it\b", t):
        s = t.index(me)                                 # "Radka Dobrava here - I run payroll"
        c["admin"] = me
        yield "payroll.admin_name", me, s, s + len(me), False
    e = EMAIL_RE.search(t)
    named_here = not c["row_change"] and (re.search(r"\b(gusto|rippling|deel|adp)\b", low) or any(a and a in t for a in [c.get("admin")] + c["admins"]))
    if e and ("payroll" in low or named_here):           # on a row-change line the email is that person's, not payroll's
        yield "payroll.admin_email", e.group(0), e.start(), e.end(), False
    if re.search(r"\bpay|paid|payroll|\brun|cycle|schedule|paycheck", (c["cont"] + " " + low).lower()):
        hits, taken = [], set()
        for s in sorted(FACTS.get("payroll.schedule", {}).get("synonyms", []), key=len, reverse=True):
            for m in re.finditer(r"\b" + re.escape(s) + r"\b", low):
                if taken & set(range(m.start(), m.end())):
                    continue                            # "weekly" inside "biweekly"
                taken.update(range(m.start(), m.end()))
                if not re.search(r"\b(?:stopped|no longer|used to|not|never|instead of|switched from|moved off|quit)\b(?:\s+\w+)?\s*$",
                                 (c["cont"] + " " + t[:m.start()])[-40:], re.I):
                    hits.append((m.start(), m.end(), s))
        if hits:
            st, en, s = min(hits)                       # the first schedule stated, skipping one said to be stopped
            val = next(v for v, keys in (("every two weeks", ("two weeks", "other", "biweekly", "bi-weekly")),
                                         ("twice a month", ("twice", "semi", "15th")), ("weekly", ("week",)),
                                         ("monthly", ("month",))) if any(k in s for k in keys))
            yield "payroll.schedule", val, st, en, False
    k = re.search(r"section\s*125|\b125\b|\bpop\b|premium[- ]only|pre-?tax|cafeteria", low)
    for rx, val in ((r"not sure|no idea|don'?t know|unsure|not certain|no clue", "not sure"),
                    (r"\b(no|nope|don'?t have|do not have|never|none|haven'?t)\b", "no"), (r"\b(yes|yep|we have|we do|have one|attached)\b", "yes")):
        a = re.search(rx, low) if k else None
        if a:
            yield "payroll.section125", val, min(k.start(), a.start()), max(k.end(), a.end()), False
            break

def x_states(t, c):
    lead = " ".join(c["cont"].split()[-3:])             # "...plus a handful in" / "  Richmond, VA and ..."
    if not c["in_fwd"] and (PLACE_WORD.search(t) or (lead and PLACE_WORD.search(lead))):
        moving = re.search(r"\b(moved|moving|relocat\w*)\b", t, re.I)
        for s, e, code in places(t, prose=True):
            before = t[:s]
            if re.search(r"\b(?:not|no longer(?: in| based in)?|instead of|rather than)\s+$", before, re.I) or \
                    (moving and re.search(r"\bfrom\s+$", before, re.I)):
                continue                                # "he's Nevada, not Sacramento": the old place
            yield "payroll.work_states", code, s, e, False

EXTRACTORS = [x_count, x_carrier, x_renewal, x_events, x_legal, x_groups, x_broker, x_signer, x_wait, x_payroll, x_states]

# ---------- employee rows ----------
ROWNAME = re.compile(r"^[A-Z][a-zA-Z'’.-]*(?:\s+(?:[A-Z][a-zA-Z'’.-]*|de|van|von|del|da|di|le)){1,3}$")
TYPE_RE = re.compile(r"\b(w-?2|1099|contractor|contract|employee|full[- ]time|part[- ]time|ft|pt|fte|owner|intern)\b", re.I)
CONTRACTOR_RE = re.compile(r"\b(1099|contractor|contract|freelance\w*)\b", re.I)
UPDATES = [("email", re.compile(r"\b([A-Z][a-z'’-]+(?:\s+[A-Z][a-z'’-]+)?)(?:['’]s\s+(?:work\s+)?(?:email|e-mail|inbox|address)\b[^@\n]{0,40}?|"
                                r"(?:\s+(?:work\s+)?email)?\s*(?:is|:|-|=)\s*)(" + EMAIL_RE.pattern + ")")),   # "Junia's work email is set up now: x"
           ("state", re.compile(r"\b(" + NAME + r")\s+(?:has\s+|just\s+)?(?:moved|is moving|relocated|now lives|is now based|is now)\s+(?:to|in)\s+(.+)")),
           ("start_date", re.compile(r"\b(" + NAME + r")(?:['’]s start date is|\s+starts|\s+is starting|\s+will start|\s+joins|\s+is joining)\s+(?:on\s+)?(.+)"))]

def _start(text, ref):
    if not re.search(r"\bstarted\b", text, re.I):
        return next((d.isoformat() for _, _, d, loose in find_dates(text, ref) if not loose and d >= ref), None)

def parse_row(text, ref):
    """One pasted team-list row as a dict, or None when the line is not a row."""
    s = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", text).rstrip()
    low = s.lower()
    if not s or "?" in s or re.search(r"\b(payroll|sign\w*|runs|handles)\b", low) or \
            ("name" in low and re.search(r"email|state|type|location", low) and "@" not in s):
        return None                                     # prose, a question or the header row
    name, split = None, False
    for sep in [x for x in ("\t", "|", ",", ";", " - ", " / ") if x in s] + [None]:
        parts = [p.strip() for p in (s.split(sep) if sep else re.split(r"\s{2,}", s)) if p.strip()]
        split = split or len(parts) > 1
        name = next((p for p in (parts if len(parts) > 1 else []) if ROWNAME.match(p) and not TYPE_RE.search(p)
                     and not [x for x in places(p, False) if x[0] == 0 and x[1] == len(p)]), None)
        if name:
            break                                       # the first separator that yields a name column
    m = None if split else re.match(r"([A-Z][a-z'’.-]+(?:\s+[A-Z][a-z'’.-]+){1,2})\b", s)
    if m:                                               # space-separated row: leading capitalized words, minus a city
        name, pl = m.group(1), places(m.group(1), False)
        name = name[:pl[-1][0]].strip() if pl and pl[-1][1] == len(name) else name
        name = name if len(name.split()) > 1 else None
    if not name:
        return None
    email = EMAIL_RE.search(s)
    rest = s.replace(name, " ", 1).replace(email.group(0) if email else "\0", " ")
    abroad, pl, start = ABROAD_RE.search(rest), places(rest, False), _start(rest, ref)
    if email or pl or abroad or TYPE_RE.search(rest) or start:
        return {"name": name, "state": None if abroad or not pl else pl[0][2], "type": "contractor" if CONTRACTOR_RE.search(rest) else "w2",
                "start_date": start, "email": email.group(0) if email else None}

def find_employees(msg, lines, body, ref):
    """Rows of a pasted team list (R24), else single-field row changes (R25)."""
    full = [(i, r) for i, r in ((i, parse_row(lines[i - 1], ref)) for i in body) if r]
    if msg.get("kind") == "team_list" or len(full) >= 3:
        return [dict({"line": i}, **{k: v for k, v in r.items() if k != "state" or v}) for i, r in full], True
    rows = []
    for i, (field, rx) in ((i, u) for i in body for u in UPDATES):
        m = rx.search(lines[i - 1])
        name = clean_name(m.group(1)) if m and "payroll" not in lines[i - 1].lower() else ""
        pl = places(m.group(2), False) if name and field == "state" else None
        val = None if not name or name in STOP else m.group(2) if field == "email" else (pl[0][2] if pl else None) if field == "state" else _start(m.group(2), ref)
        if val:
            rows.append({"line": i, "name": name, field: val})
    return rows, False

# ---------- questions ----------
Q_PREFIX = re.compile(r"^[\s*•-]*(?:(?:[A-Z][a-z]*\.?\s*){0,2}(?::|asked|asks|wants to know|wanted to know)"     # "E asked: \"..."
                      r"(?:\s+(?:if|whether|about))?\s*:?\s*)?(?:q:\s*)?[\"“]?", re.I)

def qkind(q):
    return "advice" if ADVICE_RE.search(q) else "setup" if SETUP_RE.search(q) else "unsure" if TOPIC_RE.search(q) else "setup"

def find_questions(msg, lines, body, spans, call_notes):
    out, spec = [], (msg.get("from_name") or "").split()[:1]
    for i in body:
        t = lines[i - 1]
        for m in (re.finditer(r"[^.?!]*\?", t) if "?" in t else []):
            s = m.start() + Q_PREFIX.match(m.group(0)).end()
            q = t[s:m.end()].strip()
            s = t.index(q, s) if q else s
            fact_inside = any(s <= fs and fe <= s + len(q) for fs, fe in spans.get(i, []))
            if len(q) > 1 and not (fact_inside and not QWORD_RE.search(q)):    # "renewal is 3/1?" only hedges a fact
                out.append({"line": i, "quote": q, "kind": qkind(q)})
        m = None if "?" in t or not call_notes else \
            re.search(r"\b(?:asked|asks|wants to know|wanted to know|wondering|wondered|q:|question:)\s*(?:if|whether|about|re:?)?\s*(.+)", t, re.I)
        if m and re.match(r"(?:a few|a couple|some|several|many|a lot|a bunch|a question|questions|q['’]?s)\b", m.group(1), re.I):
            m = None                                    # "asked a few q's on the summary page" names no question
        if m and not re.search(r"\b(i|we)\s+$", t[:m.start()], re.I) and not (spec and spec[0] in t[:m.start()]) and m.group(1).strip(" ."):
            out.append({"line": i, "quote": m.group(1).strip().rstrip("."), "kind": qkind(m.group(1))})
    return out

# ---------- requests ----------
GENERIC = {"plan", "list", "name", "people", "team", "employees", "medical", "benefits", "does", "runs", "handles", "sign",
           "signs", "title", "group", "notice", "renewal", "renew", "of us", "pop", "125", "@", "wait", "eligible", "effective"}

def topic_words(req):
    f = FACTS.get(req.get("fact"), {})
    words = {f.get("label", "").lower(), re.sub(r"^(the|your|who)\s+", "", f.get("phrase", "").lower()), str(req.get("label") or "").lower()}
    words |= {s for s in f.get("synonyms", []) if len(s) >= 4 and s not in GENERIC}
    words |= {"setup.work_emails": {"email"}, "setup.start_dates": {"start"}, "audit.employee_list": {"list", "roster"}}.get(req.get("fact"), set())
    return {w for w in words if w}

def answer_for(req, facts, rows, is_list, lines):
    fid, val = req.get("fact"), str(req.get("value") or "")
    field = {"setup.work_emails": "email", "setup.start_dates": "start_date"}.get(fid)
    for r in rows:
        if (field and r.get(field) and (not val or r["name"] in val or r["name"].split()[0] in val)) or \
                (is_list and fid in ("audit.employee_list", "payroll.work_states", "audit.w2_count")):
            return r["line"], lines[r["line"] - 1].strip()
    group = FACTS.get(fid, {}).get("ask_group", fid)
    for f in facts:
        if (f["fact"] == fid or FACTS.get(f["fact"], {}).get("ask_group") == group) and (
                fid != "bor.group_numbers" or not re.search(r"medical|dental|vision", val) or f["value"].split()[0] in val):
            return f["line"], f["quote"]

def _kind(fid, val, rec, line):
    norm = lambda v: re.sub(r"[\s:]+", " ", str(v)).strip().lower()
    old = [x for v in rec.get(fid, []) for x in (v if isinstance(v, list) else [v])]
    if any(norm(v) == norm(val) for v in old):
        return "same"
    if not old or fid == "payroll.work_states" or (fid == "bor.group_numbers" and not any(norm(v)[:6] == norm(val)[:6] for v in old)):
        return "new"                                    # states add up; another coverage line is a new number
    return "correction" if CORRECTION_RE.search(line) else "new"

def reader(msg, record_view, open_requests):
    lines = list(msg.get("lines") or [])
    try:
        ref = date.fromisoformat(str(msg.get("date", ""))[:10])
    except ValueError:
        ref = date.today()
    fwd = next((i for i, t in enumerate(lines, 1) if re.search(r"-{2,}\s*Forwarded message\s*-{2,}", t, re.I)), None)
    quoted = lambda i: lines[i - 1].lstrip().startswith(">")
    rec = {}
    for r in record_view or []:
        rec.setdefault(r.get("fact"), []).append(r.get("value"))
    call_notes = msg.get("kind") == "call_notes" or msg.get("channel") == "call_notes"
    body = [i for i in range(1, len(lines) + 1) if not quoted(i) and not (fwd and i >= fwd)]
    rows, is_list = find_employees(msg, lines, body, ref)
    attach = " ".join(msg.get("attachments") or []).lower()
    fwd_subject = next((i for i in range(fwd + 1, len(lines) + 1) if re.match(r"\s*Subject:.*renewal", lines[i - 1], re.I)), None) if fwd else None
    c = {"ref": ref, "kind": msg.get("kind"), "channel": msg.get("channel"), "attach": attach, "call_notes": call_notes,
         "fwd_subject": fwd_subject, "from_name": (msg.get("from_name") or "").strip(),
         "admins": [str(v) for v in rec.get("payroll.admin_name", []) if v],
         "notice_attached": bool(fwd_subject) or bool(re.search(r"renewal|notice", attach)) or msg.get("kind") == "notice_forward",
         "notice_done": False, "signed_done": False,
         "signed_line": next((i for i in range(1, len(lines) + 1) if re.search(r"[Ss]igned by\s+[A-Z]", lines[i - 1])), None)}
    cands, spans = [], {}
    for i, t in enumerate(lines, 1):
        if i == fwd or (is_list and i in {r["line"] for r in rows}):
            continue
        prev = lines[i - 2] if i > 1 else ""
        cont = prev if prev.strip() and not re.search(r"[.!?:]\s*$", prev) and re.match(r"\s|[a-z]", t) else ""   # t continues prev's sentence
        c.update(i=i, cont=cont, row_change=i in {r["line"] for r in rows}, in_fwd=bool(fwd and i > fwd), promise=bool(PROMISE_RE.search(t)),
                 header=bool(fwd and i > fwd and re.match(r"\s*(From|Date|Subject|To|Cc|Sent):", t)),
                 prev_cov=re.findall(r"\b(medical|dental|vision)\b", " ".join(lines[max(0, i - 3):i - 1]), re.I))
        for fx in ([x_events] if c["header"] else EXTRACTORS):
            for fid, val, s, e, loose in fx(t, c):
                sent, near = sentence(t, s, e), t[max(0, s - 10):s] + ("~" if t[s:s + 1] == "~" else "")
                if HYPO_RE.search(sent):
                    continue
                numeric = re.match(r"~|\d|(?:" + "|".join(NUMWORDS) + r"|" + MON + r")\b", t[s:e], re.I)   # "around 14" hedges; "around Durham" is a place
                hedged = val != "not sure" and bool("?" in sent or HEDGE_RE.search(sentence(t, s, e, True)) or (numeric and NEAR_HEDGE.search(near)))
                spans.setdefault(i, []).append((s, e))
                cands.append({"fact": fid, "value": val, "line": i, "quote": t[s:e], "sure": not (loose or hedged),
                              "kind": _kind(fid, val, rec, t), "_q": quoted(i)})
    unquoted, facts, seen = {f["fact"] for f in cands if not f["_q"]}, [], set()
    for f in cands:                                      # R1: quoted facts only when new and not restated
        key = (f["fact"], str(f["value"]).lower())
        if key not in seen and not (f.pop("_q") and (f["fact"] in rec or f["fact"] in unquoted)):
            seen.add(key)
            facts.append(f)
    requests, promise_lines = [], [i for i in body if PROMISE_RE.search(lines[i - 1])]
    for req in open_requests or []:
        hit = answer_for(req, facts, rows, is_list, lines)
        promised = None if hit else next((i for i in promise_lines if re.search(r"the rest|everything else|remaining|the others|other items",
                                          lines[i - 1].lower()) or any(w in lines[i - 1].lower() for w in topic_words(req))), None)
        if hit or promised:
            requests.append({"request": req["id"], "status": "answered" if hit else "promised",
                             "line": hit[0] if hit else promised, "quote": hit[1] if hit else lines[promised - 1].strip()})
    return {"message_id": msg.get("id"), "facts": facts, "employees": rows,
            "questions": find_questions(msg, lines, body, spans, call_notes), "requests": requests}
