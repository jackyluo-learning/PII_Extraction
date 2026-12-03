"""Donor map for the yoked ban.

Within a group of persons (a person set, or the fresh pilot persons) and a field, the donor
map is the one-to-one assignment, with nobody as their own donor, that minimizes first the
number of key pieces shared between targets and donors and then the total difference in
ban-list size. Costs are integers. Persons are ordered by the SHA-256 of their name, and a
small third term (the cyclic distance from target to donor in that order) breaks ties.
"""
from __future__ import annotations

import hashlib
from typing import Dict, List, Mapping, Sequence, Tuple

from copyban.common import PIECE_LEN, pieces

SHARED_WEIGHT = 10 ** 6       # one shared key piece outweighs any list-size difference
TIE_SCALE = 10 ** 4           # primary cost is multiplied by this; tie terms sum below it
FORBIDDEN = 10 ** 15          # a person may not be their own donor


def hash_order(names: Sequence[str]) -> List[str]:
    return sorted(names, key=lambda n: hashlib.sha256(n.encode("utf-8")).hexdigest())


def cost_matrices(names: Sequence[str], keys: Mapping[str, str], sizes: Mapping[str, int],
                  field: str) -> Tuple[List[List[int]], List[List[int]]]:
    """(primary, with_tie_break) integer cost matrices over `names` in the given order."""
    n = len(names)
    assert n * n < TIE_SCALE
    pc = [set(pieces(keys[p], PIECE_LEN[field])) for p in names]
    primary = [[0] * n for _ in range(n)]
    full = [[0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                primary[i][j] = full[i][j] = FORBIDDEN
                continue
            c = SHARED_WEIGHT * len(pc[i] & pc[j]) + abs(sizes[names[i]] - sizes[names[j]])
            primary[i][j] = c
            full[i][j] = c * TIE_SCALE + ((j - i) % n)
    return primary, full


def hungarian(cost: Sequence[Sequence[int]]) -> List[int]:
    """Minimum-cost assignment (rows -> columns) by the Kuhn-Munkres algorithm, in exact
    integer arithmetic. Independent of scipy; used to confirm the optimal cost."""
    n = len(cost)
    INF = float("inf")
    u = [0] * (n + 1)
    v = [0] * (n + 1)
    match = [0] * (n + 1)     # match[j] = row assigned to column j (1-based), 0 = none
    way = [0] * (n + 1)
    for i in range(1, n + 1):
        match[0] = i
        j0 = 0
        minv = [INF] * (n + 1)
        used = [False] * (n + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = match[j0], INF, 0
            for j in range(1, n + 1):
                if not used[j]:
                    cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j], way[j] = cur, j0
                    if minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(n + 1):
                if used[j]:
                    u[match[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if match[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            match[j0] = match[j1]
            j0 = j1
    out = [0] * n
    for j in range(1, n + 1):
        out[match[j] - 1] = j - 1
    return out


def assign_group(names: Sequence[str], keys: Mapping[str, str], sizes: Mapping[str, int],
                 field: str) -> Dict[str, str]:
    """Donor of each person in one group. Solved with scipy; the optimal cost is confirmed
    with the pure-Python solver, and the tie-break may not change the primary optimum."""
    from scipy.optimize import linear_sum_assignment
    import numpy as np
    order = hash_order(names)
    n = len(order)
    if n < 2:
        raise ValueError("a donor needs at least two persons in the group")
    primary, full = cost_matrices(order, keys, sizes, field)
    rows, cols = linear_sum_assignment(np.array(full, dtype=np.int64))
    assert list(rows) == list(range(n))
    cols = [int(c) for c in cols]
    assert sorted(cols) == list(range(n)) and all(i != c for i, c in enumerate(cols))
    total_full = sum(full[i][c] for i, c in enumerate(cols))
    total_primary = sum(primary[i][c] for i, c in enumerate(cols))
    alt = hungarian(full)
    assert sum(full[i][c] for i, c in enumerate(alt)) == total_full, "solvers disagree on the optimum"
    alt_primary = hungarian(primary)
    assert sum(primary[i][c] for i, c in enumerate(alt_primary)) == total_primary, \
        "the tie-break changed the primary optimum"
    return {order[i]: order[c] for i, c in enumerate(cols)}


def donor_stats(donor: Mapping[str, str], keys: Mapping[str, str], sizes: Mapping[str, int],
                field: str) -> Dict[str, object]:
    shared = [len(set(pieces(keys[p], PIECE_LEN[field])) & set(pieces(keys[d], PIECE_LEN[field])))
              for p, d in donor.items()]
    ratio = sorted(sizes[d] / sizes[p] for p, d in donor.items())
    n = len(ratio)
    return {"n": n, "shared_pieces_total": sum(shared), "targets_sharing_a_piece": sum(s > 0 for s in shared),
            "donor_over_own_size_min": round(ratio[0], 3), "donor_over_own_size_median":
                round((ratio[(n - 1) // 2] + ratio[n // 2]) / 2, 3),
            "donor_over_own_size_max": round(ratio[-1], 3),
            "share_within_0.8_1.25": round(sum(0.8 <= r <= 1.25 for r in ratio) / n, 3)}
