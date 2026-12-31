"""ASCII tensor-to-text network built strictly on the existing ``learning_chips`` + ``learning_rack`` NN machine
and Turing's original ``ascii_diff`` source (``compiled_score.py``, ``charset_ops.py``, ``stream_atlas.frag``).

No custom Python optimizer or substitute trainer:
  * Forward law: original ``compiled_score.glyph_scores`` (``patches @ weights + bias``).
  * NN machine compilation: ``learning_chips.Network`` -> ``assemble_forward`` ->
    ``invert_forward`` -> ``compile_loss_card(MSE)`` -> ``assemble_nn_chip`` (native
    LLVM forward + ProcessGraph VJP + native Adam ``TrainingChip``) and
    ``learning_rack.burn_nn_chip`` (Nodus ``machine-table.v1``).
  * Dataset delivery: writes standard ``.npz`` minibatches read back by
    ``learning_chips.dataset(path, ports)`` for ANY delivered character set.
  * Text output shader: original ``turing/src/rendering/ascii_diff/stream.vert`` +
    ``stream_atlas.frag`` on OpenGL 4.3, plus UTF-8 terminal text lines.
"""
from __future__ import annotations

import ctypes as c
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image, ImageFont

_ENGINE_TOY = Path(__file__).resolve().parent
_ROOT = _ENGINE_TOY.parent
_TURING = _ROOT / "turing"
for _p in (_ENGINE_TOY, _TURING):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

ASCII_DIFF_DIR = _TURING / "src" / "rendering" / "ascii_diff"
DEFAULT_KERNEL_ARCHIVE = _ROOT / "artifacts" / "turing-ascii-live" / "dist" / "ascii-motion-kernels.zip"
STREAM_VERT_PATH = ASCII_DIFF_DIR / "stream.vert"
STREAM_ATLAS_FRAG_PATH = ASCII_DIFF_DIR / "stream_atlas.frag"
CONSOLA_FONT_PATH = ASCII_DIFF_DIR / "consola.ttf"


# ---------------------------------------------------------------------
#  ORIGINAL MARBLE STUDIO ABSTRACT TENSOR FORWARD LAW
#  (exact math from turing/src/rendering/ascii_diff/compiled_score.py)
# ---------------------------------------------------------------------
def ascii_glyph_scores(patches, weights, bias):
    """Exact ``compiled_score.glyph_scores`` in AbstractTensor."""
    return patches @ weights + bias


def _im2col_3x3_matrix() -> np.ndarray:
    """Exact binary gather matrix ``(40, 162)`` extracting all 18 ``3x3`` windows from an ``8x5`` cell."""
    mat = np.zeros((40, 18 * 9), dtype=np.float64)
    col = 0
    for y in range(6):
        for x in range(3):
            for dy in range(3):
                for dx in range(3):
                    mat[(y + dy) * 5 + (x + dx), col] = 1.0
                    col += 1
    return mat


def _pool_2x1_matrices() -> tuple[np.ndarray, np.ndarray]:
    """Exact binary gather matrices ``(18, 9)`` selecting even/odd rows for ``2x1`` spatial 2D max-pooling."""
    even = np.zeros((18, 9), dtype=np.float64)
    odd = np.zeros((18, 9), dtype=np.float64)
    tok = 0
    for py in range(3):
        for px in range(3):
            even[(2 * py) * 3 + px, tok] = 1.0
            odd[(2 * py + 1) * 3 + px, tok] = 1.0
            tok += 1
    return even, odd


_IM2COL_3X3 = _im2col_3x3_matrix()
_POOL_EVEN, _POOL_ODD = _pool_2x1_matrices()


