"""Batched Geometry Filter chip for local emissive sphere intersections."""

from hot_light_rows import write_row_request


SOURCE = '''
def emissive_importance_row(delta_x, delta_y, delta_z, light_radius, viewer_radius):
    radius = light_radius + viewer_radius
    return radius * radius - (delta_x * delta_x + delta_y * delta_y + delta_z * delta_z)
'''
INPUTS = ("delta_x", "delta_y", "delta_z", "light_radius", "viewer_radius")
OUTPUT = "overlap_margin_m2"


def row_request(output_dir, *, batch, turing_root=None):
    """One tensor row evaluates a lane per registered emitter using world metres."""
    return write_row_request("emissive_importance_row", SOURCE, INPUTS, (OUTPUT,), batch,
                             output_dir, turing_root=turing_root)
