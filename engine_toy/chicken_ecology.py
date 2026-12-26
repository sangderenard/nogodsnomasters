"""Spatial nutrient transfers and managed-dt laws for the coop food chain."""

from functools import lru_cache

import numpy as np
import sympy as sp

from chicken_coop import (COOP_FLOOR, DEPTH, DRINKER, GATE_CLEAR, RAMP_CLEAR, RANGE_END, RUN_BOUNDS,
                          RUN_END, RUN_FLOOR, SPREADER, WIDTH, spawn_positions)
from chicken_flock import GENES, HIDDEN, INITIAL_CONNECTIONS, INITIAL_NEURONS
from learning_chips import mutate_connection


HEN, PLANT, INSECT, DECOMPOSER = range(4)
GRID = (8, 18)
CELLS = GRID[0] * GRID[1]
STOCK_TARGET = np.array([.12, .10, .025, .035])
MIN_STOCK = np.array([.006, .002, .0007, .001])
VACANCY_S = 5.
STRANGER_STOCK = STOCK_TARGET.copy()
CLEAN_INTERVAL_S = 120.
WORKER_ATTENDANCE = .80
WORKER_PUNCTUALITY = .75
WORKER_GOOD_JOB = .80
DEFAULT_SKY = (20., 0.)
STATE = ("x", "z", "stock", "hydration", "wellness", "heading", "age")
SCATTER = np.asarray(SPREADER) + np.array(((.35, -.43), (.57, -.30), (.76, -.19), (.78, .14), (.59, .31), (.36, .47)))


def equations():
    """Connected transfer ports publish one signed rate to each stock column."""
    dt = sp.Symbol("dt", real=True)
    pairs = tuple(sp.symbols(f"{name} {name}_rate", real=True) for name in STATE)
    return tuple(sp.Eq(sp.Symbol(f"{name}_next"), value + dt * rate)
                 for name, (value, rate) in zip(STATE, pairs, strict=True))


@lru_cache(maxsize=8)
def law_piece(batch):
    from honorary_engine_equation_catalogue import equation_piece

    return equation_piece("coop_connected_flows", equations(), batch=batch, retain_compilation=False)


def population_counts(hens):
    return hens, 3 * hens, 4 * hens, 3 * hens


def layout(hens):
    agents = sum(population_counts(hens))
    return agents, (agents + 3 * CELLS + 2 + len(STOCK_TARGET), len(STATE))


@lru_cache(maxsize=16)
def habitat_layout(hens, free_roam):
    return CoopEcosystem(hens, free_roam)


def _length(vector):
    return np.linalg.norm(vector, axis=-1)


def _cell(position):
    return np.ravel_multi_index(np.clip((position / (WIDTH, RANGE_END) * GRID).astype(int), 0,
                                        np.array(GRID) - 1).T, GRID)


def _walkable_hen(position, free_roam):
    x, z = position.T
    run = (x >= RUN_BOUNDS[0][0]) & (x <= RUN_BOUNDS[1][0]) & (z >= RUN_BOUNDS[0][1]) & (z <= RUN_BOUNDS[1][1])
    inside = (x >= .23) & (x <= WIDTH - .23) & (z >= .72) & (z <= DEPTH - .16)
    ramp = (x >= RAMP_CLEAR[0]) & (x <= RAMP_CLEAR[1]) & (z >= DEPTH - .24) & (z <= DEPTH + .84)
    gate = (x >= GATE_CLEAR[0]) & (x <= GATE_CLEAR[1]) & (z >= RUN_END - .34) & (z <= RUN_END + .32)
    yard = (x >= .22) & (x <= WIDTH - .22) & (z >= RUN_END + .22) & (z <= RANGE_END - .18)
    fixture_clear = (_length(position[:, None] - (SPREADER, DRINKER)) >= .23).all(axis=1)
    return fixture_clear & (run | inside | ramp | (free_roam & (gate | yard)))


@lru_cache(maxsize=64)
def _appointment(number):
    rng = np.random.default_rng(np.random.SeedSequence((4729, number)))
    arrives, on_time, good = rng.random(3) < (WORKER_ATTENDANCE, WORKER_PUNCTUALITY, WORKER_GOOD_JOB)
    booked = number * CLEAN_INTERVAL_S
    if not arrives:
        return booked, 0.
    delay = 0. if on_time else rng.uniform(8., 30.)
    return booked + delay, 1. if good else rng.uniform(.25, .50)


