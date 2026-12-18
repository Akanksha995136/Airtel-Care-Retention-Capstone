from common import pd, table, save
from mock_llm import mock_extract
from contract import clean_for_prompt, build_prompt, parse, check


def extract(ticket_id, text, max_attempts):
    feedback = ""
    chars = 0
    for attempt in range(1, max_attempts + 1):
        prompt = build_prompt(text, feedback)
        chars += len(prompt)
        raw = mock_extract(prompt, ticket_id, attempt)
        try:
            obj = parse(raw)
        except ValueError as e:
            reason = "parse"
            problem = str(e)
        else:
            problem = ", ".join(check(obj))
            if not problem:
                return (
                    ticket_id,
                    "accepted",
                    attempt,
                    "",
                    obj["issue_type"],
                    obj["urgency"],
                ), chars
            reason = "validation"
        feedback = "Your previous response was invalid: " + problem
    return (ticket_id, "rejected", max_attempts, reason, "", ""), chars


if __name__ == "__main__":
    d = pd.read_csv("data/clean/tickets.csv").sort_values("ticket_id").head(300)
    texts = d.text.map(clean_for_prompt)
    before = d.text.str.len().sum()
    after = texts.str.len().sum()
    save(
        "prompt_cleaning",
        dict(
            chars_before=before,
            chars_after=after,
            reduction_pct=100 * (1 - after / before),
        ),
    )
    runs = []
    for limit in [1, 2, 3]:
        rows, chars = zip(*(extract(i, t, limit) for i, t in zip(d.ticket_id, texts)))
        accepted = sum(r[1] == "accepted" for r in rows)
        runs.append(
            (
                limit,
                accepted,
                len(d) - accepted,
                sum(r[2] for r in rows) / len(d),
                sum(chars),
            )
        )
        if limit == 2:
            results = table(
                "extraction_results",
                "ticket_id status attempts failure_reason issue_type urgency",
                rows,
            )
            valid = results.query("status=='accepted'").merge(d, on="ticket_id")
            gold = valid.category.replace(["router", "roaming", "sim"], "technical")
            save(
                "extraction_quality",
                dict(
                    accepted=len(valid),
                    issue_type_agreement=(gold == valid.issue_type).mean(),
                ),
            )
    table(
        "extraction_tradeoff",
        "max_attempts accepted rejected mean_attempts prompt_chars",
        runs,
    )
