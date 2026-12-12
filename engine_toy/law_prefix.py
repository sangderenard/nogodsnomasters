"""Law modules for an insert: `<module>__<prefix>` is `<module>`'s law with
every column named `<prefix>_<column>` (a machine holding several of the
same chip: the triple oscillator's three tone cells, osc_1 .. osc_3).

A module offers it with `prefixed(prefix) -> (stage_laws, PARAMS)`. The
name is an ordinary module name, so every reader (bench_laws, bench_package,
machine_origin) imports it as it imports any law, and its stage keys
(`crt_tone_source__osc_1.oscillator`) stay names a compiled symbol can carry.
"""
import importlib
import importlib.abc
import importlib.util
import sys
import types


class _Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path=None, target=None):
        if "__" not in name or name.startswith("_") or "." in name:
            return None
        base, _, prefix = name.rpartition("__")
        if not base or not prefix:
            return None
        try:
            if importlib.util.find_spec(base) is None:
                return None
        except (ImportError, ValueError):
            return None
        return importlib.util.spec_from_loader(name, self)

    def create_module(self, spec):
        return types.ModuleType(spec.name)

    def exec_module(self, module):
        base, _, prefix = module.__name__.rpartition("__")
        source = importlib.import_module(base)
        if not hasattr(source, "prefixed"):
            raise ImportError(f"{base} offers no prefixed law (for {module.__name__})")
        module.stage_laws, module.PARAMS = source.prefixed(prefix)
        module.PREFIX, module.BASE = prefix, base


def install():
    if not any(isinstance(f, _Finder) for f in sys.meta_path):
        sys.meta_path.append(_Finder())


install()
