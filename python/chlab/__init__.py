"""ProdRescue consistent hashing research lab.

Modular entry points for the four published simulation regimes, so the same
code can later back an interactive ProdRescue AI SaaS lab.
"""

from .hashes import HashRing, JumpHashRouter, MaglevHash, RendezvousHash, jump_consistent_hash
from .regimes import run_all

__all__ = [
    "HashRing",
    "JumpHashRouter",
    "MaglevHash",
    "RendezvousHash",
    "jump_consistent_hash",
    "run_all",
]