def ascii_conv_pool_transformer(
    patches,
    im2col,
    pool_e,
    pool_o,
    conv_w,
    conv_b,
    w_q,
    w_k,
    w_v,
    w_o,
    w_ff1,
    b_ff1,
    w_ff2,
    b_ff2,
    w_head,
    b_head,
):
    """2D Convolution + 2D Max-Pooling + Self-Attention Transformer ASCII chip in pure AbstractTensor.

    Architecture on a ``(B, 40)`` ``5x8`` glyph cell (100% loop-free pure tensor ops):
      1. ``3x3`` 2D convolution via im2col gather ``(B, 40) @ im2col -> (B, 18, 9) @ conv_w + conv_b`` + ``tanh``
      2. ``2x1`` spatial 2D max-pooling ``maximum(even_rows, odd_rows)`` -> ``9`` visual tokens ``(B, 9, C)``
      3. Scaled dot-product self-attention ``softmax(Q K^T / sqrt(C)) V`` + residual projection
      4. Token feed-forward MLP + residual skip
      5. Spatial token readout -> ``(B, G)`` glyph logits
    """
    b = int(patches.shape[0])
    c = int(conv_w.shape[1])

    # 1. 2D 3x3 valid convolution across the 8x5 cell -> 6x3 = 18 receptive fields x C stroke filters.
    cols = (patches @ im2col).reshape((b, 18, 9))            # (B, 18, 9)
    conv = (cols @ conv_w + conv_b).tanh()                   # (B, 18, C)

    # 2. 2D 2x1 vertical smooth max-pooling -> 9 spatial visual tokens (B, 9, C).
    #    Smooth C^inf approximation to max(a, b) avoids finite-difference hinge kinks during VJP certification.
    conv_t = conv.transpose(1, 2)                            # (B, C, 18)
    row_even = (conv_t @ pool_e).transpose(1, 2)             # (B, 9, C)
    row_odd = (conv_t @ pool_o).transpose(1, 2)              # (B, 9, C)
    diff = row_even - row_odd
    pooled = (row_even + row_odd) * 0.5 + (diff * diff + 1.0e-4).sqrt() * 0.5

    # 3. Scaled dot-product self-attention transformer block.
    q = pooled @ w_q                                         # (B, 9, C)
    k = pooled @ w_k                                         # (B, 9, C)
    v = pooled @ w_v                                         # (B, 9, C)
    attn_scores = (q @ k.transpose(1, 2)) * (1.0 / (float(c) ** 0.5))
    attn = attn_scores.softmax(dim=2)                        # (B, 9, 9)
    ctx = pooled + (attn @ v) @ w_o                          # (B, 9, C)

    # 4. Token FFN + residual skip.
    tok = ctx + ((ctx @ w_ff1 + b_ff1).tanh() @ w_ff2 + b_ff2)

    # 5. Spatial token readout -> glyph logits (B, G).
    feat = tok.reshape((b, 9 * c))
    return feat @ w_head + b_head


# ---------------------------------------------------------------------
#  BAKED MARBLE STUDIO PROFILES & ANY-CHARSET DATASET WRITER
# ---------------------------------------------------------------------
@dataclass(frozen=True)
class AsciiProfileSpec:
    name: str
    ramp: str
    cell_w: int
    cell_h: int
    weights: np.ndarray      # (P, G) float64
    bias: np.ndarray         # (1, G) float64
    atlas: np.ndarray        # (G, H, W) uint8


