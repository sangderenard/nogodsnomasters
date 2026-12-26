import numpy as np
import pytest

from chicken_coop import DEPTH, GATE_CLEAR, HUMAN_ACCESS, RUN_END, RUN_ROOF_HEIGHT, chicken_coop, spawn_positions
from chicken_ecology import (CLEAN_INTERVAL_S, DECOMPOSER, INSECT, MIN_STOCK, PLANT, VACANCY_S,
                             CoopEcosystem, _appointment, _cell, _walkable_hen)
from chicken_flock import _eager, board, flock_policy, initial_examples, network
from pcb import check_python_chips


@pytest.mark.parametrize("count", [1, 4, 9])
def test_one_carrier_batch_includes_every_organism(count):
    coop = CoopEcosystem(count, True)
    state, genes = coop.initial_columns(), coop.initial_genomes()
    observation, connections, neurons, poses, _ = coop.outputs(state, genes)
    assert len(spawn_positions(count)) == len(poses) == count
    assert len({tuple(row) for row in genes}) > 1
    values = initial_examples(coop.agents)[0] | dict(observation=observation, connections=connections, neurons=neurons)
    assert _eager(flock_policy, network(coop.agents).example(values)).shape == (coop.agents, 3)
    check_python_chips(board(count))


def test_actual_contacts_transfer_stock_and_dt_moves_organisms():
    coop = CoopEcosystem(1, True)
    before, genes = coop.initial_columns(), coop.initial_genomes()
    hen, insect, plant = 0, coop.occupants[INSECT][0], coop.occupants[PLANT][0]
    before[[hen, insect, plant], :2] = [[1.4, 3.6], [1.6, 3.6], [1.7, 3.6]]
    before[coop.grain, 2] = 0.
    before[coop.occupants[DECOMPOSER][0], :2] = before[coop.waste[27], :2]
    before[coop.waste[27], 2] = .65
    intent = np.tile([.8, -.35, .60], (coop.agents, 1))
    after, _ = coop.advance(before, genes, intent, .1)
    without_contact = before.copy()
    without_contact[hen, :2] = [2.8, 5.5]
    alone, _ = coop.advance(without_contact, genes, intent, .1)
    assert after[hen, 2] > before[hen, 2]
    assert after[insect, 2] < alone[insect, 2]
    assert after[coop.soil[27], 2] > before[coop.soil[27], 2]
    assert not np.array_equal(after[[hen, insect], :2], before[[hen, insect], :2])
    assert np.min(after[:, 2]) >= -1e-15
    np.testing.assert_allclose(after[:, 2].sum(), before[:, 2].sum(), rtol=0., atol=1e-12)


def test_muck_reduces_homeostatic_wellness_and_the_open_gate_allows_range():
    coop = CoopEcosystem(1, True)
    clean, genes = coop.initial_columns(), coop.initial_genomes()
    clean[0, :2] = [np.mean(GATE_CLEAR), RUN_END - .3]
    dirty = clean.copy()
    dirty[coop.waste, 2] = .2
    zero = np.zeros((coop.agents, 3))
    clean_after, _ = coop.advance(clean, genes.copy(), zero, .1)
    dirty_after, _ = coop.advance(dirty, genes.copy(), zero, .1)
    assert dirty_after[0, 4] < clean_after[0, 4]
    at_gate = np.array([[np.mean(GATE_CLEAR), RUN_END + .04]])
    assert _walkable_hen(at_gate, True)[0] and not _walkable_hen(at_gate, False)[0]


def test_new_growth_inherits_and_mutates_only_after_a_stock_transfer():
    coop = CoopEcosystem(1, True)
    state, genes = coop.initial_columns(), coop.initial_genomes()
    parent, child = coop.occupants[PLANT][:2]
    state[[parent, child], :2] = [[1.8, 4.0], [1.8, 4.1]]
    state[parent, 2], state[child, 2] = .20, 0.
    before = genes.copy()
    next_state, next_genes = coop.advance(state, genes, np.zeros((coop.agents, 3)), .1)
    assert next_state[parent, 2] < state[parent, 2]
    assert next_state[child, 2] > 0.
    assert np.count_nonzero(next_genes[child] != before[parent]) == 1
    np.testing.assert_array_equal(next_genes[parent], before[parent])


