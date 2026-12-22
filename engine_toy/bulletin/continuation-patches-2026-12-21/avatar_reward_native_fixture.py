"""Focused canonical native parity for the real avatar game reward equations.

Run using the canonical Turing compiler environment, from C:/dev/Powershell/turing,
with PYTHONPATH including engine_toy and Turing. The actual Nodus CPU-row callable
is tested with survival only, a confirmed credit, a received hit, and stopped actor.
"""
import ctypes
import json
import numpy as np
from avatar_learning import compile_game_reward, game_reward_equations
from projectile_laws import scalar


def test_existing_avatar_reward_law_native(tmp_path):
    product=compile_game_reward(tmp_path)
    manifest=json.loads((tmp_path/"avatar-reward-product.json").read_text())
    assert tuple(manifest["inputs"])==product.input_names
    assert tuple(manifest["outputs"])==product.output_names
    library=ctypes.CDLL(str(product.library_path))
    function=getattr(library,product.name)
    pointer=ctypes.c_void_p
    function.argtypes=[ctypes.POINTER(pointer),ctypes.POINTER(ctypes.c_int32)]
    function.restype=None
    basis=dict(seconds=.75,survival_rate=1.,confirmed_hits=0.,hit_reward=3.,received_hits=0.,hit_penalty=5.,
               alive=1.,discount=.9,future_value=1.25)
    for changes in ({},{"confirmed_hits":1.},{"received_hits":1.},{"received_hits":1.,"alive":0.}):
        values={**basis,**changes}
        expected=scalar(game_reward_equations(),**values)
        columns=[np.asarray([values[name]],dtype=np.float64) for name in product.input_names]
        columns.extend(np.full(1,np.nan) for _ in product.output_names)
        function((pointer*len(columns))(*(column.ctypes.data for column in columns)),None)
        observed=dict(zip(product.output_names,(column[0] for column in columns[len(product.input_names):])))
        np.testing.assert_allclose([observed[key] for key in expected],[expected[key] for key in expected],rtol=1e-13,atol=1e-13)