def load_marble_profile(
    profile_name: str = "Detailed",
    archive_path: str | Path = DEFAULT_KERNEL_ARCHIVE,
) -> AsciiProfileSpec:
    """Load one baked Marble Studio ASCII profile from ``ascii-motion-kernels.zip``."""
    with ZipFile(archive_path) as zf:
        manifest = json.loads(zf.read("manifest.json"))
        prof = next((p for p in manifest["profiles"] if p["name"] == profile_name), None)
        if prof is None:
            available = [p["name"] for p in manifest["profiles"]]
            raise ValueError(f"unknown Marble Studio ASCII profile {profile_name!r}; expected one of {available}")
        cw, ch = int(prof["w"]), int(prof["h"])
        folder = prof["directory"]
        ramp = str(prof["ramp"])
        g = len(ramp)
        if "glyphCount" in prof:
            gc = int(prof["glyphCount"])
            enc = np.frombuffer(zf.read(f"{folder}/encoder.f64le"), dtype="<f8").reshape(cw * ch, 2)
            dec = np.frombuffer(zf.read(f"{folder}/decoder.f64le"), dtype="<f8").reshape(2, gc)
            weights = np.ascontiguousarray(enc @ dec, dtype=np.float64)
            bias = np.frombuffer(zf.read(f"{folder}/bias.f64le"), dtype="<f8").reshape(1, gc).copy()
            atlas = np.frombuffer(zf.read(f"{folder}/atlas.u8"), dtype=np.uint8).reshape(gc, ch, cw).copy()
        else:
            weights = np.frombuffer(zf.read(f"{folder}/weights.f64le"), dtype="<f8").reshape(cw * ch, g).copy()
            bias = np.frombuffer(zf.read(f"{folder}/bias.f64le"), dtype="<f8").reshape(1, g).copy()
            atlas = np.frombuffer(zf.read(f"{folder}/atlas.u8"), dtype=np.uint8).reshape(g, ch, cw).copy()
    return AsciiProfileSpec(profile_name, ramp, cw, ch, weights, bias, atlas)


def build_charset_atlas(
    charset: str,
    *,
    cell_size: tuple[int, int] = (5, 8),
    font_path: str | Path = CONSOLA_FONT_PATH,
    font_px: int = 8,
) -> tuple[str, np.ndarray]:
    """Rasterize ANY character set using Turing's original ``ascii_diff.charset_ops.generate_variants``."""
    from src.rendering.ascii_diff.charset_ops import generate_variants

    ramp = "".join(dict.fromkeys(charset))
    if len(ramp) < 2:
        raise ValueError("charset must contain at least 2 distinct characters")
    cw, ch = int(cell_size[0]), int(cell_size[1])
    font = ImageFont.truetype(str(font_path), int(font_px))
    variants = generate_variants(ramp, [font], cw, ch, 0)
    atlas = np.stack([np.asarray(v, dtype=np.uint8) for v in variants], axis=0)
    return ramp, atlas


