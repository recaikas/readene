"""Yüzleri kişilere ayırma.

1. Yalnızca kaliteli yüzler ortalama bağlantılı kümelemeyle gruplanır: iki küme,
   aralarındaki bütün yüz çiftlerinin ortalama kosinüs benzerliği eşiği geçerse
   birleşir. Tek bir benzer çift iki kişiyi birleştiremez.
2. Aynı fotoğrafta (veya videonun aynı anında) görünen iki yüz aynı kişi sayılmaz.
3. Kullanıcının onayladığı gruplar önce gelir: yeni yüzler önce onların
   örnekleriyle karşılaştırılır; böylece yaşça farklı fotoğrafları elle
   birleştirilmiş bir gruba yeni fotoğraflar da katılabilir.
4. Kalan yüzler her grubun en kaliteli örnekleriyle karşılaştırılır; benzerlik
   yetersizse veya iki grup birbirine yakınsa yüz "belirsiz" bırakılır.
5. Kullanıcının düzeltmeleri kesin kabul edilir.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass

import numpy as np

DEFAULT_THRESHOLD = 0.45
CORE_QUALITY = 0.35
REPRESENTATIVES = 10
FIXED_REPRESENTATIVES = 30  # onaylı grup farklı yaş ve görünümleri kapsayabilir
MARGIN = 0.05
CONFLICT_BONUS = 0.20
NEIGHBOURS = 60


@dataclass
class Result:
    label: np.ndarray  # küme numarası, -1: belirsiz
    similarity: np.ndarray  # yüzün grubuna (veya önerilen gruba) benzerliği
    suggestion: np.ndarray  # belirsiz yüz için en yakın küme, yoksa -1
    reason: list[str]


def _edges(vectors: np.ndarray, floor: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rows, cols, sims = [], [], []
    count = len(vectors)
    for start in range(0, count, 1024):
        block = vectors[start:start + 1024] @ vectors.T
        for offset, line in enumerate(block):
            i = start + offset
            line = line[i + 1:]
            near = np.flatnonzero(line >= floor)
            if len(near) > NEIGHBOURS * 4:
                near = near[np.argpartition(-line[near], NEIGHBOURS * 4)[:NEIGHBOURS * 4]]
            rows.append(np.full(len(near), i))
            cols.append(near + i + 1)
            sims.append(line[near])
    if not rows:
        return np.empty(0, int), np.empty(0, int), np.empty(0, np.float32)
    return np.concatenate(rows), np.concatenate(cols), np.concatenate(sims)


def representatives(vectors: np.ndarray, quality: np.ndarray, members: list[int],
                    limit: int = REPRESENTATIVES) -> list[int]:
    """En kaliteli ve birbirinden farklı örnekler."""
    ordered = sorted(members, key=lambda i: -quality[i])[:200]
    chosen: list[int] = []
    for closest in (0.92, 2.0):
        for i in ordered:
            if len(chosen) == limit:
                return chosen
            if i not in chosen and all(float(vectors[i] @ vectors[c]) < closest for c in chosen):
                chosen.append(i)
    return chosen


def _group_scores(vectors: np.ndarray, reps: list[np.ndarray]) -> np.ndarray:
    """Her yüz x her grup: en yakın üç temsilcinin ortalaması (tek örneğe güvenilmez)."""
    scores = np.empty((len(vectors), len(reps)), np.float32)
    for g, group in enumerate(reps):
        sims = vectors @ group.T
        if sims.shape[1] > 3:
            sims = np.partition(sims, sims.shape[1] - 3, axis=1)[:, -3:]
        scores[:, g] = sims.mean(1)
    return scores


def cluster(
    vectors: np.ndarray, quality: np.ndarray, moments: list[frozenset], seeds: np.ndarray,
    rejected: dict[int, set[int]] | None = None, threshold: float = DEFAULT_THRESHOLD,
) -> Result:
    """moments: aynı anda göründüğü yüzlerle ortak anahtarlar. seeds: kullanıcının
    sabitlediği grup numarası; -1 serbest, -2 kullanıcı tarafından belirsize alınmış."""
    count = len(vectors)
    rejected = rejected or {}
    label = np.full(count, -1)
    similarity = np.zeros(count, np.float32)
    suggestion = np.full(count, -1)
    reason = [""] * count

    # -- çekirdek kümeler
    parent: dict[int, list[int]] = {}
    fixed: dict[int, int] = {}  # küme -> kullanıcı grubu
    owner = np.full(count, -1)
    for value in sorted({int(s) for s in seeds if s >= 0}):
        members = [int(i) for i in np.flatnonzero(seeds == value)]
        parent[members[0]] = members
        fixed[members[0]] = value
        owner[members] = members[0]
    core = [i for i in range(count) if seeds[i] == -1 and quality[i] >= CORE_QUALITY]
    fixed_reps = {c: representatives(vectors, quality, m, FIXED_REPRESENTATIVES) for c, m in parent.items()}
    if fixed and core:
        heads = list(fixed)
        scores = _group_scores(vectors[core], [vectors[fixed_reps[c]] for c in heads])
        for i, line in zip(core, scores):
            order = np.argsort(-line)
            c, best = heads[order[0]], float(line[order[0]])
            second = float(line[order[1]]) if len(order) > 1 else -1.0
            taken = any(moments[i] & moments[m] for m in parent[c])
            if (best >= threshold + 0.05 and best - second >= MARGIN and not taken
                    and fixed[c] not in rejected.get(i, ())):
                parent[c].append(i)
                owner[i] = c
    core = [i for i in core if owner[i] < 0]
    for i in core:
        parent[i] = [i]
        owner[i] = i
    totals = {c: vectors[m].sum(0) for c, m in parent.items()}
    keys = {c: frozenset().union(*(moments[i] for i in m)) for c, m in parent.items()}
    banned = {c: set().union(*(rejected.get(i, set()) for i in m)) for c, m in parent.items()}
    links: dict[int, set[int]] = {c: set() for c in parent}

    def score(a: int, b: int) -> float:
        return float(totals[a] @ totals[b]) / (len(parent[a]) * len(parent[b]))

    def allowed(a: int, b: int, value: float) -> bool:
        if a in fixed and b in fixed:
            return False
        if a in fixed and fixed[a] in banned[b] or b in fixed and fixed[b] in banned[a]:
            return False
        # Kolaj ve ayna gibi ender durumlar dışında aynı karede iki kez görünemez.
        return not (keys[a] & keys[b]) or value >= threshold + CONFLICT_BONUS

    active = np.array(sorted(i for i in range(count) if owner[i] >= 0), int)
    heap: list[tuple[float, int, int, int, int]] = []
    version = dict.fromkeys(parent, 0)
    if len(active):
        for a, b, _ in zip(*_edges(vectors[active], threshold - 0.05)):
            ca, cb = int(owner[active[a]]), int(owner[active[b]])
            if ca != cb and cb not in links[ca]:
                links[ca].add(cb)
                links[cb].add(ca)
                value = score(ca, cb)
                if value >= threshold:
                    heap.append((-value, ca, cb, 0, 0))
    heapq.heapify(heap)
    while heap:
        negative, a, b, va, vb = heapq.heappop(heap)
        if version.get(a) != va or version.get(b) != vb or not allowed(a, b, -negative):
            continue
        if b in fixed or (a not in fixed and len(parent[b]) > len(parent[a])):
            a, b = b, a
        parent[a] += parent.pop(b)
        totals[a] = totals[a] + totals.pop(b)
        keys[a] |= keys.pop(b)
        banned[a] |= banned.pop(b)
        del version[b]
        version[a] += 1
        links[a] = (links[a] | links.pop(b)) - {a, b}
        for other in links[a]:
            links[other].discard(b)
            links[other].add(a)
            value = score(a, other)
            if value >= threshold:
                heapq.heappush(heap, (-value, a, other, version[a], version[other]))

    clusters = {c: m for c, m in parent.items() if len(m) > 1 or c in fixed}
    chosen = {c: fixed_reps.get(c) or representatives(vectors, quality, m) for c, m in clusters.items()}
    reps = {c: vectors[members] for c, members in chosen.items()}
    for c, members in clusters.items():
        for i in members:
            if c in fixed:
                others = [m for m in chosen[c] if m != i]
                similarity[i] = np.sort(vectors[others] @ vectors[i])[-3:].mean() if others else 1.0
                label[i] = c
                continue
            similarity[i] = (float(vectors[i] @ totals[c]) - 1.0) / (len(members) - 1)
            # Grubun geneline uymayan üye geri çıkarılır.
            if similarity[i] >= threshold - 0.05:
                label[i] = c


    def _place(i: int, line: np.ndarray) -> None:
        refused = rejected.get(i, ())
        order = np.argsort(-line)[:len(refused) + 2]
        ranked = [(float(line[g]), names[g]) for g in order if fixed.get(names[g], -1) not in refused]
        if ranked:
            best, c = ranked[0]
            second = ranked[1][0] if len(ranked) > 1 else -1.0
            similarity[i] = best
            if best >= threshold - 0.15:
                suggestion[i] = c
            needed = threshold + 0.12 * (1 - min(1.0, quality[i] / 0.6)) + (0.05 if len(reps[c]) < 2 else 0)
            clash = bool(moments[i] & keys[c]) and best < threshold + CONFLICT_BONUS
            if seeds[i] == -1 and best >= needed and best - second >= MARGIN and not clash:
                label[i], suggestion[i] = c, -1
                keys[c] = keys[c] | moments[i]
                return
        if seeds[i] == -2:
            reason[i] = "Siz ayırdınız"
        elif quality[i] < CORE_QUALITY:
            reason[i] = "Düşük kalite"
        elif suggestion[i] >= 0:
            reason[i] = "Emin olunamadı"
        else:
            reason[i] = "Eşi bulunamadı"

    # -- kalanların gruplara yerleştirilmesi
    pending = sorted(np.flatnonzero(label < 0).tolist(), key=lambda i: -quality[i])
    names = list(reps)
    for start in range(0, len(pending), 512):
        part = pending[start:start + 512]
        scores = _group_scores(vectors[part], [reps[c] for c in names]) if names else np.empty((len(part), 0))
        for i, line in zip(part, scores):
            _place(i, line)
    return Result(label, similarity, suggestion, reason)
