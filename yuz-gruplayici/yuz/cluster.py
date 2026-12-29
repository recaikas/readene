"""Yüzleri kişilere ayırma.

1. Yalnızca kaliteli yüzler ortalama bağlantılı kümelemeyle gruplanır: iki küme,
   aralarındaki bütün yüz çiftlerinin ortalama kosinüs benzerliği eşiği geçerse
   birleşir. Tek bir benzer çift iki kişiyi birleştiremez;
   kanıt ne kadar az çiftse o kadar yüksek benzerlik istenir.
2. Aynı fotoğrafta (veya videonun aynı anında) görünen iki yüz aynı kişi sayılmaz.
3. Kullanıcının onayladığı gruplar önce gelir: yeni yüzler önce onların
   örnekleriyle karşılaştırılır; böylece yaşça farklı fotoğrafları elle
   birleştirilmiş bir gruba yeni fotoğraflar da katılabilir.
4. Kalan yüzler her grubun en kaliteli örnekleriyle karşılaştırılır; benzerlik
   yetersizse veya iki grup birbirine yakınsa yüz "belirsiz" bırakılır.
5. Kullanıcının düzeltmeleri kesin kabul edilir.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DEFAULT_THRESHOLD = 0.45
CORE_QUALITY = 0.35
REPRESENTATIVES = 10
FIXED_REPRESENTATIVES = 30  # onaylı grup farklı yaş ve görünümleri kapsayabilir
MARGIN = 0.05
CONFLICT_BONUS = 0.20
SINGLE_PAIR = 0.06  # tek yüz çiftine dayanan birleşme bu kadar daha fazla benzerlik ister


@dataclass
class Result:
    label: np.ndarray  # küme numarası, -1: belirsiz
    similarity: np.ndarray  # yüzün grubuna (veya önerilen gruba) benzerliği
    suggestion: np.ndarray  # belirsiz yüz için en yakın küme, yoksa -1
    reason: list[str]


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
    totals = np.zeros_like(vectors)
    sizes = np.ones(count, np.float32)
    for c, m in parent.items():
        totals[c], sizes[c] = vectors[m].sum(0), len(m)
    keys = {c: frozenset().union(*(moments[i] for i in m)) for c, m in parent.items()}
    banned = {c: set().union(*(rejected.get(i, set()) for i in m)) for c, m in parent.items()}

    def allowed(a: int, b: int, margin: float) -> bool:
        if a in fixed and b in fixed:
            return False
        if a in fixed and fixed[a] in banned[b] or b in fixed and fixed[b] in banned[a]:
            return False
        # Kolaj ve ayna gibi ender durumlar dışında aynı karede iki kez görünemez.
        return not (keys[a] & keys[b]) or margin >= CONFLICT_BONUS

    def proposals(wanted: list[int]) -> dict[int, tuple[float, int]]:
        """İstenen kümelerin birleşebileceği en yakın küme ve eşiği ne kadar geçtiği."""
        nodes = np.array(sorted(parent))
        size = sizes[nodes]
        means = totals[nodes] / size[:, None]
        places = np.searchsorted(nodes, np.array(sorted(wanted), int))
        found = {}
        for start in range(0, len(places), 512):
            part = places[start:start + 512]
            value = means[part] @ means.T
            value -= threshold + SINGLE_PAIR / (size[part, None] * size)
            value[np.arange(len(value)), part] = -1
            top = value.argmax(1)
            for row in np.flatnonzero(value[np.arange(len(value)), top] >= 0):
                line, a, other = value[row], int(nodes[part[row]]), int(top[row])
                if not allowed(a, int(nodes[other]), float(line[other])):
                    options = np.flatnonzero(line >= 0)
                    options = options[np.argsort(-line[options], kind="stable")]
                    other = next((int(o) for o in options if allowed(a, int(nodes[o]), float(line[o]))), -1)
                if other >= 0:
                    found[a] = float(line[other]), int(nodes[other])
        return found

    def join(a: int, b: int) -> None:
        if b in fixed or (a not in fixed and len(parent[b]) > len(parent[a])):
            a, b = b, a
        parent[a] += parent.pop(b)
        totals[a] += totals[b]
        sizes[a] += sizes[b]
        keys[a] |= keys.pop(b)
        banned[a] |= banned.pop(b)

    # Birbirinin en yakını olan kümeler her turda topluca birleşir. Ortalama bağlantıda bu,
    # en benzer çiftten başlayıp tek tek birleştirmeye denktir. Birleşme, başka
    # kümelerin en yakınını yalnızca o en yakın değiştiyse etkiler; gerisi yeniden hesaplanmaz.
    near = proposals(list(parent))
    while near:
        mutual = [(a, b) for a, (_, b) in near.items() if a < b and near.get(b, (0, -1))[1] == a]
        if not mutual:  # eşit benzerlikler halka oluşturmuşsa en iyisinden başlanır
            a = max(near, key=lambda c: near[c][0])
            mutual = [(a, near[a][1])]
        touched = {c for pair in mutual for c in pair}
        for a, b in mutual:
            join(a, b)
        # En yakını kendinden çok büyük bir küme olanlar sıra beklemeden katılır.
        for a, (margin, b) in near.items():
            if (a not in touched and b in parent and len(parent[b]) >= max(8, 4 * len(parent[a]))
                    and allowed(a, b, margin)):
                join(b, a)
                touched |= {a, b}
        near = {a: v for a, v in near.items() if a not in touched and v[1] not in touched} | proposals(
            [c for c in parent if c in touched or (c in near and near[c][1] in touched)])
        near = near or proposals(list(parent))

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
