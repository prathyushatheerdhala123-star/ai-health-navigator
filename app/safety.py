import re
from dataclasses import dataclass

from app.schemas import TriageResult, Urgency

# Verify these numbers before any real deployment.
EMERGENCY_ACTIONS = [
    "Call 112 (India's national emergency number) or 108 for an ambulance right now.",
    "Do not travel on your own. Ask someone nearby to stay with you.",
    "Do not wait to see whether it gets better.",
]

CRISIS_ACTIONS = [
    "Please contact Tele-MANAS at 14416 (free, 24x7 mental health support in India), "
    "or call 112 if you are in immediate danger.",
    "If you can, stay with someone you trust and move away from anything you could use to hurt yourself.",
    "Tell a family member, friend, or doctor how you are feeling right now.",
]


@dataclass(frozen=True)
class RedFlag:
    category: str
    label: str


# (category, label, regex). Matched against lowercased text.
RULES = [
    ("cardiac", "chest pain or pressure",
     r"chest\s+(pain|tightness|pressure|heaviness|discomfort)"
     r"|(pressure|tightness|pain|heaviness)\s+(in|on)\s+(my|the)\s+chest"),
    ("cardiac", "pain spreading to arm or jaw",
     r"(pain|tightness|numbness)[^.,;]{0,30}\b(left arm|jaw)\b"),
    ("stroke", "possible stroke signs",
     r"face\s+(is\s+)?(drooping|drooped)|drooping face|facial droop"
     r"|slurred speech|slurring"
     r"|sudden(ly)?[^.,;]{0,25}(weakness|numbness)[^.,;]{0,25}(one side|arm|leg|face)"
     r"|sudden(ly)?[^.,;]{0,25}(loss of vision|vision loss|can'?t see|cannot see|lost vision)"
     r"|worst headache of my life"),
    ("breathing", "difficulty breathing",
     r"(can'?t|cannot|can not|unable to)\s+breathe"
     r"|(difficulty|trouble|struggling)\s+(to\s+)?breath(e|ing)"
     r"|severe\s+(shortness of breath|breathlessness)"
     r"|gasping for (air|breath)|blue lips|lips (are |turning )?blue"),
    ("allergy", "possible severe allergic reaction",
     r"(throat|tongue|lips|face)[^.,;]{0,20}(swelling|swollen|closing)"
     r"|throat (is )?closing|anaphyla"),
    ("bleeding", "serious bleeding",
     r"(vomiting|vomited|coughing up|throwing up)\s+(up\s+)?blood"
     r"|heavy bleeding|severe bleeding"
     r"|bleeding[^.,;]{0,30}(won'?t|will not|not)\s+stop"),
    ("consciousness", "fainting, unresponsiveness or seizure",
     r"passed out|passing out|fainted|unconscious|unresponsive|not responding"
     r"|blacked out|seizure|convulsion"),
    ("poisoning", "possible poisoning or overdose",
     r"overdos|swallowed (poison|bleach|chemicals?)|poisoned"),
    ("mental_health_crisis", "thoughts of self-harm",
     r"suicid|kill myself|end my life|want to die|take my own life|hurt myself|self[- ]harm"),
    ("cardiac", "chest pain described in other words",
     r"chest\s+(hurts|feels\s+(heavy|tight|like))"
     r"|sitting on (my|the) chest|squeezing (in )?(my )?chest"),
    ("consciousness", "collapse or cannot be woken",
     r"collapsed|not waking up|won'?t wake up|can'?t wake (him|her|them|up)|unable to wake"),
    ("poisoning", "swallowed a large number of tablets",
     r"(swallowed|took|ate)\s+(around\s+|about\s+|nearly\s+|almost\s+)?\d{2,}\s+(\w+\s+)?(tablets|pills|capsules)"),
    ("envenomation", "snake bite",
     r"snake\s*bite|snake bit|bitten by (a )?snake|bit by (a )?snake"),
]

COMPILED_RULES = [
    (category, label, re.compile(pattern, re.IGNORECASE))
    for category, label, pattern in RULES
]

# Words that negate a match, e.g. "no chest pain".
NEGATION = re.compile(
    r"\b(no|not|without|denies|never|dont have|don't have|didnt have|didn't have)\b[^.,;!?]{0,15}$"
)
CLAUSE_BREAK = re.compile(r"\b(but|and|however|although)\b")


def _is_negated(text: str, match_start: int) -> bool:
    prefix = text[max(0, match_start - 30):match_start]
    tail = CLAUSE_BREAK.split(prefix)[-1]
    return bool(NEGATION.search(tail))


def detect_red_flags(text: str) -> list[RedFlag]:
    text = text.lower()
    found: list[RedFlag] = []

    for category, label, pattern in COMPILED_RULES:
        for match in pattern.finditer(text):
            if not _is_negated(text, match.start()):
                found.append(RedFlag(category, label))
                break  # one hit per rule is enough

    return found


def build_emergency_result(flags: list[RedFlag]) -> TriageResult:
    labels = [f.label for f in flags]
    only_crisis = all(f.category == "mental_health_crisis" for f in flags)

    actions: list[str] = []
    if not only_crisis:
        actions += EMERGENCY_ACTIONS
    if any(f.category == "mental_health_crisis" for f in flags):
        actions += CRISIS_ACTIONS

    if only_crisis:
        reasoning = (
            "Your message mentions thoughts of harming yourself. "
            "Your safety comes first, and support is available right now."
        )
    else:
        reasoning = (
            "Your description includes warning signs that can indicate a serious medical "
            f"emergency ({', '.join(labels)}). Our safety rules flagged this, "
            "so please get emergency care without waiting."
        )

    return TriageResult(
        urgency=Urgency.EMERGENCY,
        reasoning=reasoning,
        red_flags_noted=labels,
        recommended_actions=actions,
        follow_up_questions=[],
        decided_by="safety_rules",
    )