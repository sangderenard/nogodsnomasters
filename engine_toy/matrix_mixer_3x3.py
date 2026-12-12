"""The triple oscillator's 3 x 3 matrix chip (matrix_mixer.matrix)."""
from matrix_mixer import matrix

ROWS, COLS = 3, 3
stage_laws, PARAMS = matrix(ROWS, COLS)