def _weather(sky):
    sun, rain = sky
    daylight = np.clip((sun + 6.) / 10., 0., 1.)
    wetness = np.clip(rain / 6., 0., 1.)
    temperature = 12. + 14. * np.clip(sun / 55., 0., 1.) - 4. * wetness
    warmth = np.clip((temperature - 5.) / 12., .15, 1.)
    return daylight, wetness, temperature, warmth


class CoopEcosystem:
    """Each organism is a lane in one common carrier and one managed dt system."""

    def __init__(self, hens, free_roam):
        self.hens = hens
        self.free_roam = free_roam
        self.counts = population_counts(hens)
        self.agents, self.shape = layout(hens)
        self.species = np.repeat(np.arange(len(self.counts)), self.counts)
        self.ids = np.arange(self.agents)
        self.occupants = tuple(self.ids[self.species == kind] for kind in range(len(self.counts)))
        x, z = np.meshgrid((np.arange(GRID[0]) + .5) * WIDTH / GRID[0],
                           (np.arange(GRID[1]) + .5) * RANGE_END / GRID[1], indexing="ij")
        self.cells = np.column_stack((x.ravel(), z.ravel()))
        self.soil, self.waste, self.grain = (self.agents + i * CELLS + np.arange(CELLS) for i in range(3))
        self.hopper = self.agents + 3 * CELLS
        # One boundary lane per species measures incoming tissue and the duration of a vacancy.
        self.boundary = self.hopper + 1 + np.arange(len(self.counts))
        self.service = self.shape[0] - 1
        self.vacancy_floor = (np.asarray(self.counts) + 3) // 4
        self.scattered = self.grain[_cell(SCATTER)]
        self.pen = self.cells[:, 1] <= RUN_END

    def initial_columns(self):
        result = np.zeros(self.shape)
        rng = np.random.default_rng(923)
        result[:self.hens, :2] = spawn_positions(self.hens)
        result[self.hens:self.agents, :2] = rng.uniform((.32, DEPTH + 1.0), (WIDTH - .33, RANGE_END - .26),
                                                       (self.agents - self.hens, 2))
        for cells in (self.soil, self.waste, self.grain):
            result[cells, :2] = self.cells
        result[:self.agents, 2] = STOCK_TARGET[self.species] * rng.uniform(.61, 1.34, self.agents)
        result[:self.agents, 3] = rng.uniform(.47, .88, self.agents)
        result[:self.agents, 4] = 1.
        result[self.soil, 2] = .17
        result[self.waste, 2] = .004
        np.add.at(result[:, 2], self.scattered, .07 / len(self.scattered))
        result[self.hopper, 2] = 4.93
        return result

    def initial_genomes(self):
        initial = np.concatenate((INITIAL_CONNECTIONS.ravel(), INITIAL_NEURONS.ravel()))
        genomes = np.tile(initial, (self.agents, 1))
        for i in range(self.agents):
            genomes[i] = mutate_connection(genomes[i:i+1], seed=123 + i)[0]
        return genomes

    def _targets(self, state):
        position, stock = state[:, :2], state[:, 2]
        food = np.concatenate((self.occupants[INSECT], self.scattered))
        allowed = (stock[food] > .0005) & ((position[food, 1] <= RUN_END) | self.free_roam)
        choices = (food[allowed], self.soil, self.occupants[PLANT], self.waste)
        target = np.empty(self.agents, dtype=int)
        for kind, agents in enumerate(self.occupants):
            sources = choices[kind]
            if not sources.size:
                sources = self.scattered
            distance = _length(position[agents, None] - position[sources])
            cost = distance / (.20 + np.sqrt(np.maximum(0., stock[sources])))
            if kind == PLANT:
                cost = distance
            target[agents] = sources[np.argmin(cost, axis=1)]
        return target

    def _steering_targets(self, state, targets, daylight, wetness):
        position = state[:self.agents, :2]
        desired = state[targets, :2].copy()
        hens = position[:self.hens]
        if daylight < .25 or wetness > .75:
            desired[:self.hens] = (np.mean(RAMP_CLEAR), DEPTH - .5)
        thirsty = (state[:self.hens, 3] < .55) & (hens[:, 1] <= RUN_END + .55)
        thirsty &= daylight >= .25
        desired[:self.hens][thirsty] = DRINKER
        gate_cross = (hens[:, 1] > RUN_END) != (desired[:self.hens, 1] > RUN_END)
        desired[:self.hens][gate_cross, 0] = np.mean(GATE_CLEAR)
        desired[:self.hens][gate_cross, 1] = np.where(hens[gate_cross, 1] > RUN_END, RUN_END - .5, RUN_END + .5)
        ramp_cross = (hens[:, 1] < DEPTH) != (desired[:self.hens, 1] < DEPTH)
        desired[:self.hens][ramp_cross, 0] = np.mean(RAMP_CLEAR)
        desired[:self.hens][ramp_cross, 1] = np.where(hens[ramp_cross, 1] < DEPTH, DEPTH + .6, DEPTH - .36)
        return desired - position

    def _transfer_requests(self, state, intent, targets, dt, daylight, wetness, warmth):
        position, stock = state[:, :2], state[:, 2]
        live = stock[:self.agents] >= MIN_STOCK[self.species]
        distance = _length(position[targets] - position[:self.agents])
        reach = np.array([.34, .44, .24, .31])[self.species]
        capacity = np.array([.033, .014, .009, .012])[self.species]
        effort = np.clip(.4 + intent[:, 2], .06, 1.)
        activity = np.array([daylight, (.35 + .65 * daylight) * warmth * (.9 + .3 * wetness),
                             (.25 + .75 * daylight) * warmth * (1. - .65 * wetness),
                             warmth * (.95 + .35 * wetness)])
        feeding = live * effort * capacity * (distance <= reach) * activity[self.species]
        local_waste = self.waste[_cell(position[:self.agents])]
        decomposition = feeding[self.occupants[DECOMPOSER]]
        feeding[self.occupants[DECOMPOSER]] *= .28
        recycle = self.soil[targets[self.occupants[DECOMPOSER]] - self.waste[0]]
        decay = np.array([.0028, .0008, .0011, .0012])[self.species]
        excrete = np.minimum(np.maximum(0., stock[:self.agents]) / dt, decay + .17 * feeding)

        # A dependent lane is seeded by a real tissue transfer from a nearby survivor.
        parents, offspring, birth = [], [], []
        for kind, group in enumerate(self.occupants):
            child = group[~live[group]]
            parent = group[stock[group] > 1.35 * STOCK_TARGET[kind]]
            if not child.size or not parent.size:
                continue
            separation = _length(position[child, None] - position[parent])
            nearest = np.argmin(separation, axis=1)
            close = separation[np.arange(len(child)), nearest] < .52
            parents.extend(parent[nearest[close]])
            offspring.extend(child[close])
            birth.extend(np.full(np.count_nonzero(close), MIN_STOCK[kind] / dt * 1.1))
        birth = np.asarray(birth)
        parent = np.asarray(parents, dtype=int)
        child = np.asarray(offspring, dtype=int)
        emit = min(stock[self.hopper] / dt, .018) / len(self.scattered)
        donor = np.concatenate((targets, self.ids, targets[self.occupants[DECOMPOSER]],
                                np.full(len(self.scattered), self.hopper), parent))
        recipient = np.concatenate((self.ids, local_waste, recycle, self.scattered, child))
        request = np.concatenate((feeding, excrete, .72 * decomposition, np.full(len(self.scattered), emit), birth))
        outgoing = np.bincount(donor, weights=request, minlength=len(stock))
        cap = np.clip(stock / np.maximum(outgoing * dt, 1e-15), 0., 1.)
        flow = request * cap[donor]
        rates = np.bincount(recipient, weights=flow, minlength=len(stock)) - np.bincount(donor, weights=flow, minlength=len(stock))
        return rates, parent, child, flow[len(flow) - len(child):]

    def _muck(self, state, rates, dt):
        """Export litter and the decomposer tissue living in that litter."""
        elapsed = state[self.service, 6]
        rates[self.service, 6] = 1.
        first = max(1, int(elapsed // CLEAN_INTERVAL_S))
        last = int((elapsed + dt) // CLEAN_INTERVAL_S)
        for number in range(first, last + 1):
            arrival, quality = _appointment(number)
            if not elapsed < arrival <= elapsed + dt or not quality:
                continue
            waste = self.waste[self.pen]
            decomposers = self.occupants[DECOMPOSER]
            cells = _cell(state[decomposers, :2])
            projected = state[:, 2] + dt * rates[:, 2]
            on_litter = self.pen[cells] & (projected[self.waste[cells]] > 0.)
            removed_from = np.concatenate((waste, decomposers[on_litter]))
            removed = np.maximum(0., projected[removed_from]) * quality
            rates[removed_from, 2] -= removed / dt
            rates[self.service, 2] += removed.sum() / dt

    def _admit_strangers(self, state, rates, dt):
        """Publish sparse arrivals on the same managed window as the food web."""
        projected_stock = state[:self.agents, 2] + dt * rates[:self.agents, 2]
        viable = projected_stock >= MIN_STOCK[self.species]
        living = np.bincount(self.species, weights=viable, minlength=len(self.counts))
        clocks = state[self.boundary, 6]
        vacancy = living < self.vacancy_floor
        rates[self.boundary, 6] = np.where(vacancy, 1., -clocks / dt)
        arrivals = []
        for kind in np.flatnonzero(vacancy & (clocks + dt >= VACANCY_S - 1e-12)):
            group = self.occupants[kind]
            empty = group[(~viable[group]) & (projected_stock[group] <= 1e-12)]
            if not empty.size:
                continue
            boundary = self.boundary[kind]
            sequence = round(state[boundary, 2] / STRANGER_STOCK[kind])
            rng = np.random.default_rng(np.random.SeedSequence((20261225, int(kind), sequence)))
            slot = rng.choice(empty)
            if kind == HEN:
                position = (np.mean(GATE_CLEAR), RUN_END + .26) if self.free_roam else spawn_positions(self.hens)[slot]
            else:
                position = self.cells[rng.choice(np.flatnonzero(self.cells[:, 1] > DEPTH + .6))]
            newcomer = (*position, projected_stock[slot] + STRANGER_STOCK[kind], .65, .65, 0., 0.)
            rates[slot] = (newcomer - state[slot]) / dt
            rates[boundary, 2] = STRANGER_STOCK[kind] / dt
            rates[boundary, 6] = -clocks[kind] / dt
            arrivals.append((slot, int(rng.integers(2**31))))
        return arrivals

    def advance(self, state, genomes, intent, dt, sky=DEFAULT_SKY):
        import graph_physics  # Put the canonical Turing checkout on the runtime path.
        from examples.llvm_dt_system import dt_system

        if not np.isfinite(dt) or dt <= 0.:
            raise ValueError("The coop needs a finite positive dt window")
        position, stock, water, wellness, heading, age = state[:, :2], *state[:, 2:].T
        daylight, wetness, _, warmth = _weather(sky)
        target = self._targets(state)
        rate, p, c, births = self._transfer_requests(state, intent, target, dt, daylight, wetness, warmth)
        live = stock[:self.agents] >= MIN_STOCK[self.species]
        velocity = np.tanh(intent[:, :2]) * np.array([.88, 0., .42, .09])[self.species, None]
        velocity *= (live * (.38 + .62 * wellness[:self.agents]))[:, None]
        hens_inside = position[:self.hens, 1] < DEPTH
        velocity[:self.hens] *= np.where(hens_inside, daylight, .45 + .55 * daylight)[:, None]
        velocity[self.occupants[INSECT]] *= warmth * (1. - .75 * wetness)
        proposed = position[:self.agents].copy()
        for axis in range(2):
            attempt = proposed[:self.hens].copy()
            attempt[:, axis] += velocity[:self.hens, axis] * dt
            proposed[:self.hens] = np.where(_walkable_hen(attempt, self.free_roam)[:, None], attempt, proposed[:self.hens])
        proposed[self.hens:] = np.clip(proposed[self.hens:] + velocity[self.hens:] * dt,
                                      (.19, DEPTH + .28), (WIDTH - .19, RANGE_END - .16))
        rates = np.zeros_like(state)
        rates[:self.agents, :2] = (proposed - position[:self.agents]) / dt
        rates[:, 2] = rate
        cup = _length(position[:self.hens] - DRINKER) < .43
        rates[:self.hens, 3] = np.where(cup, .72 * (1. - water[:self.hens]), -.030 * water[:self.hens])
        exposure = np.where(position[:self.hens, 1] <= RUN_END, np.mean(stock[self.waste[self.pen]] > .014), 0.)
        reserve = np.minimum(1., stock[:self.agents] / STOCK_TARGET[self.species])
        reserve[:self.hens] *= np.sqrt(water[:self.hens]) * (1. - .65 * exposure) * (.65 + .35 * warmth)
        rates[:self.agents, 4] = .30 * (live * reserve - wellness[:self.agents])
        wanted = np.arctan2(velocity[:, 0], velocity[:, 1])
        turn = (wanted - heading[:self.agents] + np.pi) % (2 * np.pi) - np.pi
        rates[:self.agents, 5] = np.where(_length(velocity) > .025, np.clip(turn / dt, -6., 6.), 0.)
        rates[:self.agents, 6] = live
        self._muck(state, rates, dt)
        arrivals = self._admit_strangers(state, rates, dt)
        columns = {name: state[:, i].copy() for i, name in enumerate(STATE)}
        columns.update({f"{name}_rate": rates[:, i].copy() for i, name in enumerate(STATE)})
        managed, _, rounds = dt_system((law_piece(len(state)),), columns, rounds=1, round_dt=dt, dx=.20,
                                       dt_initial=dt, rollback=True, numpy_compiled=False)
        if not np.isclose(rounds[0][0], dt, rtol=0., atol=1e-12):
            raise RuntimeError("The coop dt system did not finish its managed window")
        advanced = np.column_stack(tuple(getattr(managed, name) for name in STATE))
        for parent, child in zip(p[births > 0.], c[births > 0.], strict=True):
            if advanced[child, 2] >= MIN_STOCK[self.species[child]]:
                seed = 191 + child + int(age[parent] * 100.)
                genomes[child] = mutate_connection(genomes[parent:parent+1], seed=seed)[0]
                if not genomes[child, -HIDDEN:].any():
                    genomes[child, -1] = 1.
        founder = np.concatenate((INITIAL_CONNECTIONS, INITIAL_NEURONS), axis=1)
        for slot, seed in arrivals:
            genomes[slot] = mutate_connection(founder, seed=seed)[0]
        return advanced, genomes

    def outputs(self, state, genomes, sky=DEFAULT_SKY):
        position, stock, water, wellness, heading, age = state[:, :2], *state[:, 2:].T
        daylight, wetness, temperature, _ = _weather(sky)
        target = self._targets(state)
        offset = self._steering_targets(state, target, daylight, wetness)
        direction = offset / np.maximum(_length(offset), .20)[:, None]
        reserve = np.minimum(1., stock[:self.agents] / STOCK_TARGET[self.species])
        need = 1. - reserve
        observation = np.column_stack((direction, np.minimum(1., stock[target] * 6), wellness[:self.agents],
                                       need, 1. - water[:self.agents], np.sin(heading[:self.agents]),
                                       np.cos(heading[:self.agents])))
        x, z = position[:self.hens].T
        ramp = (x >= RAMP_CLEAR[0]) & (x <= RAMP_CLEAR[1])
        elevation = (COOP_FLOOR - RUN_FLOOR) * np.clip(1. - (z - DEPTH) / .83, 0., 1.)
        elevation = np.where((z < DEPTH) | ramp, elevation, np.where(z > RUN_END, -RUN_FLOOR, 0.))
        peck = (_length(position[target[:self.hens]] - position[:self.hens]) < .34) * .19
        peck *= 1. + np.sin(age[:self.hens] * 17.6)
        peck[stock[:self.hens] < MIN_STOCK[HEN]] = 1.28
        pose = np.column_stack((x, z, heading[:self.hens], peck, elevation))
        dirty = np.mean(stock[self.waste[self.pen]] > .014)
        elapsed = age[self.service]
        number = int(elapsed // CLEAN_INTERVAL_S)
        visit, quality = _appointment(number)
        due = number > 0 and (elapsed < visit or quality < .80)
        metrics = (100. * dirty, wellness[:self.hens].mean(), stock[self.hopper], stock[:self.hopper + 1].sum(),
                   *(stock[group].sum() for group in self.occupants), stock[self.waste].sum(), stock[self.soil].sum(),
                   stock[self.boundary].sum(),
                   *(np.count_nonzero(stock[group] >= MIN_STOCK[kind]) for kind, group in enumerate(self.occupants)),
                   stock[self.service], float(due), quality if number > 0 and elapsed >= visit else 0.,
                   temperature, sky[1], daylight, elapsed)
        return observation, genomes[:, :-HIDDEN], genomes[:, -HIDDEN:], pose, metrics
