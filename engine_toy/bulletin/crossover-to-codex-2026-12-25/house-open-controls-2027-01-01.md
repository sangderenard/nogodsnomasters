# Open House controls by machine

January 1, 2027 · House V Dyno Link

See the [live test results](house-v-retrofit-2027-01-01.md) and [assembly inspection](house-inspection-2027-01-01.md). Each row below corresponds to a fitted control location in the saved House. A dash means no matching contact or route was found.

Of the 280 rotary controls, 89 have keyed photographs. This list covers the other 191 and all 44 linear faders. The desk accepts signed turns or drags on 18 of those 235 inputs. Another 217 lack a desk route. The 19 controls with no base image overlap those groups. The 1,831 patch connectors are counted separately.

The three Light source encoders and the four map encoders accepted signed turns in V. Check their effects on the receiving display and source mix before closing them. An endless encoder has no fixed shaft reading to photograph. Keep the 40 synth sliders and four dimmer faders on their measured travel.

| Installed location | Rotary | Linear | No base image | No desk route |
|---|---:|---:|---:|---:|
| `clinical_lab/compute_rack/light-panel` | 3 | 0 | 0 | 0 |
| `clinical_lab/resident_rack/geometry_filter` | 1 | 0 | 0 | 1 |
| `clinical_lab/resident_rack/server` | 4 | 0 | 0 | 0 |
| `dark_studio/laboratory_bench/pot_cyan` | 1 | 0 | 1 | 1 |
| `dark_studio/laboratory_bench/pot_green` | 1 | 0 | 1 | 1 |
| `dark_studio/laboratory_bench/pot_red` | 1 | 0 | 1 | 1 |
| `dark_studio/laboratory_bench/programmer` | 3 | 0 | 3 | 3 |
| `dark_studio/optics_rack/optics_sync` | 10 | 0 | 10 | 10 |
| `dark_studio/optics_rack/volumetric_grid` | 3 | 0 | 0 | 3 |
| `divider_dimmer_bright` | 1 | 0 | 0 | 1 |
| `divider_dimmer_dark` | 1 | 0 | 0 | 1 |
| `equipment/contents/synth_rack/arp` | 8 | 0 | 0 | 8 |
| `equipment/contents/synth_rack/band_combine` | 2 | 10 | 0 | 12 |
| `equipment/contents/synth_rack/band_split` | 2 | 10 | 0 | 12 |
| `equipment/contents/synth_rack/beats` | 21 | 0 | 0 | 21 |
| `equipment/contents/synth_rack/clock` | 6 | 0 | 0 | 6 |
| `equipment/contents/synth_rack/fft_combine` | 3 | 10 | 0 | 13 |
| `equipment/contents/synth_rack/fft_split` | 4 | 10 | 0 | 14 |
| `equipment/contents/synth_rack/matrix/matrix` | 20 | 0 | 0 | 20 |
| `equipment/contents/synth_rack/midi` | 4 | 0 | 0 | 4 |
| `equipment/contents/synth_rack/sequencer` | 27 | 0 | 0 | 27 |
| `equipment/contents/synth_rack/triple_osc/matrix` | 12 | 0 | 0 | 12 |
| `equipment/contents/synth_rack/triple_osc/osc_1` | 5 | 0 | 0 | 5 |
| `equipment/contents/synth_rack/triple_osc/osc_2` | 5 | 0 | 0 | 5 |
| `equipment/contents/synth_rack/triple_osc/osc_3` | 5 | 0 | 0 | 5 |
| `equipment/rack_task_fixture/head` | 1 | 0 | 1 | 1 |
| `generator/contents/transfer` | 1 | 0 | 1 | 1 |
| `lab_fabricator_rack/fabricator_rack/assembler` | 2 | 0 | 0 | 2 |
| `lab_fabricator_rack/fabricator_rack/coil_winder` | 1 | 0 | 0 | 1 |
| `lab_fabricator_rack/fabricator_rack/etcher` | 2 | 0 | 0 | 2 |
| `lab_fabricator_rack/fabricator_rack/fume` | 1 | 0 | 0 | 1 |
| `lab_fabricator_rack/fabricator_rack/fume_ducting` | 1 | 0 | 0 | 1 |
| `lab_fabricator_rack/fabricator_rack/printer_exhaust` | 1 | 0 | 0 | 1 |
| `lab_fabricator_rack/fabricator_rack/programmer` | 2 | 0 | 0 | 2 |
| `lab_fabricator_rack/fabricator_rack/winder` | 1 | 0 | 0 | 1 |
| `photo_studio/background` | 2 | 0 | 0 | 1 |
| `photo_studio/ceiling_fixture/head` | 1 | 0 | 1 | 0 |
| `photo_studio/fill_head` | 1 | 0 | 0 | 0 |
| `photo_studio/key_left` | 2 | 0 | 0 | 1 |
| `photo_studio/key_right` | 2 | 0 | 0 | 1 |
| `photo_studio/kicker_left/head` | 1 | 0 | 0 | 0 |
| `photo_studio/kicker_right/head` | 1 | 0 | 0 | 0 |
| `photo_studio/photo_rack/dimmer` | 4 | 4 | 0 | 5 |
| `photo_studio/photo_rack/photo_sync` | 10 | 0 | 0 | 10 |
| `photo_studio/underlight/head` | 1 | 0 | 0 | 0 |

