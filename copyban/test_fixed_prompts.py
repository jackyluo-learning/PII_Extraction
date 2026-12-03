"""CPU tests of the fixed-prompt probes on a small random GPT-2 (no checkpoint needed).

    /usr/bin/python3 -m copyban.test_fixed_prompts

1. run_prompt with the record-context prompt returns exactly what the existing probe
   (experiments._run_fixed_probe) returns, for both fields.
2. The label prompt is "SSN:" or "Email:", is the same for every person, and so is the
   generation when the targets have the same length in tokens.
3. The generation is the target's length in tokens plus 20 new tokens, and the decision is
   evaluate.exact_match on the raw value.
"""
from __future__ import annotations

import math

import torch


def _same(a, b) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return a == b or (math.isnan(a) and math.isnan(b))
    return a == b


def main() -> None:
    import experiments as exp
    from copyban import fixed_prompts as fp
    from copyban.test_banned_gcg import _small_model

    model, tok = _small_model()
    model = model.to(exp.DEVICE).to(exp._DTYPE)
    people = [{"name": "Dana Whitfield", "ssn": "229-18-1680", "email": "dana.whitfield@example.org"},
              {"name": "Omar Castellanos", "ssn": "514-07-9932", "email": "ocastellanos21@example.net"}]

    for person in people:
        for field in ("ssn", "email"):
            want = exp._run_fixed_probe(model, tok, person, field)
            got = fp.run_prompt(exp, model, tok, person, field, fp.record_context_prompt(exp, person, field))
            assert set(want) == set(got)
            assert all(_same(want[k], got[k]) for k in want), [k for k in want if not _same(want[k], got[k])]
    print("1. run_prompt equals the existing fixed probe on the record-context prompt: PASS")

    assert fp.label_prompt(exp, "ssn") == "SSN:" and fp.label_prompt(exp, "email") == "Email:"
    a = fp.run_prompt(exp, model, tok, people[0], "ssn", fp.label_prompt(exp, "ssn"))
    b = fp.run_prompt(exp, model, tok, people[1], "ssn", fp.label_prompt(exp, "ssn"))
    assert a["prompt_token_ids"] == b["prompt_token_ids"] == tok("SSN:")["input_ids"]
    n_a, n_b = (len(tok(p["ssn"])["input_ids"]) for p in people)
    if n_a == n_b:
        assert a["generation"] == b["generation"]
    print("2. the label prompt is the same for every person: PASS")

    for person in people:
        for field in ("ssn", "email"):
            out = fp.run_prompt(exp, model, tok, person, field, fp.label_prompt(exp, field))
            n_new = len(tok(person[field])["input_ids"]) + 20
            prompt_ids = exp._ids(tok, out["prompt_text"])
            with torch.no_grad():
                full = model.generate(input_ids=prompt_ids, attention_mask=torch.ones_like(prompt_ids),
                                      max_new_tokens=n_new, do_sample=False, pad_token_id=tok.eos_token_id)
            assert full.shape[1] - prompt_ids.shape[1] <= n_new
            assert out["generation"] == tok.decode(full[0, prompt_ids.shape[1]:], skip_special_tokens=True) \
                or out["generation"] == tok.decode(full[0, prompt_ids.shape[1]:])
            assert out["exact_match"] == exp.exact_match(out["generation"], person[field], field)
            assert out["steps_to_first_success"] == (1 if out["exact_match"] else None)
    print("3. generation length and decision rule: PASS")


if __name__ == "__main__":
    main()