def write_charset_dataset_folder(
    charset: str,
    directory: str | Path,
    *,
    batch_size: int = 16,
    cell_size: tuple[int, int] = (5, 8),
    batches: int = 12,
    seed: int = 7,
) -> dict:
    """Write ``.npz`` minibatches consumable directly by ``learning_chips.dataset(directory, ports)``."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    ramp, atlas = build_charset_atlas(charset, cell_size=cell_size)
    g = len(ramp)
    cw, ch = int(cell_size[0]), int(cell_size[1])
    base = atlas.reshape(g, cw * ch).astype(np.float64) / 255.0
    rng = np.random.default_rng(int(seed))

    for b_idx in range(int(batches)):
        # Cycle through every glyph evenly + realistic contrast/noise jitter.
        labels = np.array([(b_idx * int(batch_size) + i) % g for i in range(int(batch_size))], dtype=np.int64)
        gain = rng.uniform(0.80, 1.12, size=(int(batch_size), 1))
        offset = rng.uniform(-0.04, 0.05, size=(int(batch_size), 1))
        noise = rng.normal(0.0, 0.025, size=(int(batch_size), cw * ch))
        patches = np.clip(base[labels] * gain + offset + noise, 0.0, 1.0)
        # Keep exact clean masks in batch 0 so certification sees clean anchors.
        if b_idx == 0:
            patches = base[labels].copy()
        target = np.zeros((int(batch_size), g), dtype=np.float64)
        target[np.arange(int(batch_size)), labels] = 1.0
        np.savez(directory / f"batch-{b_idx:04d}.npz", patches=patches, target=target)

    return {
        "directory": directory,
        "ramp": ramp,
        "atlas": atlas,
        "cell_w": cw,
        "cell_h": ch,
        "batch_size": int(batch_size),
        "glyph_count": g,
        "batches": int(batches),
    }


def slice_image_to_patches(
    image: np.ndarray | Image.Image | str | Path,
    *,
    cols: int = 60,
    cell_w: int = 5,
    cell_h: int = 8,
    rgb: bool = False,
) -> tuple[np.ndarray, int, int]:
    """Slice an image or tensor into ``[N, cell_w * cell_h]`` normalized patches in ``[0, 1]``."""
    if isinstance(image, (str, Path)):
        im = Image.open(image)
    elif isinstance(image, Image.Image):
        im = image
    else:
        arr = np.asarray(image)
        if arr.dtype != np.uint8:
            arr = np.clip(arr * (255.0 if float(arr.max()) <= 1.0 else 1.0), 0.0, 255.0).astype(np.uint8)
        im = Image.fromarray(arr)

    im = im.convert("RGB" if rgb else "L")
    w_orig, h_orig = im.size
    target_w = int(cols) * int(cell_w)
    rows = max(1, int(round((h_orig / max(1, w_orig)) * cols * (cell_w / cell_h))))
    target_h = rows * int(cell_h)
    resized = np.asarray(im.resize((target_w, target_h), Image.Resampling.LANCZOS), dtype=np.float64) / 255.0
    if rgb:
        patches = resized.reshape(rows, cell_h, cols, cell_w, 3).transpose(0, 2, 4, 1, 3).reshape(-1, cell_w * cell_h)
    else:
        patches = resized.reshape(rows, cell_h, cols, cell_w).transpose(0, 2, 1, 3).reshape(-1, cell_w * cell_h)
    return np.ascontiguousarray(patches, dtype=np.float64), rows, int(cols)


# ---------------------------------------------------------------------
#  REAL learning_chips + learning_rack NN MACHINE BUILDERS
#  (mirrors engine_toy/avatar_learning.py directly)
# ---------------------------------------------------------------------
def ascii_network(*, batch_size: int = 16, pixels: int = 40, glyph_count: int = 15):
    """Exact ``learning_chips.Network`` for ``learning_rack.carrier()``."""
    from learning_chips import Network, Port

    return Network(
        f"ascii_scores_b{batch_size}_g{glyph_count}",
        ascii_glyph_scores,
        (
            Port("patches", (int(batch_size), int(pixels))),
            Port("weights", (int(pixels), int(glyph_count)), parameter=True),
            Port("bias", (1, int(glyph_count)), parameter=True),
        ),
    )


def initial_examples(*, batch_size: int, pixels: int, glyph_count: int, seed: int = 29,
                     weights: np.ndarray | None = None, bias: np.ndarray | None = None) -> tuple[dict, dict]:
    rng = np.random.default_rng(int(seed))
    w = (np.ascontiguousarray(weights, dtype=np.float64) if weights is not None
         else rng.normal(0.0, np.sqrt(2.0 / (pixels + glyph_count)), (pixels, glyph_count)))
    b = (np.ascontiguousarray(bias, dtype=np.float64).reshape(1, glyph_count) if bias is not None
         else np.zeros((1, glyph_count), dtype=np.float64))
    return tuple(
        {"patches": rng.uniform(0.0, 1.0, (int(batch_size), int(pixels))), "weights": w.copy(), "bias": b.copy()}
        for _ in range(2)
    )


def specificity_logit_loss(prediction, target):
    """Specificity & wrong-punishing logit loss card for ``learning_rack.carrier()``'s
    removable ``LOSS CARD`` expansion-20 slot.

    Combines three smooth, strictly differentiable pressures on raw logits ``(B, G)``:
      1. Temperature-sharpened cross-entropy (``tau = 2/3``): competes every wrong logit
         exponentially against the true glyph logit.
      2. Wrong-class margin punishment (smooth squared hinge, margin ``1.0``): penalizes
         every wrong glyph whose logit approaches or exceeds ``z_true - 1.0``.
      3. Low-entropy specificity pressure: penalizes flat / hedging softmax distributions
         so the network commits crisply to the winning glyph.
    """
    b = float(int(prediction.shape[0]))
    g = float(int(prediction.shape[1]))

    probs = (prediction * 1.5).softmax(dim=1)
    log_probs = (probs + 1.0e-9).log()
    ce = -(target * log_probs).mean() * g

    ones_bg = target * 0.0 + 1.0
    ones_gg = (ones_bg.transpose(0, 1) @ ones_bg) * (1.0 / b)
    true_logit = (prediction * target) @ ones_gg
    wrong_mask = 1.0 - target
    violation = prediction - true_logit + 1.0
    smooth_relu = 0.5 * (violation + (violation * violation + 0.04).sqrt())
    wrong_penalty = (wrong_mask * smooth_relu * smooth_relu).mean()

    entropy = -(probs * log_probs).mean() * g
    return ce + 0.75 * wrong_penalty + 0.15 * entropy


def resolve_loss_card(loss_card: str = "specificity"):
    """Return a ``learning_chips.LossCard`` for the carrier's removable ``LOSS CARD`` slot."""
    from learning_chips import MSE, LossCard

    if isinstance(loss_card, LossCard):
        return loss_card
    if loss_card == "mse":
        return MSE
    if loss_card in ("specificity", "specificity_ce_margin"):
        return LossCard("specificity_ce_margin", specificity_logit_loss)
    raise ValueError(f"unknown loss_card {loss_card!r}; expected 'specificity' or 'mse'")


