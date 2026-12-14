"""A python chip: a gate-driven attack/release envelope, one lane per instance.

Each column is [batch]; the level is state (the row returns level_next, the table carries it back). Written in
tensor operations only, so the chip programmer can compile it through Turing's AST ingest to a Nodus row tool.
"""


def envelope_row(gate, level, attack_s, release_s, dt):
    rising = gate.clamp(min=0.0, max=1.0)
    tau = rising * attack_s + (1.0 - rising) * release_s
    step = 1.0 - (-dt / tau.clamp(min=1e-6)).exp()
    return level + (rising - level) * step