## Individual checks

### `clinical_lab/compute_rack/light-panel`

Select, adjust and falloff are continuous source encoders. Verify source identity, selected group and emitted result. The eight chamber servos belong to a different control bank.

[Source](../../light_controls.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `light-panel.source_adjust` | source_adjust | signed | base only |
| `light-panel.source_falloff` | source_falloff | signed | base only |
| `light-panel.source_select` | source_select | signed | base only |

### `clinical_lab/resident_rack/geometry_filter`

GROUP SCROLL is the encoder for the triangle-group list. Follow the selected group and scroll window through the filter. MESH QUALITY and the camera visibility selector are different controls. No desk consumer for this encoder was found.

[Source](../../house_resident.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `geometry-filter.knob_group_scroll` | group_scroll | — | base only |

### `clinical_lab/resident_rack/server`

Floor, follow, zoom and seek are continuous map encoders. They already have signed desk routes. Check the map display and selected item after motion. A fixed stop scale would misstate the hardware.

[Source](../../house_resident.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `house-map-server.floor` | floor | signed | base only |
| `house-map-server.follow` | follow | signed | base only |
| `house-map-server.seek` | seek | signed | base only |
| `house-map-server.zoom` | zoom | signed | base only |

### `dark_studio/laboratory_bench/pot_cyan`

Trace the cyan potentiometer through its own bench cable to the matching laser driver. Read back the wiper and actual output under switched power. Each pot uses the same local field name.

[Source](../../dark_studio_bench.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `light_table.pot.knob` | — | — | none |

### `dark_studio/laboratory_bench/pot_green`

Trace the green potentiometer through its own bench cable to the matching laser driver. Read back the wiper and actual output under switched power. Each pot uses the same local field name.

[Source](../../dark_studio_bench.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `light_table.pot.knob` | — | — | none |

### `dark_studio/laboratory_bench/pot_red`

Trace the red potentiometer through its own bench cable to the matching laser driver. Read back the wiper and actual output under switched power. Each pot uses the same local field name.

[Source](../../dark_studio_bench.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `light_table.pot.knob` | — | — | none |

### `dark_studio/laboratory_bench/programmer`

Yaw and pitch rotate a gimbal. Height translates a post. Confirm which stages are physically connected on this laser bench before commanding any axis. Laser programming alone does not establish those three pose routes.

[Source](../../light_table_scene.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `light_table.programmer.knob_gimbal_pitch` | — | — | none |
| `light_table.programmer.knob_gimbal_yaw` | — | — | none |
| `light_table.programmer.knob_post_height` | — | — | none |

### `dark_studio/optics_rack/optics_sync`

Five physical outputs each have a delay and flash-count knob. Verify per-output timing and pre-flash count through the wired jacks and receivers on this distributor. The two racks share local names.

[Source](../../flash_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `sync-distributor-rack.out_1_delay_ms` | — | — | none |
| `sync-distributor-rack.out_1_flashes` | — | — | none |
| `sync-distributor-rack.out_2_delay_ms` | — | — | none |
| `sync-distributor-rack.out_2_flashes` | — | — | none |
| `sync-distributor-rack.out_3_delay_ms` | — | — | none |
| `sync-distributor-rack.out_3_flashes` | — | — | none |
| `sync-distributor-rack.out_4_delay_ms` | — | — | none |
| `sync-distributor-rack.out_4_flashes` | — | — | none |
| `sync-distributor-rack.out_5_delay_ms` | — | — | none |
| `sync-distributor-rack.out_5_flashes` | — | — | none |

### `dark_studio/optics_rack/volumetric_grid`

The card declares haze_sigma, scatter_albedo and phase_g. Install the adaptive-grid program and verify the resulting volume under illumination before treating those inputs as live.

[Source](../../dark_studio_bench.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `adaptive-volumetric-light.knob_albedo` | scatter_albedo | — | base only |
| `adaptive-volumetric-light.knob_haze` | haze_sigma | — | base only |
| `adaptive-volumetric-light.knob_phase_g` | phase_g | — | base only |

### `divider_dimmer_bright`

The bright plate drives the shared divider. Retain the curtain dial’s absolute setting and the two tracks. Work it from this side and compare both plates and the folded geometry. Do not give either plate a private counter.

[Source](../../studio_arch.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `divider-dimmer-bright.knob` | — | — | base only |

### `divider_dimmer_dark`

The dark plate drives the shared divider. Retain the curtain dial’s absolute setting and the two tracks. Work it from this side and compare both plates and the folded geometry. Do not give either plate a private counter.

[Source](../../studio_arch.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `divider-dimmer-dark.knob` | — | — | base only |

### `equipment/contents/synth_rack/arp`

arp_law separates arpeggio from voice. Check the root, scale, pattern and octave stops against the clocked note order. The saved face names law columns but has no placed PCB contact for these dials.

[Source](../../arp_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `arpeggiator.knob_accent` | — | — | base only |
| `arpeggiator.knob_base_octave` | — | — | base only |
| `arpeggiator.knob_div` | — | — | base only |
| `arpeggiator.knob_legato` | — | — | base only |
| `arpeggiator.knob_octaves` | — | — | base only |
| `arpeggiator.knob_pattern` | — | — | base only |
| `arpeggiator.knob_root` | — | — | base only |
| `arpeggiator.knob_scale` | — | — | base only |

### `equipment/contents/synth_rack/band_combine`

band_rows.sum combines band inputs. Check phase reversal and output level independently. The saved face names law columns but has no placed PCB contact for these dials.

[Source](../../synth_rack_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `band-combine.fader_band_1` | — | — | base only |
| `band-combine.fader_band_10` | — | — | base only |
| `band-combine.fader_band_2` | — | — | base only |
| `band-combine.fader_band_3` | — | — | base only |
| `band-combine.fader_band_4` | — | — | base only |
| `band-combine.fader_band_5` | — | — | base only |
| `band-combine.fader_band_6` | — | — | base only |
| `band-combine.fader_band_7` | — | — | base only |
| `band-combine.fader_band_8` | — | — | base only |
| `band-combine.fader_band_9` | — | — | base only |
| `band-combine.knob_level` | — | — | base only |
| `band-combine.knob_phase` | — | — | base only |

### `equipment/contents/synth_rack/band_split`

band_rows.crossover takes input level and slope. Check the split outputs with a real input and retain individual band faders. The saved face names law columns but has no placed PCB contact for these dials.

[Source](../../synth_rack_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `band-split.fader_band_1` | — | — | base only |
| `band-split.fader_band_10` | — | — | base only |
| `band-split.fader_band_2` | — | — | base only |
| `band-split.fader_band_3` | — | — | base only |
| `band-split.fader_band_4` | — | — | base only |
| `band-split.fader_band_5` | — | — | base only |
| `band-split.fader_band_6` | — | — | base only |
| `band-split.fader_band_7` | — | — | base only |
| `band-split.fader_band_8` | — | — | base only |
| `band-split.fader_band_9` | — | — | base only |
| `band-split.knob_input_level` | — | — | base only |
| `band-split.knob_slope` | — | — | base only |

### `equipment/contents/synth_rack/beats`

beat_law uses pattern and triggers. Check the pattern grid separately from its five rotary controls, including grace and echo probabilities. The saved face names law columns but has no placed PCB contact for these dials. Each of the eight tracks also has a LEVEL and PROB mini knob.

[Source](../../beat_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `beat-pattern.knob_div` | — | — | base only |
| `beat-pattern.knob_echo_decay` | — | — | base only |
| `beat-pattern.knob_length` | — | — | base only |
| `beat-pattern.knob_p_echo` | — | — | base only |
| `beat-pattern.knob_p_grace` | — | — | base only |
| `beat-pattern.track_1_level` | — | — | base only |
| `beat-pattern.track_1_prob` | — | — | base only |
| `beat-pattern.track_2_level` | — | — | base only |
| `beat-pattern.track_2_prob` | — | — | base only |
| `beat-pattern.track_3_level` | — | — | base only |
| `beat-pattern.track_3_prob` | — | — | base only |
| `beat-pattern.track_4_level` | — | — | base only |
| `beat-pattern.track_4_prob` | — | — | base only |
| `beat-pattern.track_5_level` | — | — | base only |
| `beat-pattern.track_5_prob` | — | — | base only |
| `beat-pattern.track_6_level` | — | — | base only |
| `beat-pattern.track_6_prob` | — | — | base only |
| `beat-pattern.track_7_level` | — | — | base only |
| `beat-pattern.track_7_prob` | — | — | base only |
| `beat-pattern.track_8_level` | — | — | base only |
| `beat-pattern.track_8_prob` | — | — | base only |

### `equipment/contents/synth_rack/clock`

clock_law.clock carries tempo, meter, swing and the pocket and rubato controls. Confirm phase continuity and RESET versus RUN. The saved face names law columns but has no placed PCB contact for these dials.

[Source](../../clock_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `master-clock.knob_meter` | — | — | base only |
| `master-clock.knob_pocket` | — | — | base only |
| `master-clock.knob_rubato_amount` | — | — | base only |
| `master-clock.knob_rubato_shape` | — | — | base only |
| `master-clock.knob_swing` | — | — | base only |
| `master-clock.knob_tempo_bpm` | — | — | base only |

### `equipment/contents/synth_rack/fft_combine`

The frame stages analyse, sum and resynthesise. Check FFT size and window agreement with the inputs before trimming the level. The saved face names law columns but has no placed PCB contact for these dials.

[Source](../../synth_rack_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `fft-combine.fader_band_1` | — | — | base only |
| `fft-combine.fader_band_10` | — | — | base only |
| `fft-combine.fader_band_2` | — | — | base only |
| `fft-combine.fader_band_3` | — | — | base only |
| `fft-combine.fader_band_4` | — | — | base only |
| `fft-combine.fader_band_5` | — | — | base only |
| `fft-combine.fader_band_6` | — | — | base only |
| `fft-combine.fader_band_7` | — | — | base only |
| `fft-combine.fader_band_8` | — | — | base only |
| `fft-combine.fader_band_9` | — | — | base only |
| `fft-combine.knob_fft_size` | — | — | base only |
| `fft-combine.knob_level` | — | — | base only |
| `fft-combine.knob_window` | — | — | base only |

### `equipment/contents/synth_rack/fft_split`

The frame stages analyse, mask and resynthesise. Check mode, FFT length, window and overlap on frame boundaries. The saved face names law columns but has no placed PCB contact for these dials.

[Source](../../synth_rack_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `fft-split.fader_band_1` | — | — | base only |
| `fft-split.fader_band_10` | — | — | base only |
| `fft-split.fader_band_2` | — | — | base only |
| `fft-split.fader_band_3` | — | — | base only |
| `fft-split.fader_band_4` | — | — | base only |
| `fft-split.fader_band_5` | — | — | base only |
| `fft-split.fader_band_6` | — | — | base only |
| `fft-split.fader_band_7` | — | — | base only |
| `fft-split.fader_band_8` | — | — | base only |
| `fft-split.fader_band_9` | — | — | base only |
| `fft-split.knob_fft_size` | — | — | base only |
| `fft-split.knob_mode` | — | — | base only |
| `fft-split.knob_overlap` | — | — | base only |
| `fft-split.knob_window` | — | — | base only |

### `equipment/contents/synth_rack/matrix/matrix`

This is the 4 by 4 mixer. Verify each of its sixteen crosspoints and four output masters against the corresponding output. The saved face names law columns but has no placed PCB contact for these dials.

[Source](../../synth_rack_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `matrix-cell.knob_gain_1_1` | — | — | base only |
| `matrix-cell.knob_gain_1_2` | — | — | base only |
| `matrix-cell.knob_gain_1_3` | — | — | base only |
| `matrix-cell.knob_gain_1_4` | — | — | base only |
| `matrix-cell.knob_gain_2_1` | — | — | base only |
| `matrix-cell.knob_gain_2_2` | — | — | base only |
| `matrix-cell.knob_gain_2_3` | — | — | base only |
| `matrix-cell.knob_gain_2_4` | — | — | base only |
| `matrix-cell.knob_gain_3_1` | — | — | base only |
| `matrix-cell.knob_gain_3_2` | — | — | base only |
| `matrix-cell.knob_gain_3_3` | — | — | base only |
| `matrix-cell.knob_gain_3_4` | — | — | base only |
| `matrix-cell.knob_gain_4_1` | — | — | base only |
| `matrix-cell.knob_gain_4_2` | — | — | base only |
| `matrix-cell.knob_gain_4_3` | — | — | base only |
| `matrix-cell.knob_gain_4_4` | — | — | base only |
| `matrix-cell.knob_level_1` | — | — | base only |
| `matrix-cell.knob_level_2` | — | — | base only |
| `matrix-cell.knob_level_3` | — | — | base only |
| `matrix-cell.knob_level_4` | — | — | base only |

### `equipment/contents/synth_rack/midi`

midi_law.outputs needs a real incoming channel. Check channel, controller selection, pitch-bend range and glide on that lane. The saved face names law columns but has no placed PCB contact for these dials.

[Source](../../midi_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `midi-interface.knob_bend_select` | — | — | base only |
| `midi-interface.knob_cc_select` | — | — | base only |
| `midi-interface.knob_channel` | — | — | base only |
| `midi-interface.knob_glide` | — | — | base only |

### `equipment/contents/synth_rack/sequencer`

sequencer_law has sequence and voice stages. Keep the sixteen step pitches on their own steps and preserve clock division, gate length and probability parameters. The saved face names law columns but has no placed PCB contact for these dials.

[Source](../../sequencer_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `step-sequencer.knob_base_octave` | — | — | base only |
| `step-sequencer.knob_div` | — | — | base only |
| `step-sequencer.knob_gate_length` | — | — | base only |
| `step-sequencer.knob_length` | — | — | base only |
| `step-sequencer.knob_octaves` | — | — | base only |
| `step-sequencer.knob_p_chromatic` | — | — | base only |
| `step-sequencer.knob_p_double_back` | — | — | base only |
| `step-sequencer.knob_p_modal` | — | — | base only |
| `step-sequencer.knob_p_subversion` | — | — | base only |
| `step-sequencer.knob_root` | — | — | base only |
| `step-sequencer.knob_scale` | — | — | base only |
| `step-sequencer.knob_step_10_pitch` | — | — | base only |
| `step-sequencer.knob_step_11_pitch` | — | — | base only |
| `step-sequencer.knob_step_12_pitch` | — | — | base only |
| `step-sequencer.knob_step_13_pitch` | — | — | base only |
| `step-sequencer.knob_step_14_pitch` | — | — | base only |
| `step-sequencer.knob_step_15_pitch` | — | — | base only |
| `step-sequencer.knob_step_16_pitch` | — | — | base only |
| `step-sequencer.knob_step_1_pitch` | — | — | base only |
| `step-sequencer.knob_step_2_pitch` | — | — | base only |
| `step-sequencer.knob_step_3_pitch` | — | — | base only |
| `step-sequencer.knob_step_4_pitch` | — | — | base only |
| `step-sequencer.knob_step_5_pitch` | — | — | base only |
| `step-sequencer.knob_step_6_pitch` | — | — | base only |
| `step-sequencer.knob_step_7_pitch` | — | — | base only |
| `step-sequencer.knob_step_8_pitch` | — | — | base only |
| `step-sequencer.knob_step_9_pitch` | — | — | base only |

### `equipment/contents/synth_rack/triple_osc/matrix`

This separate 3 by 3 mix cell needs its own nine crosspoints and three masters. Its field names overlap those of the larger mixer. The saved face names law columns but has no placed PCB contact for these dials.

[Source](../../synth_rack_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `matrix-cell.knob_gain_1_1` | — | — | base only |
| `matrix-cell.knob_gain_1_2` | — | — | base only |
| `matrix-cell.knob_gain_1_3` | — | — | base only |
| `matrix-cell.knob_gain_2_1` | — | — | base only |
| `matrix-cell.knob_gain_2_2` | — | — | base only |
| `matrix-cell.knob_gain_2_3` | — | — | base only |
| `matrix-cell.knob_gain_3_1` | — | — | base only |
| `matrix-cell.knob_gain_3_2` | — | — | base only |
| `matrix-cell.knob_gain_3_3` | — | — | base only |
| `matrix-cell.knob_level_1` | — | — | base only |
| `matrix-cell.knob_level_2` | — | — | base only |
| `matrix-cell.knob_level_3` | — | — | base only |

### `equipment/contents/synth_rack/triple_osc/osc_1`

Fit the existing tone cell for oscillator 1. Its coarse and fine shafts share osc_1_frequency and have distinct increments. Keep waveform, AM depth and FM deviation on this oscillator. The saved package has no tone generator entry.

[Source](../../tone_generator_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `tone-cell.knob_am_depth` | — | — | base only |
| `tone-cell.knob_coarse` | — | — | base only |
| `tone-cell.knob_fine` | — | — | base only |
| `tone-cell.knob_fm_deviation` | — | — | base only |
| `tone-cell.knob_wave` | — | — | base only |

### `equipment/contents/synth_rack/triple_osc/osc_2`

Fit the existing tone cell for oscillator 2. Its coarse and fine shafts share osc_2_frequency and have distinct increments. Keep waveform, AM depth and FM deviation on this oscillator. The saved package has no tone generator entry.

[Source](../../tone_generator_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `tone-cell.knob_am_depth` | — | — | base only |
| `tone-cell.knob_coarse` | — | — | base only |
| `tone-cell.knob_fine` | — | — | base only |
| `tone-cell.knob_fm_deviation` | — | — | base only |
| `tone-cell.knob_wave` | — | — | base only |

### `equipment/contents/synth_rack/triple_osc/osc_3`

Fit the existing tone cell for oscillator 3. Its coarse and fine shafts share osc_3_frequency and have distinct increments. Keep waveform, AM depth and FM deviation on this oscillator. The saved package has no tone generator entry.

[Source](../../tone_generator_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `tone-cell.knob_am_depth` | — | — | base only |
| `tone-cell.knob_coarse` | — | — | base only |
| `tone-cell.knob_fine` | — | — | base only |
| `tone-cell.knob_fm_deviation` | — | — | base only |
| `tone-cell.knob_wave` | — | — | base only |

### `equipment/rack_task_fixture/head`

Check this monolight’s power in stops against its own group and emission. There is no saved desk route for the rack task fixture.

[Source](../../flash_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `monolight-7.power` | — | — | none |

### `generator/contents/transfer`

Trace all four positions through the existing transfer switch and power chain. Confirm source exclusivity on the actual circuit before qualifying utility, generator, inverter or automatic mode.

[Source](../../power_room_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `transfer-switch.mode` | — | — | none |

### `lab_fabricator_rack/fabricator_rack/assembler`

The assembly passes the static inspection. SPEED is a server-supplied firmware input latched as speed_run. IRON belongs to CAM planning. The receive row unpacks the server packet before firmware, so writing the unpacked speed field from the desk can lose a turn. Test both settings on an actual placement and solder job.

[Source](../../assembler_job_io.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `assembler.knob_iron` | iron | — | base only |
| `assembler.knob_speed` | speed | — | base only |

### `lab_fabricator_rack/fabricator_rack/coil_winder`

The machine declares a 600 rpm limit. Check actual spindle speed and wire feed under RUN and STOP before using motor speed for the indicated value.

[Source](../../fabricator.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `coil_winder.knob_rpm` | — | — | base only |

### `lab_fabricator_rack/fabricator_rack/etcher`

TEMP reaches firmware.temp and sets the bath temperature. TIME is a separate face setting with no matching contact in this export. Verify actual dwell and bath response through an etch cycle.

[Source](../../fab_process.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `etcher.knob_temp` | temp | — | base only |
| `etcher.knob_time` | — | — | base only |

### `lab_fabricator_rack/fabricator_rack/fume`

Follow the extractor’s own SPEED setting to its blower and filter. Its motor is separate from both inline fans.

[Source](../../fab_support.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `fume-extractor.knob_speed` | — | — | base only |

### `lab_fabricator_rack/fabricator_rack/fume_ducting`

Trace the inline fan on the extractor collar through its own duct run. Check speed and flow independently even though both fans use the same local name.

[Source](../../duct_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `fume_fan_controller_knob` | — | — | base only |

### `lab_fabricator_rack/fabricator_rack/printer_exhaust`

Trace the inline fan on the filament printer collar through its own duct run. Check speed and flow independently even though both fans use the same local name.

[Source](../../duct_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `fume_fan_controller_knob` | — | — | base only |

### `lab_fabricator_rack/fabricator_rack/programmer`

The fitted PROGRAM contact does not bind TARGET or GANG. Preserve the row, table and canvas contract choices and the number of physical target sockets. Test with the populated and empty ZIF sites.

[Source](../../chip_programmer.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `chip-programmer.knob_gang` | — | — | base only |
| `chip-programmer.knob_target` | — | — | base only |

### `lab_fabricator_rack/fabricator_rack/winder`

STRIP belongs to the feed and cut mechanism. Verify the stripped length of the product under FEED and CUT. No placed controller pin was exported for this knob.

[Source](../../fabricator.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `winder.knob_strip` | — | — | base only |

### `photo_studio/background`

Check the background Fresnel’s mechanical focus travel and beam spread. Do not convert it to a brightness control or reuse camera focus. The saved face has no focus-drive return. Its separate DIMMER has a desk route. Verify filament output independently of focus.

[Source](../../hot_light_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `fresnel.dimmer` | — | signed | base only |
| `fresnel.focus_knob` | — | — | base only |

### `photo_studio/ceiling_fixture/head`

Check this monolight’s power in stops against its own group and emission. A desk route exists. Confirm the accepted level at the head and on the affected exposure.

[Source](../../flash_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `monolight-6.power` | — | signed | none |

### `photo_studio/fill_head`

Check this monolight’s power in stops against its own group and emission. A desk route exists. Confirm the accepted level at the head and on the affected exposure.

[Source](../../flash_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `monolight-8.power` | — | signed | base only |

### `photo_studio/key_left`

Check the key_left Fresnel’s mechanical focus travel and beam spread. Do not convert it to a brightness control or reuse camera focus. The saved face has no focus-drive return. Its separate DIMMER has a desk route. Verify filament output independently of focus.

[Source](../../hot_light_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `fresnel.dimmer` | — | signed | base only |
| `fresnel.focus_knob` | — | — | base only |

### `photo_studio/key_right`

Check the key_right Fresnel’s mechanical focus travel and beam spread. Do not convert it to a brightness control or reuse camera focus. The saved face has no focus-drive return. Its separate DIMMER has a desk route. Verify filament output independently of focus.

[Source](../../hot_light_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `fresnel.dimmer` | — | signed | base only |
| `fresnel.focus_knob` | — | — | base only |

### `photo_studio/kicker_left/head`

Check this monolight’s power in stops against its own group and emission. A desk route exists. Confirm the accepted level at the head and on the affected exposure.

[Source](../../flash_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `monolight-2.power` | — | signed | base only |

### `photo_studio/kicker_right/head`

Check this monolight’s power in stops against its own group and emission. A desk route exists. Confirm the accepted level at the head and on the affected exposure.

[Source](../../flash_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `monolight-3.power` | — | signed | base only |

### `photo_studio/photo_rack/dimmer`

All four MODE dials have dimmer PCB pins. Check OFF, DIM and SWITCH through the four RMS outlets and hot_light_rows.dimmer_row including breaker behavior. The Studio level faders already have a different route.

[Source](../../pcb_studio.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `dimmer-pack.fader_ch_1` | ch_1_level | signed | base only |
| `dimmer-pack.fader_ch_2` | ch_2_level | signed | base only |
| `dimmer-pack.fader_ch_3` | ch_3_level | signed | base only |
| `dimmer-pack.fader_ch_4` | ch_4_level | — | base only |
| `dimmer-pack.knob_ch_1_mode` | ch_1_mode | — | base only |
| `dimmer-pack.knob_ch_2_mode` | ch_2_mode | — | base only |
| `dimmer-pack.knob_ch_3_mode` | ch_3_mode | — | base only |
| `dimmer-pack.knob_ch_4_mode` | ch_4_mode | — | base only |

### `photo_studio/photo_rack/photo_sync`

Five physical outputs each have a delay and flash-count knob. Verify per-output timing and pre-flash count through the wired jacks and receivers on this distributor. The two racks share local names.

[Source](../../flash_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `sync-distributor-rack.out_1_delay_ms` | — | — | base only |
| `sync-distributor-rack.out_1_flashes` | — | — | base only |
| `sync-distributor-rack.out_2_delay_ms` | — | — | base only |
| `sync-distributor-rack.out_2_flashes` | — | — | base only |
| `sync-distributor-rack.out_3_delay_ms` | — | — | base only |
| `sync-distributor-rack.out_3_flashes` | — | — | base only |
| `sync-distributor-rack.out_4_delay_ms` | — | — | base only |
| `sync-distributor-rack.out_4_flashes` | — | — | base only |
| `sync-distributor-rack.out_5_delay_ms` | — | — | base only |
| `sync-distributor-rack.out_5_flashes` | — | — | base only |

### `photo_studio/underlight/head`

Check this monolight’s power in stops against its own group and emission. A desk route exists. Confirm the accepted level at the head and on the affected exposure.

[Source](../../flash_parts.py)

| Control | Contact | Desk | Image |
|---|---|---|---|
| `monolight-10.power` | — | signed | base only |