def _onehot_loss_cases(forward_fn, cases, *, batch_size: int, glyph_count: int, seed: int):
    from learning_chips import _eager

    rng = np.random.default_rng(int(seed) + 1)
    out = []
    for case in cases:
        idx = rng.integers(0, int(glyph_count), size=int(batch_size))
        tgt = np.zeros((int(batch_size), int(glyph_count)), dtype=np.float64)
        tgt[np.arange(int(batch_size)), idx] = 1.0
        out.append({"prediction": _eager(forward_fn, case), "target": tgt})
    return tuple(out)


def build_ascii_training_chip(
    directory: str | Path,
    *,
    batch_size: int = 16,
    pixels: int = 40,
    glyph_count: int = 15,
    learning_rate: float = 0.04,
    accumulation: int = 1,
    clipping: float | None = 1.0,
    weights: np.ndarray | None = None,
    bias: np.ndarray | None = None,
    seed: int = 29,
    loss_card: str = "specificity",
):
    """Certify forward, reverse VJP, removable loss card (default ``specificity_ce_margin``),
    and native LLVM Adam ``TrainingChip`` using the existing ``learning_chips`` NN machine pipeline."""
    from learning_chips import (
        AdamCard,
        assemble_forward,
        assemble_nn_chip,
        compile_loss_card,
        invert_forward,
    )

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    net = ascii_network(batch_size=batch_size, pixels=pixels, glyph_count=glyph_count)
    cases = initial_examples(
        batch_size=batch_size, pixels=pixels, glyph_count=glyph_count,
        seed=seed, weights=weights, bias=bias,
    )
    forward = assemble_forward(net, cases, directory)
    reverse = invert_forward(forward, directory)
    card = resolve_loss_card(loss_card)
    loss_cases = _onehot_loss_cases(
        ascii_glyph_scores, cases, batch_size=batch_size, glyph_count=glyph_count, seed=seed,
    )
    loss_chip = compile_loss_card(card, loss_cases, directory)
    adam = AdamCard(learning_rate=learning_rate, accumulation=accumulation, clipping=clipping)
    return assemble_nn_chip(forward, reverse, loss_chip, adam, directory)


def ascii_transformer_network(*, batch_size: int = 16, channels: int = 8, glyph_count: int = 16):
    """``learning_chips.Network`` for the Conv2D + MaxPool + Transformer chip on ``learning_rack.carrier()``."""
    from learning_chips import Network, Port

    b, c, g = int(batch_size), int(channels), int(glyph_count)
    return Network(
        f"ascii_conv_pool_transformer_b{b}_c{c}_g{g}",
        ascii_conv_pool_transformer,
        (
            Port("patches", (b, 40)),
            Port("im2col", (40, 162)),
            Port("pool_e", (18, 9)),
            Port("pool_o", (18, 9)),
            Port("conv_w", (9, c), parameter=True),
            Port("conv_b", (1, 1, c), parameter=True),
            Port("w_q", (c, c), parameter=True),
            Port("w_k", (c, c), parameter=True),
            Port("w_v", (c, c), parameter=True),
            Port("w_o", (c, c), parameter=True),
            Port("w_ff1", (c, c), parameter=True),
            Port("b_ff1", (1, 1, c), parameter=True),
            Port("w_ff2", (c, c), parameter=True),
            Port("b_ff2", (1, 1, c), parameter=True),
            Port("w_head", (9 * c, g), parameter=True),
            Port("b_head", (1, g), parameter=True),
        ),
    )


