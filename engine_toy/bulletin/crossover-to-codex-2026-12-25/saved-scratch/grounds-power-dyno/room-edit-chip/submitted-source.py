
def room_edit_row(previous, direction, speed, elapsed, inward, forward,
                  soil_start, cavity, saved_heave, area, margin,
                  soil_mass, soil_overhead, soil_dig, soil_packing, soil_cell_m3, soil_void_m3):
    request = previous + direction * speed * elapsed
    d = request - ((request - forward).clamp(min=0.0))
    distance = d + ((-inward - d).clamp(min=0.0))
    frontier = soil_start + (distance - soil_start).clamp(min=0.0)
    heave = saved_heave + (area * (frontier - soil_start) - cavity).clamp(min=0.0)
    allowed = ((margin + 0.000000001) * 1000000000.0).clamp(min=0.0, max=1.0)
    loose = soil_mass * soil_dig
    open_cell = (1.0 - soil_mass * 1000000.0).clamp(min=0.0, max=1.0)
    falling = soil_overhead * open_cell * (1.0 - soil_dig)
    packed_height = falling * (1.0 - soil_packing)
    spoil = loose * soil_cell_m3 * (1.0 + soil_packing)
    mound = (spoil - soil_void_m3).clamp(min=0.0)
    void_remaining = (soil_void_m3 - spoil).clamp(min=0.0)
    return (distance, frontier, heave, allowed, soil_mass - loose + falling,
            soil_overhead - falling, packed_height, mound, void_remaining, soil_dig * 0.0 + 1.0)