def test_strangers_recolonize_a_vacancy_with_an_accounted_boundary_flow():
    coop = CoopEcosystem(1, True)
    state, genes = coop.initial_columns(), coop.initial_genomes()
    vacant = coop.occupants[INSECT]
    state[vacant, 2] = 0.
    genes[vacant] = 0.
    initial_stock = state[:coop.hopper + 1, 2].sum()
    intent = np.zeros((coop.agents, 3))
    paused, _ = coop.advance(state, genes.copy(), intent, .1)
    assert not paused[vacant, 2].any()
    paused[coop.boundary[INSECT], 6] = VACANCY_S - .1
    advanced, variants = coop.advance(paused, genes.copy(), intent, .1)
    replayed, replay_genes = coop.advance(paused, genes.copy(), intent, .1)
    np.testing.assert_array_equal(advanced, replayed)
    np.testing.assert_array_equal(variants, replay_genes)
    arrived = vacant[advanced[vacant, 2] >= MIN_STOCK[INSECT]]
    assert len(arrived) == 1
    assert variants[arrived, -6:].any()
    np.testing.assert_array_equal(variants[np.delete(coop.ids, arrived)], genes[np.delete(coop.ids, arrived)])
    imported = advanced[coop.boundary[INSECT], 2]
    assert imported > 0.
    assert advanced[coop.boundary[INSECT], 6] == 0.
    np.testing.assert_allclose(advanced[:coop.hopper + 1, 2].sum() - initial_stock, imported, rtol=0., atol=1e-12)


def test_scheduled_mucking_exports_litter_and_its_decomposers_only_in_the_pen():
    coop = CoopEcosystem(1, True)
    state, genes = coop.initial_columns(), coop.initial_genomes()
    inside, outside = np.flatnonzero(coop.pen)[-1], np.flatnonzero(~coop.pen)[-1]
    a, b = coop.occupants[DECOMPOSER][:2]
    state[[a, b], :2] = coop.cells[[inside, outside]]
    state[coop.waste[[inside, outside]], 2] = .4
    visit, quality = next(_appointment(i) for i in range(1, 20) if _appointment(i)[1] >= .8)
    state[coop.service, 6] = visit - .05
    intent = np.zeros((coop.agents, 3))
    cleaned, _ = coop.advance(state, genes.copy(), intent, .1)
    state[coop.service, 6] = 0.
    regular, _ = coop.advance(state, genes.copy(), intent, .1)
    assert _cell(state[[a, b], :2]).tolist() == [inside, outside]
    np.testing.assert_allclose(cleaned[[a, coop.waste[inside]], 2],
                               regular[[a, coop.waste[inside]], 2] * (1. - quality), atol=1e-12)
    np.testing.assert_array_equal(cleaned[[b, coop.waste[outside]], 2], regular[[b, coop.waste[outside]], 2])
    np.testing.assert_allclose(regular[:coop.hopper + 1, 2].sum() - cleaned[:coop.hopper + 1, 2].sum(),
                               cleaned[coop.service, 2], atol=1e-12)
    missed = next(i for i in range(1, 20) if _appointment(i)[1] == 0.)
    state[coop.service, 6] = missed * CLEAN_INTERVAL_S - .05
    skipped, _ = coop.advance(state, genes.copy(), intent, .1)
    assert skipped[coop.service, 2] == 0.
    assert coop.outputs(skipped, genes)[-1][16] == 1.


def test_darkness_stops_roosting_hens_and_rain_slows_insects():
    coop = CoopEcosystem(1, True)
    state, genes = coop.initial_columns(), coop.initial_genomes()
    state[0, :2] = [np.mean(GATE_CLEAR), DEPTH - .5]
    intent = np.tile([.6, .3, .4], (coop.agents, 1))
    sunny, _ = coop.advance(state, genes.copy(), intent, .1, (35., 0.))
    storm, _ = coop.advance(state, genes.copy(), intent, .1, (-15., 8.))
    np.testing.assert_array_equal(storm[0, :2], state[0, :2])
    assert np.linalg.norm(sunny[0, :2] - state[0, :2]) > 0.
    insects = coop.occupants[INSECT]
    assert np.linalg.norm(storm[insects, :2] - state[insects, :2]) < np.linalg.norm(sunny[insects, :2] - state[insects, :2])


def test_meshes_and_physical_gate_match_the_plan():
    closed, opened = (chicken_coop(count=6, free_roam=value).build_graph() for value in (False, True))
    for graph, expected in ((closed, False), (opened, True)):
        assert len({n["identity"].split("/")[0] for n in graph["nodes"] if n.get("part_role") == "coop-hen"}) == 6
        assert next(n for n in graph["nodes"] if n.get("flock_anchor"))["flock_free_roam"] == expected
    gate_z = lambda graph: next(n["reference_position"][2] for n in graph["nodes"]
                               if n["identity"].endswith("gate.rail_1"))
    assert gate_z(opened) > gate_z(closed)


def test_human_access_faces_outside_with_standing_room():
    graph = chicken_coop().build_graph()
    service = next(n for n in graph["nodes"] if n.get("part_role") == "coop-service-door")
    assert service["reference_position"][0] < 0.
    assert 0. < service["reference_position"][2] < DEPTH
    gate = next(n for n in graph["nodes"] if n["identity"].endswith("human_gate.stile_0"))
    assert gate["reference_position"][0] < 0.
    assert HUMAN_ACCESS[0] < gate["reference_position"][2] < HUMAN_ACCESS[1]
    assert 2 * gate["body_half_extent_m"][1] >= 2.05
    assert RUN_ROOF_HEIGHT > gate["reference_position"][1] + gate["body_half_extent_m"][1]
