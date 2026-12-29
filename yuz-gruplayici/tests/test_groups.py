"""Gruplama algoritması ve kullanıcı düzeltmeleri (yapay yüz özellikleriyle)."""
import numpy as np
import pytest

from yuz.cluster import cluster
from yuz.db import Database
from yuz.worker import Found


def add(db, path, vectors, quality=0.9, spans=None, kind="photo"):
    db.queue([(path, kind, 1, 1, False)], 2.0, False)
    found = [Found((10 * i, 0, 50, 50), 0.9, quality, [], v.tobytes(), b"jpg",
                   spans[i][0][0] if spans else None, spans[i] if spans else []) for i, v in enumerate(vectors)]
    db.save_faces(path, 0, found)
    return sorted(f.id for f in db.all_faces() if f.path == path)


def group_of(db, face_id):
    return next(f.group_id for f in db.all_faces() if f.id == face_id)


def run(vectors, quality=None, moments=None, seeds=None, **kw):
    n = len(vectors)
    return cluster(np.array(vectors), np.full(n, 0.9) if quality is None else np.array(quality),
                   moments or [frozenset()] * n, np.full(n, -1) if seeds is None else np.array(seeds), **kw)


def test_people_are_separated(people):
    vectors = [people.face(p) for p in range(12) for _ in range(15)]
    labels = run(vectors).label.reshape(12, 15)
    assert all(len(set(row)) == 1 for row in labels) and len(set(labels[:, 0])) == 12


def test_one_similar_pair_does_not_join_two_people(people):
    a, b = [people.face(0) for _ in range(8)], [people.face(1) for _ in range(8)]
    bridge = (people.centers[0] + people.centers[1]) / 2 ** 0.5
    labels = run(a + b + [bridge.astype(np.float32)]).label
    assert set(labels[:8]).isdisjoint(labels[8:16])
    assert len(set(labels[:8])) == len(set(labels[8:16])) == 1


def test_face_between_two_people_stays_unsure(people):
    a, b = [people.face(0, 0.9) for _ in range(5)], [people.face(1, 0.9) for _ in range(5)]
    between = ((people.centers[0] + people.centers[1]) / 2 ** 0.5).astype(np.float32)
    result = run(a + b + [between], quality=[0.9] * 10 + [0.3])
    assert result.label[10] == -1 and result.suggestion[10] >= 0


def test_same_photo_faces_are_different_people(people):
    twins = [people.face(0, 0.55) for _ in range(2)]
    assert len(set(run(twins, moments=[frozenset({1})] * 2).label)) == 1  # ikisi de belirsiz (-1)
    assert run(twins, moments=[frozenset({1})] * 2).label[0] == -1


def test_low_quality_needs_more_similarity(people):
    good = [people.face(0, 0.9) for _ in range(5)]
    weak = (people.centers[0] * 0.52 + people.centers[5] * (1 - 0.52 ** 2) ** 0.5).astype(np.float32)
    assert run([*good, weak], quality=[0.9] * 5 + [0.05]).label[5] == -1
    assert run([*good, weak], quality=[0.9] * 5 + [0.9]).label[5] == run(good).label[0]


def test_threshold_changes_grouping(people):
    vectors = [people.face(0, 0.5) for _ in range(12)]
    assert len(set(run(vectors, threshold=0.4).label)) == 1
    assert set(run(vectors, threshold=0.7).label) == {-1}


def test_empty_and_single(people, db):
    db.regroup()
    face, = add(db, "/a.jpg", [people.face(0)])
    db.regroup()
    assert group_of(db, face) is None and db.unsure_faces()[0].reason == "Eşi bulunamadı"


def test_group_numbers_stay_when_files_are_added(people, db):
    first = add(db, "/a.jpg", [people.face(0), people.face(1)])
    add(db, "/b.jpg", [people.face(0), people.face(1)])
    db.regroup()
    numbers = [group_of(db, f) for f in first]
    for i in range(20):
        add(db, f"/yeni{i}.jpg", [people.face(2), people.face(1), people.face(0)])
    db.regroup()
    assert [group_of(db, f) for f in first] == numbers
    assert db.totals()["groups"] == 3


@pytest.fixture
def filled(people, db):
    faces = {p: [] for p in range(3)}
    for i in range(6):
        for p, face in enumerate(add(db, f"/{i}.jpg", [people.face(p) for p in range(3)])):
            faces[p].append(face)
    db.regroup()
    return db, faces


