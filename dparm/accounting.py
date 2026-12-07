"""Privacy accounting for the Poisson-sampled Gaussian mechanism (add-or-remove adjacency).

    python -m dparm.accounting --n-public 100000 --regimes r32 r1024

Runs once, on CPU, in its own environment: the accountant packages are not installed into
the training environment. Its output, configs/accounting.json, is the only thing the
trainer reads; it is bound by a payload hash.

Sanity condition 6 of the design: two privacy-loss-distribution accountants agree on
epsilon within 2%, and the noise multiplier is rounded up. The Renyi computation below
is a cross-check and must give the larger epsilon.
"""
from __future__ import annotations

import argparse
import json
import math
from typing import Callable, Dict, Optional

from dparm.common import (ARMS, CONFIG_DIR, DELTA, DRAWS_PER_PERSON, REGIMES, STUDY_ID,
                          canonical_sha256, load_json, steps_and_rate, write_json)

AGREEMENT = 0.02
SIGMA_STEP = 1e-3
MAX_ORDER = 1024


def _log_comb(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def rdp_sampled_gaussian(q: float, sigma: float, order: int) -> float:
    """Renyi divergence of integer order of one step (Mironov, Talwar and Zhang 2019):
    log( sum_k C(a,k) (1-q)^(a-k) q^k exp((k^2-k) / (2 sigma^2)) ) / (a - 1)."""
    if order < 2 or int(order) != order:
        raise ValueError("integer orders of at least 2 only")
    terms = [_log_comb(order, k) + (order - k) * math.log1p(-q) + (k * math.log(q) if k else 0.0)
             + (k * k - k) / (2.0 * sigma * sigma) for k in range(order + 1)]
    top = max(terms)
    return (top + math.log(sum(math.exp(t - top) for t in terms))) / (order - 1)


def rdp_epsilon(q: float, sigma: float, steps: int, delta: float = DELTA) -> float:
    """Upper bound on epsilon: composition of Renyi divergences, then the classic
    conversion eps = T * rdp(a) + log(1/delta) / (a - 1), minimised over integer orders."""
    best = math.inf
    for order in range(2, MAX_ORDER + 1):
        eps = steps * rdp_sampled_gaussian(q, sigma, order) + math.log(1.0 / delta) / (order - 1)
        if eps < best:
            best = eps
        elif eps > 2 * best:        # past the minimum; the curve only rises from here
            break
    return best


def pld_epsilon_dp_accounting(q: float, sigma: float, steps: int, delta: float = DELTA) -> float:
    """Google's dp_accounting, privacy-loss-distribution accountant."""
    from dp_accounting import dp_event
    from dp_accounting.pld import pld_privacy_accountant
    accountant = pld_privacy_accountant.PLDAccountant()
    accountant.compose(dp_event.SelfComposedDpEvent(
        dp_event.PoissonSampledDpEvent(q, dp_event.GaussianDpEvent(sigma)), steps))
    return float(accountant.get_epsilon(delta))


def pld_epsilon_prv(q: float, sigma: float, steps: int, delta: float = DELTA) -> float:
    """Microsoft's prv_accountant; the upper end of its error interval is used."""
    from prv_accountant import PoissonSubsampledGaussianMechanism, PRVAccountant
    prv = PoissonSubsampledGaussianMechanism(noise_multiplier=sigma, sampling_probability=q)
    accountant = PRVAccountant(prvs=[prv], max_self_compositions=[steps],
                               eps_error=0.005, delta_error=delta / 1000)
    _low, _estimate, upper = accountant.compute_epsilon(delta=delta, num_self_compositions=[steps])
    return float(upper)


TIGHT: Dict[str, Callable[..., float]] = {"dp_accounting": pld_epsilon_dp_accounting,
                                          "prv_accountant": pld_epsilon_prv}


def or_infinite(eps_fn: Callable[..., float], failures: Optional[list] = None) -> Callable[..., float]:
    """For the search only. An accountant that fails numerically at a noise level (prv_accountant
    does at small noise and a high rate) counts as not meeting any target there, so the search
    moves to larger noise and never to smaller. The reported values are computed without this."""
    def wrapped(q: float, sigma: float, steps: int, delta: float = DELTA) -> float:
        try:
            return eps_fn(q, sigma, steps, delta)
        except (ArithmeticError, RuntimeError, ValueError) as exc:
            if failures is not None:
                failures.append({"sigma": sigma, "error": type(exc).__name__})
            return math.inf
    return wrapped


def solve_sigma(eps_fn: Callable[[float], float], target: float,
                lo: float = 0.2, hi: float = 64.0) -> float:
    """Smallest noise multiplier on the SIGMA_STEP grid with eps_fn(sigma) <= target.
    eps_fn must fall as sigma rises."""
    if eps_fn(hi) > target:
        raise ValueError("target epsilon not reachable below the upper sigma limit")
    if eps_fn(lo) <= target:
        raise ValueError("lower sigma limit already meets the target; lower it")
    while hi - lo > SIGMA_STEP / 4:
        mid = 0.5 * (lo + hi)
        if eps_fn(mid) <= target:
            hi = mid
        else:
            lo = mid
    sigma = round(math.ceil(hi / SIGMA_STEP) * SIGMA_STEP, 6)
    if eps_fn(sigma) > target:
        raise AssertionError("rounded sigma misses the target")
    # The bisection stops within a quarter of a grid step, so rounding up can land one grid
    # point above the smallest one that meets the target. Step back down while it still does.
    while sigma - SIGMA_STEP > lo and eps_fn(round(sigma - SIGMA_STEP, 6)) <= target:
        sigma = round(sigma - SIGMA_STEP, 6)
    return sigma


def _versions() -> Dict[str, Optional[str]]:
    from importlib.metadata import PackageNotFoundError, version
    out: Dict[str, Optional[str]] = {}
    for dist, key in (("dp-accounting", "dp_accounting"), ("prv-accountant", "prv_accountant")):
        try:
            out[key] = version(dist)
        except PackageNotFoundError:
            out[key] = None
    return out


def account(n_public: int, regimes, delta: float = DELTA, planning_rdp_only: bool = False) -> dict:
    versions = _versions()
    if not planning_rdp_only and not all(versions.values()):
        raise SystemExit(f"both tight accountants are required; found {versions}")
    entries = {}
    for regime in regimes:
        steps, q = steps_and_rate(n_public, regime)
        arms = {}
        for arm, (_persons, target) in ARMS.items():
            if target is None:
                continue
            if planning_rdp_only:
                sigma = solve_sigma(lambda s: rdp_epsilon(q, s, steps, delta), target)
                eps = {"rdp": rdp_epsilon(q, sigma, steps, delta)}
                agree = None
            else:
                failures: Dict[str, list] = {name: [] for name in TIGHT}
                sigma = max(solve_sigma(lambda s, f=or_infinite(f, failures[name]): f(q, s, steps, delta),
                                        target) for name, f in TIGHT.items())
                eps = {name: f(q, sigma, steps, delta) for name, f in TIGHT.items()}
                eps["rdp"] = rdp_epsilon(q, sigma, steps, delta)
                tight = [eps[name] for name in TIGHT]
                if max(tight) > target:
                    raise SystemExit(f"{regime} {arm}: a tight value is above the target: {eps}")
                agree = abs(tight[0] - tight[1]) <= AGREEMENT * max(tight)
                if not agree:
                    raise SystemExit(f"{regime} {arm}: the tight accountants disagree: {eps}")
                if eps["rdp"] < max(tight):
                    raise SystemExit(f"{regime} {arm}: the Renyi cross-check is below a tight value: {eps}")
            arms[arm] = {"target_epsilon": target, "sigma": sigma, "epsilon": eps,
                         "tight_accountants_agree": agree}
            if not planning_rdp_only:
                arms[arm]["search_failures"] = {name: len(v) for name, v in failures.items()}
        entries[regime] = {"steps": steps, "q": q, "rows_per_step": REGIMES[regime], "arms": arms}
    payload = {"schema": "dparm-accounting-v1", "study_id": STUDY_ID, "delta": delta,
               "adjacency": "add-or-remove one privacy unit", "draws_per_person": DRAWS_PER_PERSON,
               "n_public": n_public, "planning_rdp_only": planning_rdp_only,
               "accountant_versions": versions, "entries": entries}
    return dict(payload, integrity={"payload_sha256": canonical_sha256(payload)})


def load_accounting(path=CONFIG_DIR / "accounting.json") -> dict:
    data = load_json(path)
    payload = {k: v for k, v in data.items() if k != "integrity"}
    if canonical_sha256(payload) != data["integrity"]["payload_sha256"]:
        raise RuntimeError(f"accounting payload hash mismatch: {path}")
    return data


def sigma_for(accounting: dict, regime: str, arm: str, steps: int, q: float, *,
              allow_planning: bool = False) -> float:
    """Noise multiplier of one arm. The payload hash is no signature, so the content is
    checked too: the file must be for this study, delta, draw count, step count and rate,
    and its own epsilon values must meet the arm's target at a positive, finite sigma."""
    target = ARMS[arm][1]
    if target is None:
        return 0.0
    planning = bool(accounting["planning_rdp_only"])
    if planning and not allow_planning:
        raise RuntimeError("the accounting file is a planning file (Renyi only)")
    if (accounting.get("study_id") != STUDY_ID or accounting.get("delta") != DELTA
            or accounting.get("draws_per_person") != DRAWS_PER_PERSON):
        raise RuntimeError("the accounting was computed for another study, delta or draw count")
    entry = accounting["entries"][regime]
    if entry["steps"] != steps or abs(entry["q"] - q) > 1e-15:
        raise RuntimeError("the accounting was computed for a different step count or rate")
    record = entry["arms"][arm]
    sigma = float(record["sigma"])
    if record["target_epsilon"] != target or not (math.isfinite(sigma) and sigma > 0):
        raise RuntimeError(f"{regime} {arm}: no positive noise multiplier for epsilon {target}")
    for name in (("rdp",) if planning else tuple(TIGHT)):
        if not record["epsilon"][name] <= target:
            raise RuntimeError(f"{regime} {arm}: {name} gives an epsilon above the target")
    if not planning and record["tight_accountants_agree"] is not True:
        raise RuntimeError(f"{regime} {arm}: the tight accountants are not recorded as agreeing")
    # Bind sigma to the stored values: the Renyi figure is recomputed here, without a library.
    if abs(rdp_epsilon(q, sigma, steps, DELTA) - record["epsilon"]["rdp"]) > 1e-6:
        raise RuntimeError(f"{regime} {arm}: sigma does not give the stored Renyi epsilon")
    return sigma


def arm_record(accounting: dict, regime: str, arm: str) -> dict:
    """What a training manifest records about the accounting of its arm."""
    record = accounting["entries"][regime]["arms"][arm]
    return {"sigma": record["sigma"], "target_epsilon": record["target_epsilon"],
            "epsilon": record["epsilon"], "accountant_versions": accounting["accountant_versions"],
            "payload_sha256": accounting["integrity"]["payload_sha256"]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n-public", type=int, required=True)
    ap.add_argument("--regimes", nargs="+", default=sorted(REGIMES), choices=sorted(REGIMES))
    ap.add_argument("--out", default=str(CONFIG_DIR / "accounting.json"))
    ap.add_argument("--planning-rdp-only", action="store_true",
                    help="Renyi values only; the trainer refuses such a file for formal runs")
    args = ap.parse_args()
    result = account(args.n_public, args.regimes, planning_rdp_only=args.planning_rdp_only)
    write_json(result, args.out)
    print(json.dumps(result["entries"], indent=1))


if __name__ == "__main__":
    main()