def initial_transformer_examples(*, batch_size: int = 16, channels: int = 8, glyph_count: int = 16, seed: int = 29) -> tuple[dict, dict]:
    rng = np.random.default_rng(int(seed))
    c, g = int(channels), int(glyph_count)
    params = {
        "conv_w": rng.normal(0.0, np.sqrt(2.0 / (9 + c)), (9, c)),
        "conv_b": np.zeros((1, 1, c), dtype=np.float64),
        "w_q": rng.normal(0.0, np.sqrt(1.0 / c), (c, c)),
        "w_k": rng.normal(0.0, np.sqrt(1.0 / c), (c, c)),
        "w_v": rng.normal(0.0, np.sqrt(1.0 / c), (c, c)),
        "w_o": rng.normal(0.0, np.sqrt(1.0 / c), (c, c)),
        "w_ff1": rng.normal(0.0, np.sqrt(2.0 / (2 * c)), (c, c)),
        "b_ff1": np.zeros((1, 1, c), dtype=np.float64),
        "w_ff2": rng.normal(0.0, np.sqrt(2.0 / (2 * c)), (c, c)),
        "b_ff2": np.zeros((1, 1, c), dtype=np.float64),
        "w_head": rng.normal(0.0, np.sqrt(2.0 / (9 * c + g)), (9 * c, g)),
        "b_head": np.zeros((1, g), dtype=np.float64),
    }
    return tuple(
        {
            **{k: v.copy() for k, v in params.items()},
            "patches": rng.uniform(0.0, 1.0, (int(batch_size), 40)),
            "im2col": _IM2COL_3X3.copy(),
            "pool_e": _POOL_EVEN.copy(),
            "pool_o": _POOL_ODD.copy(),
        }
        for _ in range(2)
    )


def build_ascii_transformer_chip(
    directory: str | Path,
    *,
    batch_size: int = 16,
    channels: int = 8,
    glyph_count: int = 16,
    learning_rate: float = 0.015,
    accumulation: int = 1,
    clipping: float | None = 1.0,
    seed: int = 29,
    loss_card: str = "specificity",
):
    """Certify forward, ProcessGraph reverse VJP, removable loss card (default
    ``specificity_ce_margin``), and native LLVM Adam ``TrainingChip`` for the
    Conv2D + MaxPool + Self-Attention Transformer on ``learning_rack.carrier()``."""
    from learning_chips import (
        AdamCard,
        assemble_forward,
        assemble_nn_chip,
        compile_loss_card,
        invert_forward,
    )

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    net = ascii_transformer_network(batch_size=batch_size, channels=channels, glyph_count=glyph_count)
    cases = initial_transformer_examples(batch_size=batch_size, channels=channels, glyph_count=glyph_count, seed=seed)
    forward = assemble_forward(net, cases, directory)
    reverse = invert_forward(forward, directory)
    card = resolve_loss_card(loss_card)
    loss_cases = _onehot_loss_cases(
        ascii_conv_pool_transformer, cases, batch_size=batch_size, glyph_count=glyph_count, seed=seed,
    )
    loss_chip = compile_loss_card(card, loss_cases, directory)
    adam = AdamCard(learning_rate=learning_rate, accumulation=accumulation, clipping=clipping)
    return assemble_nn_chip(forward, reverse, loss_chip, adam, directory)


