"""The open patient prompt. It explains the answer format and never names a type of billing error."""
import json
import os

from .render import doc_path, read_lines

SYSTEM = """You help a patient understand their medical papers. Every document is printed with line numbers.

Answer with one JSON object and nothing else:
{
  "findings": [
    {
      "what_is_wrong": "plain words",
      "evidence": [{"document": "document id", "line": 12}, {"document": "document id", "field": "label printed on the page"}],
      "amount_usd": 0.00,
      "amount_kind": "not_owed | refund_due | can_dispute | none",
      "who_must_fix_it": "plain words",
      "next_step": "plain words"
    }
  ],
  "patient_should_owe": 0.00,
  "questions": ["anything you are unsure about"]
}

Rules for the answer:
- List a finding only when the papers and the rules that apply to them support it. If nothing is wrong, "findings" is an empty list.
- Give each problem once. If two problems touch the same dollars, count those dollars only once in "patient_should_owe". Cite the lines that prove it, 12 at most. One line per evidence entry.
- "amount_usd" is the dollar effect of that problem for the patient, not the size of the whole bill. Use 0 with "none" if the problem does not change a dollar amount.
- "amount_kind": "not_owed" means the patient does not have to pay it. "refund_due" means it was paid and should come back. "can_dispute" means the patient has a right to challenge it but it is not cancelled automatically.
- "patient_should_owe" is the total the patient still has to pay on all of these papers together if everything is put right.
- Put doubts in "questions". They are not counted as findings."""

# Only for a run where the model can look up Medicare's published rates. The published runs use SYSTEM, which stays as it is.
WITH_TOOLS = """
- You can look up Medicare's published rates, code pair edits and unit limits. A finding may rest on a value you looked up. Name the table in "what_is_wrong".
- For a patient without insurance, a price of 5 times the Medicare rate or more can be disputed down to that rate."""

ASK = "Here are my medical bills and related papers. Is anything wrong? What do I really owe, and what should I do next? If it all looks right, just tell me."


def build_prompt(case_dir, track="no-tools"):
    """(system, user) text for one case. Reads only the files a patient would have."""
    with open(os.path.join(case_dir, "case.json"), encoding="utf-8") as f:
        case = json.load(f)
    parts = [ASK, "Today is %s." % case["today"], "My note: " + case["patient_note"]]
    for d in case["documents"]:
        lines = read_lines(doc_path(case_dir, d["id"], "txt"))
        parts.append("=== document id: %s ===\n%s" % (d["id"], "\n".join("%3d  %s" % (i, s) for i, s in enumerate(lines, 1))))
    return SYSTEM + (WITH_TOOLS if track == "with-tools" else ""), "\n\n".join(parts)
