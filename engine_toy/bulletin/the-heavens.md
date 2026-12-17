THE HEAVENS: THE MAP'S SKY AS A MACHINE
Pinned 2026-12-17. Status: steps 1 to 5 built (the vane, the ephemeris, the atmosphere, the clouds, the night, 2026-12-17); 6 planned.

WHAT IT IS

One machine owns the sky over the map: where the sun, the moon and the
satellites are, what colour the sky is in every direction, which clouds
are passing and how dense and what colour they are, and how much sunlight
reaches the ground. Everything outdoors takes its light and its
directions from it, and nothing else computes any of it.

Today there is no sky. The renderer clears to a flat dark blue
(glClearColor .035 .075 .12), the sun is a fixed direction in the house
document (outdoor_sun), and the shell's step_weather combines the four
roof weather cards' preset angles into the first light's direction and
intensity and the solar array's fraction. That shell code goes away.

WHERE IT STANDS ON THE MAP

The heavens is a rack in the roof weather station, beside the four card
bays it already reads, with the weather vane on the station's landing.
It is a machine like any other: boards on a canvas, signals on wires.

ITS BOARDS (each a SymPy law, compiled by Turing into a Nodus law row,
the way the timing card law is; no hand-written physics)

1. Ephemeris board. In: latitude, longitude, property heading (from the
   vane), the day of year (season card), the time of day (the house
   clock's game time). Out: the sun's and the moon's direction in the
   house frame, the moon's phase, and the satellites' look angles (their
   geostationary slots). The sun from the NOAA solar position equations
   (declination, equation of time, hour angle); the moon from a
   low-precision lunar ephemeris; both turned from compass bearings into
   the house frame by the heading.

2. Atmosphere board. A planet under a spherical atmosphere: Earth radius
   6360 km, top of atmosphere 6420 km. Rayleigh scattering (sea-level
   coefficients 5.8, 13.5 and 33.1 per 10^6 m for red, green and blue,
   scale height 8 km), Mie scattering from aerosols (scale height 1.2 km,
   Henyey-Greenstein phase, g about 0.76), and ozone absorption, single
   scattering along each view ray with the sun's transmittance along each
   light ray. Out: the sky's radiance over the whole dome as a texture
   (an equirectangular HDR map), the sun disc's colour and the direct
   irradiance reaching the ground (reddened at sunrise and sunset by the
   long path), and the diffuse sky irradiance. Below the horizon the
   planet: the ground's albedo lit by the same sun.

3. Cloud board. A cloud layer at a set altitude: a density field
   (noise octaves) carried across the sky by the wind, its coverage and
   rain from the cloud card, so different clouds pass with different
   densities. Each cloud's colour is the sun's transmitted colour through
   it and the sky's light under it: bright white tops, grey dense
   bellies, orange and pink at sunset, dark under rain. Out: the cloud
   layer composited into the sky texture, the beam's attenuation when a
   cloud crosses the sun (so shadows and the solar array dim as it
   passes), and the wind (direction and speed) for the vane's arrow.

4. Night: the moon lit by the sun at its phase, and the stars, a fixed
   star field rotated by sidereal time for the latitude.

ITS WIRES

  In:   the vane's settings (heading, latitude, longitude) as orders from
        the vane's page; the four weather cards (cloud and rain, sun, season
        as the date, moon); the house clock's game time.
  Out:  the sky texture to the Phong board (drawn behind everything, and
        the environment the renderer lights the outdoors with); the sun's
        direction, colour and irradiance to the lights; the direct and
        diffuse irradiance to the house power machine's solar array, in
        place of the sunlight fraction the shell sends today; the wind to
        the vane; the satellites' look angles to the woodshop dishes.

  The sky texture rides an On-Change wire: the atmosphere board runs when
  the sun has moved or the clouds have changed, a few times a second at
  most, not every frame. The cloud board's drift is slow; its own timing
  card sets how often.