def test_moved_face_is_not_taken_back(filled):
    db, faces = filled
    home, target = group_of(db, faces[0][0]), group_of(db, faces[1][0])
    db.move([faces[0][0]], target)
    db.regroup()
    assert group_of(db, faces[0][0]) == target
    assert {group_of(db, f) for f in faces[0][1:]} == {home}


def test_face_set_aside_stays_unsure(filled):
    db, faces = filled
    db.set_aside(faces[0][:2])
    db.regroup(0.3)
    assert [group_of(db, f) for f in faces[0][:2]] == [None, None]
    assert db.totals()["unsure"] == 2


def test_split_survives_regroup(filled):
    db, faces = filled
    new = db.move(faces[0][:3], None, "Ayrı")
    db.regroup()
    assert {group_of(db, f) for f in faces[0][:3]} == {new}
    assert {group_of(db, f) for f in faces[0][3:]} != {new} and None not in {group_of(db, f) for f in faces[0]}


def test_merge_and_name_survive_reopen(filled, tmp_path):
    db, faces = filled
    a, b = group_of(db, faces[0][0]), group_of(db, faces[1][0])
    db.rename(b, "Ayşe")
    assert db.merge([a, b]) == a
    db.regroup()
    again = Database(db.path)
    group = next(g for g in again.groups() if g.id == a)
    assert (group.name, group.faces) == ("Ayşe", 12)
    again.close()


def test_new_faces_join_named_group(filled, people):
    db, faces = filled
    group = group_of(db, faces[2][0])
    db.rename(group, "Mehmet")
    face, = add(db, "/sonradan.jpg", [people.face(2)])
    db.regroup()
    assert group_of(db, face) == group


def test_new_faces_join_a_group_merged_across_ages(people, db):
    """Elle birleştirilen genç/yaşlı fotoğraflardan sonra yeni yaşlı fotoğraflar ayrı grup olmaz."""
    young = [add(db, f"/g{i}.jpg", [people.face(0, 0.8)])[0] for i in range(12)]
    old = [add(db, f"/y{i}.jpg", [people.face(1, 0.8)])[0] for i in range(3)]
    db.regroup()
    merged = db.merge([group_of(db, young[0]), group_of(db, old[0])])
    fresh = [add(db, f"/yeni{i}.jpg", [people.face(1, 0.8)])[0] for i in range(4)]
    db.regroup()
    assert {group_of(db, f) for f in young + old + fresh} == {merged}


def test_weak_face_added_by_hand_does_not_break_the_group(filled, people):
    db, faces = filled
    group = group_of(db, faces[0][0])
    odd, = add(db, "/tuhaf.jpg", [people.face(50)], quality=0.1)
    db.move([odd], group)
    db.regroup()
    assert {group_of(db, f) for f in [*faces[0], odd]} == {group}


def test_edit_during_grouping_is_not_lost(filled, monkeypatch):
    import yuz.db as module

    db, faces = filled
    original, calls = module._plan, []

    def slow(*args):
        plan = original(*args)
        if not calls:
            calls.append(1)
            db.set_aside([faces[0][0]])
        return plan

    monkeypatch.setattr(module, "_plan", slow)
    db.regroup()
    assert group_of(db, faces[0][0]) is None


def test_rescan_keeps_corrections(filled, people):
    db, faces = filled
    row = next(f for f in db.all_faces() if f.id == faces[0][0])
    vector = np.frombuffer(db._all("SELECT embedding FROM faces WHERE id=?", row.id)[0][0], np.float32)
    target = db.move([row.id], None, "Özel")
    changed = add(db, row.path, [vector, people.face(1), people.face(2)])
    db.regroup()
    assert group_of(db, changed[0]) == target


def test_video_faces_seen_together_are_not_joined(people, db):
    look = people.face(0, 0.6), people.face(0, 0.6)
    a, b = add(db, "/v.mp4", look, spans=[[[0, 4]], [[2, 6]]], kind="video")
    db.regroup()
    assert group_of(db, a) is None and group_of(db, b) is None
    look = people.face(1, 0.6), people.face(1, 0.6)
    a, b = add(db, "/w.mp4", look, spans=[[[0, 2]], [[4, 6]]], kind="video")
    db.regroup()
    assert group_of(db, a) == group_of(db, b) is not None


def test_thousands_of_faces_are_fast(people):
    import time

    vectors = [people.face(i % 100, 0.7) for i in range(6000)]
    start = time.monotonic()
    result = run(vectors)
    assert time.monotonic() - start < 30
    assert len(set(result.label)) == 100 and result.label.min() >= 0
