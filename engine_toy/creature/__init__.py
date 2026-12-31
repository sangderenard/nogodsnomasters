"""A posable, simulated humanoid creature in standard glTF/VRM form. See README.md."""
from .body import Figure
from .creature import Creature, TickEnvelope
from .look import LookConflict, LookLibrary

__all__ = ["Creature", "Figure", "LookConflict", "LookLibrary", "TickEnvelope"]
