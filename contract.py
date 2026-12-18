import json, re

CONTRACT = dict(
    reasoning="one sentence",
    customer_name="string or null",
    product="string or null",
    issue_type=["billing", "technical", "cancellation", "other"],
    urgency=["urgent", "normal", "low"],
    refund_requested="boolean",
    amount_inr="number or null",
)


def clean_for_prompt(text):
    return " ".join(text.replace("!", "").split())


def build_prompt(text, feedback=""):
    return "\n".join(
        filter(
            None,
            [
                "Write only valid JSON following this contract",
                json.dumps(CONTRACT),
                feedback,
                "MESSAGE: " + text,
            ],
        )
    )


def invalid(value):
    raise ValueError("Invalid JSON value " + value)


def parse(raw):
    if not isinstance(raw, str):
        raise ValueError("Expected JSON text")
    obj = json.loads(raw, parse_constant=invalid)
    if not isinstance(obj, dict):
        raise ValueError("Expected an object")
    return obj


def check(result):
    checks = {
        "one sentence": lambda v: isinstance(v, str)
        and bool(re.fullmatch(r"[^.!?]+[.!?]?", v.strip())),
        "string or null": lambda v: v is None or isinstance(v, str),
        "boolean": lambda v: type(v) == bool,
        "number or null": lambda v: v is None or type(v) in (int, float),
    }
    errors = []
    for key, rule in CONTRACT.items():
        if key not in result:
            errors.append("Missing " + key)
            continue
        v = result[key]
        ok = v in rule if isinstance(rule, list) else checks[rule](v)
        if not ok:
            errors.append(f"{key} expected {rule}")
    return errors