def burn_ascii_transformer_chip(
    directory: str | Path,
    *,
    nodus_root: str | Path,
    turing_root: str | Path = _TURING,
    batch_size: int = 16,
    channels: int = 8,
    glyph_count: int = 16,
    learning_rate: float = 0.015,
    accumulation: int = 1,
    clipping: float | None = 1.0,
    seed: int = 29,
    loss_card: str = "specificity",
) -> dict:
    """Burn the Conv2D + MaxPool + Transformer chip onto ``learning_rack.carrier()`` as a Nodus ``machine-table.v1``."""
    from learning_chips import AdamCard, assemble_forward, compile_loss_card, invert_forward
    from learning_rack import burn_nn_chip

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    net = ascii_transformer_network(batch_size=batch_size, channels=channels, glyph_count=glyph_count)
    cases = initial_transformer_examples(batch_size=batch_size, channels=channels, glyph_count=glyph_count, seed=seed)
    forward = assemble_forward(net, cases, directory)
    reverse = invert_forward(forward, directory)
    card = resolve_loss_card(loss_card)
    loss_cases = _onehot_loss_cases(
        ascii_conv_pool_transformer, cases, batch_size=batch_size, glyph_count=glyph_count, seed=seed,
    )
    loss_chip = compile_loss_card(card, loss_cases, directory)
    return burn_nn_chip(
        forward, reverse, loss_chip,
        AdamCard(learning_rate=learning_rate, accumulation=accumulation, clipping=clipping),
        directory, nodus_root=nodus_root, turing_root=turing_root,
    )


def burn_ascii_nn_chip(
    directory: str | Path,
    *,
    nodus_root: str | Path,
    turing_root: str | Path = _TURING,
    batch_size: int = 16,
    pixels: int = 40,
    glyph_count: int = 15,
    learning_rate: float = 0.04,
    accumulation: int = 1,
    clipping: float | None = 1.0,
    weights: np.ndarray | None = None,
    bias: np.ndarray | None = None,
    seed: int = 29,
) -> dict:
    """Burn the seated ASCII network onto ``learning_rack.carrier()`` as a Nodus ``machine-table.v1``."""
    from learning_chips import AdamCard, MSE, _eager, assemble_forward, compile_loss_card, invert_forward
    from learning_rack import burn_nn_chip

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    net = ascii_network(batch_size=batch_size, pixels=pixels, glyph_count=glyph_count)
    cases = initial_examples(
        batch_size=batch_size, pixels=pixels, glyph_count=glyph_count,
        seed=seed, weights=weights, bias=bias,
    )
    forward = assemble_forward(net, cases, directory)
    reverse = invert_forward(forward, directory)
    rng = np.random.default_rng(int(seed) + 1)
    loss_chip = compile_loss_card(
        MSE,
        ({"prediction": _eager(ascii_glyph_scores, case), "target": rng.uniform(0.0, 1.0, (int(batch_size), int(glyph_count)))}
         for case in cases),
        directory,
    )
    return burn_nn_chip(
        forward, reverse, loss_chip,
        AdamCard(learning_rate=learning_rate, accumulation=accumulation, clipping=clipping),
        directory, nodus_root=nodus_root, turing_root=turing_root,
    )


# ---------------------------------------------------------------------
#  TEXT-OUTPUT SHADER (UTF-8 LINES + ORIGINAL stream_atlas.frag OPENGL)
# ---------------------------------------------------------------------
def glyph_ids_to_text_lines(glyph_ids: np.ndarray, ramp: str, rows: int, cols: int) -> list[str]:
    """Decode ``[rows * cols]`` glyph indices into UTF-8 text lines."""
    ids = np.asarray(glyph_ids, dtype=np.int64).ravel()
    if len(ids) != rows * cols:
        raise ValueError(f"expected {rows * cols} glyph IDs, got {len(ids)}")
    chars = "".join(ramp[int(i) % len(ramp)] for i in ids)
    return [chars[r * cols:(r + 1) * cols] for r in range(rows)]


