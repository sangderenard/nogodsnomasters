"""Laws that Turing compiled for a level's chips: asking for one, and installing it in a level's package."""
import hashlib
import shutil
from pathlib import Path


def request(laws, name, directory, *, turing_root=None):
    """The compile request for one law of `laws` ({name: (source, inputs, outputs)})."""
    from hot_light_rows import write_row_request

    source, inputs, outputs = laws[name]
    return write_row_request(f"{name}_row", source, tuple(inputs), tuple(outputs), 1, directory, turing_root=turing_root,
                             shapes={**inputs, **outputs})


def timing(folder):
    """The standard timing card's table installed in a level's package -> its declaration."""
    from tempfile import TemporaryDirectory

    import timing_card
    from src.compiler.machine_studio_property_target import _stage_law_table

    chips = folder / "chips"
    chips.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder) as staging:
        product, _ = timing_card.build(timing_card.machine(crystal_hz=16_000_000, boot=True), staging, installed=True)
        card = _stage_law_table(Path(product["table"]), chips / "timing")
    return f'map_chip_timing "{card.relative_to(folder).as_posix()}"'


def install(products, folder, name):
    """A law's product copied into the level's package under a name that says which build it is -> its receipt there."""
    product = Path(products) / name / "product"
    manifest = (product / "nodus-row-tool-product.json").read_bytes()
    target = folder / "chips" / f"{name}-{hashlib.sha256(manifest).hexdigest()[:12]}"
    if not target.exists():
        shutil.copytree(product, target, ignore=shutil.ignore_patterns("compiler-work", "module_library"))
    return (target / "nodus-row-tool-product.receipt").relative_to(folder).as_posix()
