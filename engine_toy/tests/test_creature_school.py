"""The cave animals' network and the order of their lessons (creature.school, creature.classroom), without a chip or a body."""
import numpy as np
import pytest

from creature import classroom, nerves, school, taxonomy

NAMES = ["Black bear", "Cat"]


def test_an_animal_has_every_branch_it_comes_from_and_no_other():
    bear, badger, cat = (school.lineage(a) for a in ("Black bear", "Badger", "Cat"))
    assert bear[school.BRANCHES.index("Black bear")] == 1 and cat[school.BRANCHES.index("Black bear")] == 0
    assert set(np.flatnonzero(bear)) == {school.BRANCHES.index(b) for b in taxonomy.lineage("Black bear")}
    assert (bear*badger).sum() > (bear*cat).sum() > 0                            # nearer kin share more


def test_the_judge_is_taught_by_who_was_nearest_and_by_what_is_practised():
    parents, k = [[-1, 0, 1]], len(school.SKILLS)
    wanted = np.zeros((1, nerves.NODES))
    wanted[0, 1:4] = 1.
    efforts = np.zeros((1, nerves.NODES, k))
    alike = school.relevance(efforts, wanted, parents, ["falling"])[0]
    assert alike.argmax() == school.SKILLS.index("falling") and alike.sum() == pytest.approx(1)
    efforts[0, 1:4, school.SKILLS.index("walking")] = 1.
    assert school.relevance(efforts, wanted, parents, ["falling"])[0].argmax() == school.SKILLS.index("walking")


def test_a_head_hears_a_lesson_as_much_as_it_is_relevant():
    parents, k = [[-1, 0, 1]], len(school.SKILLS)
    said = np.zeros((nerves.NODES, k))
    said[0] = .7, .1, .1, .1
    wanted = np.zeros((1, nerves.NODES))
    wanted[0, 1:4] = 2.
    feeds, target = school.lesson(["Cat"], parents, np.zeros((1, nerves.NODES, nerves.FEATURES)), wanted, ["balancing"], said)
    assert np.allclose(feeds["worth"][1]**2, k*said[0]) and np.allclose(target[1], 2.*feeds["worth"][1])
    assert not feeds["worth"][0].any() and not feeds["worth"][4:].any() and target[0].sum() == pytest.approx(1)


def test_the_way_is_a_stair_an_animal_can_climb():
    for seed in range(20):
        rows = classroom.way(np.random.default_rng(seed), .30)
        assert len(rows) == 8 and np.allclose(rows[1:, 3], rows[:-1, 4]) and rows[0, 3] < 0 < rows[0, 4]
        assert np.abs(np.diff(rows[:, 0])).max() <= .1+1e-9


def played(turns, worth):
    """The classroom's book-keeping with `worth(Q, skill)` in place of a body."""
    state, skills = classroom.begin(NAMES), []
    for _ in range(turns):
        who, skill, pair, half = classroom.planned(state, NAMES)
        weights, _ = classroom.versions(state, pair, half)
        skills.append(school.SKILLS[skill])
        state = classroom.learned(state, NAMES, (who, skill, pair, half, np.full(4, .25)), worth(weights["Q"], school.SKILLS[skill]))
    return state, skills


def test_walking_opens_last_and_only_when_the_rest_goes_well():
    _, skills = played(600, lambda q, skill: {"balancing": .9, "falling": -.1, "rising": .6, "walking": .2}[skill])
    firsts = [skills.index(s) for s in school.SKILLS]
    assert firsts == sorted(firsts)
    _, skills = played(600, lambda q, skill: .1)
    assert set(skills) == {"balancing"}


def test_it_moves_toward_the_versions_that_did_better():
    aim = classroom.begin(NAMES)["w_Q"]+np.random.default_rng(5).normal(size=(1, 48))*.1
    miss = lambda q: float(np.sqrt(((q-aim)**2).mean()))
    state, _ = played(1600, lambda q, skill: -miss(q))
    assert miss(state["w_Q"]) < .6*miss(classroom.begin(NAMES)["w_Q"])


def test_getting_somewhere_pays_from_the_first_try():
    assert classroom.merit("walking", .1, 0., 1., 1.) > classroom.merit("walking", .1, 0., 1., 0.)
    assert classroom.merit("balancing", .5, 0., 1., 1.) > classroom.merit("balancing", .5, 0., 1., 0.)


def test_what_was_learned_goes_through_the_table_as_bytes():
    from creature import school_row
    learned = school_row.begun()
    state = school_row.unpacked(learned)
    assert school_row.packed(state) == learned or all(np.array_equal(state[k], v) for k, v in school_row.unpacked(school_row.packed(state)).items())
    assert {k[2:] for k in state if k.startswith("w_") and not k.startswith("w_scale_")} == set(school.shapes())
    assert all((school_row.HERE.parent/"stock"/"animals"/f"{f}.glb").exists() and school.lineage(n).any() for n, f in school_row.PUPILS.items())