LOCAL WEATHER SYNC (an option on the vane's page, off by default)

  The vane's page takes a postal code (a US ZIP or any other) and a sync
  switch. With sync on, the property's latitude and longitude come from the
  postal code, and the real local weather drives the cloud and rain cards
  in place of their presets: cloud cover, rain rate, wind direction and
  speed, temperature, and visibility (the aerosol amount for the Mie term).

  Source: Open-Meteo. It is free, needs no key, covers the whole world, and
  its geocoding search accepts postal codes; its forecast endpoint gives
  current cloud cover (low, mid and high layers separately, which the cloud
  board can use as three layers), precipitation, wind and visibility. In
  the US, the National Weather Service (api.weather.gov) is the
  authoritative alternative, by latitude and longitude, US only.

  How it gets in: a Weather Sync card in the heavens rack sends its request
  out on a wire to the woodshop's internet satellite, the house's one bridge
  to the real internet (the shell's system-call side), and takes the reply
  back on a wire a few minutes later. It asks at most every 15 minutes. Until
  a reply arrives, and whenever the link is down, the cards keep their last
  values. Only the postal code and the derived latitude and longitude ever
  leave the house, and only while the switch is on.

WHAT IT REPLACES

  Scene::step_weather (the shell's combination of the four cards), the
  fixed outdoor_sun, the renderer's flat clear colour, and the shell's
  sunlight-fraction order to house power.

ORDER OF WORK

  1. BUILT. The weather vane: its part on the station's landing (its cross
     and arrow one pose, turned by Walk / Collide to the heading the heavens
     send), its page, its three settings saved in vane-state.txt (not yet
     the house plan).
  2. BUILT. The ephemeris law (engine_toy/heavens.py: sun, moon with
     parallax, refraction, sidereal time; tests/test_heavens.py) and its
     board; the sky on a port, the sun to the solar array on a wire. The
     shell's step_weather only takes the sky now (its cloud card read went
     with step 4).
  3. BUILT. The atmosphere (engine_toy/atmosphere.py, tests/test_atmosphere.py):
     the sky law is the view ray's integrand at one point (Rayleigh, Mie g 0.8,
     ozone; Bruneton's 2017 constants), the sunlight law the sun's transmittance.
     The atmosphere board sits between the ephemeris and the sky port: it gives
     the outdoor light its colour after the air (relative to the zenith sun),
     and integrates the sky law along each texel's ray into a 32 x 64 texture
     in the sun's own frame, refilled when the sun moves 0.05 degrees. The
     Phong pass draws it behind the scene with the sun's disc, through the
     same exposure and tone curve. The board also sums the texture into the
     sky's irradiance up and down; the Phong pass lights the outdoors with it,
     times the open sky above each point (a top-down depth map). Not yet: the
     web export's sky.
  4. BUILT. The clouds (engine_toy/clouds.py, tests/test_clouds.py): one layer
     1500 m up, a fractal field the cloud board carries on the wind (4 m/s
     along x, 1.5 along z, house frame; a setting, until weather sync) and
     slowly reshapes. The cloud card is a cabled socket: the board asks it on
     its enable cable each quarter second of game time, its cover and rain come
     back on two cables. The law gives each texel's transmittance, the sun's
     once-scattered light (two Henyey-Greenstein lobes: the silver lining) and
     the light the slab passes on diffusely (two-stream), so rain bellies go
     grey and sunset clouds take the sun's colour. The sky pass composites the
     layer; the sun's beam through the clouds over the house goes to the
     ephemeris as its weather, a tick late, and dims the light, the shadows
     and the solar array. Not yet: overcast does not yet dim the sky's own
     light on the outdoors.
  5. BUILT. Night: the sky pass draws the moon's disc lit from the sun's side
     (its phase), and stars on the celestial sphere turned by the local
     sidereal angle for the place's latitude and heading. The stars are
     generated (about 5400 to magnitude 6.5), not a catalogue: the real
     stars want a bright-star catalogue in the export.
  6. The satellites' look angles to the woodshop dishes (the broadcast
     plan's link quality reads them).