def render_glyphs_via_stream_atlas_shader(
    glyph_ids_rgb: np.ndarray,
    atlas: np.ndarray,
    *,
    rows: int,
    cols: int,
    cell_w: int = 5,
    cell_h: int = 8,
) -> np.ndarray:
    """Execute Turing's exact original ``stream.vert`` + ``stream_atlas.frag`` on OpenGL 4.3."""
    from OpenGL import GL
    from src.common.tensors.accelerator_backends.gl_context import require_gl_context

    require_gl_context()
    vert_src = STREAM_VERT_PATH.read_text(encoding="utf-8")
    frag_src = STREAM_ATLAS_FRAG_PATH.read_text(encoding="utf-8")

    def _compile(stage, src):
        sh = GL.glCreateShader(stage)
        GL.glShaderSource(sh, src)
        GL.glCompileShader(sh)
        if not GL.glGetShaderiv(sh, GL.GL_COMPILE_STATUS):
            raise RuntimeError(GL.glGetShaderInfoLog(sh).decode())
        return sh

    vs = _compile(GL.GL_VERTEX_SHADER, vert_src)
    fs = _compile(GL.GL_FRAGMENT_SHADER, frag_src)
    prog = GL.glCreateProgram()
    GL.glAttachShader(prog, vs)
    GL.glAttachShader(prog, fs)
    GL.glLinkProgram(prog)
    if not GL.glGetProgramiv(prog, GL.GL_LINK_STATUS):
        raise RuntimeError(GL.glGetProgramInfoLog(prog).decode())
    GL.glDeleteShader(vs)
    GL.glDeleteShader(fs)

    out_w, out_h = int(cols * cell_w), int(rows * cell_h)
    ids = np.ascontiguousarray(glyph_ids_rgb, dtype=np.uint32).reshape(rows, cols * 3)
    atlas_2d = np.ascontiguousarray(atlas.reshape(len(atlas), cell_w * cell_h), dtype=np.uint8)

    fbo = int(GL.glGenFramebuffers(1))
    vao = int(GL.glGenVertexArrays(1))
    color_tex, idx_tex, atlas_tex = [int(t) for t in GL.glGenTextures(3)]
    try:
        GL.glBindTexture(GL.GL_TEXTURE_2D, color_tex)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA8, out_w, out_h, 0, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, None)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_NEAREST)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_NEAREST)

        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, fbo)
        GL.glFramebufferTexture2D(GL.GL_FRAMEBUFFER, GL.GL_COLOR_ATTACHMENT0, GL.GL_TEXTURE_2D, color_tex, 0)

        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
        GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glBindTexture(GL.GL_TEXTURE_2D, idx_tex)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_R32UI, cols * 3, rows, 0, GL.GL_RED_INTEGER, GL.GL_UNSIGNED_INT, ids)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_NEAREST)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_NEAREST)

        GL.glActiveTexture(GL.GL_TEXTURE1)
        GL.glBindTexture(GL.GL_TEXTURE_2D, atlas_tex)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_R8, cell_w * cell_h, len(atlas), 0, GL.GL_RED, GL.GL_UNSIGNED_BYTE, atlas_2d)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_NEAREST)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_NEAREST)

        GL.glViewport(0, 0, out_w, out_h)
        GL.glUseProgram(prog)
        GL.glUniform1i(GL.glGetUniformLocation(prog, "glyphIndices"), 0)
        GL.glUniform1i(GL.glGetUniformLocation(prog, "atlas"), 1)
        GL.glUniform2i(GL.glGetUniformLocation(prog, "cell"), int(cell_w), int(cell_h))
        GL.glBindVertexArray(vao)
        GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        GL.glFinish()

        raw = GL.glReadPixels(0, 0, out_w, out_h, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE)
        rgba = np.frombuffer(raw, dtype=np.uint8).reshape(out_h, out_w, 4).copy()
        return rgba[:, :, :3]
    finally:
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, 0)
        GL.glDeleteFramebuffers(1, (c.c_uint * 1)(fbo))
        GL.glDeleteVertexArrays(1, (c.c_uint * 1)(vao))
        GL.glDeleteTextures(3, (c.c_uint * 3)(color_tex, idx_tex, atlas_tex))
        GL.glDeleteProgram(prog)
