WEATHER VANE: THE PROPERTY'S COMPASS AND ITS PLACE ON EARTH
Pinned 2026-12-16. Status: idea, not built.

WHAT IT IS

A weather vane on the house, reachable from the roof weather station's
service landing, that says which way is north and where on Earth the
property stands. Opening it (E, like any other panel) brings up a small
page with three settings:

    Property heading   the compass bearing of the house's +z axis
                       (its front), 0-360 degrees
    Latitude           -90 to +90 degrees
    Longitude          -180 to +180 degrees

Everything that has a direction outdoors takes it from these three
numbers: the sun, the moon, the seasons, the wind, and the roof's solar
array. The vane's arrow turns to the wind the weather is giving, so it
is also an instrument you read, not only a control.

WHY

Today the house has no north. The sun is a fixed direction written into
the house document (`outdoor_sun`, from `HOUSE_SUN` in building_parts),
and the roof weather station's four card bays (cloud, sun, season, moon;
`weather_rows.py`) each give their own elevation and azimuth from preset
cards. Those azimuths are measured in the house's own frame, so "west"
means whatever the house happens to face. The solar array's output
(`available_solar_inputs` in home_services) is computed against that same
frame. Nothing ties any of it to a place.

With a heading and a latitude and longitude:

  - the sun's path is real for that place and that day: low and short in
    a northern winter, overhead in the tropics, never setting in an
    Arctic June;
  - the season card shifts the path by the real declination instead of a
    fixed elevation offset;
  - rotating the property on its lot (the heading) moves every shadow and
    changes what the panels on each roof slope can collect, which is a
    real design question for the PV array and the garden;
  - the wind arrives from a compass direction, so the stack, the roof
    intake and the vane itself agree about where it comes from.

HOW IT FITS WHAT IS THERE

  The vane is a part on the house (a mast, a cardinal cross N E S W and
  a turning arrow), placed on the roof weather station's landing so the
  existing ladder reaches it. The cardinal cross is drawn rotated by the
  heading, so N on the cross points at true north in the scene.

  Its three settings are a record in the house plan (`HousePlan` in
  house_config.py, next to `solar_travel_deg`), validated the way the
  plan validates its other numbers, and saved with the plan. Changing
  them is a plan edit, the same route the room plans take, not a value
  the shell keeps for itself.

  The weather cards keep their jobs but change their frame:

    sun     elevation and azimuth come from the solar position for the
            latitude, longitude, date and time of day, then are turned
            from compass bearings into the house frame by the heading;
    season  supplies the date (day of year), so declination is real;
    moon    the same, from the lunar position;
    cloud   unchanged, plus a wind direction and speed, which the vane
            arrow follows.

  The house's daylight, the solar array's available current, and the
  walk's `outdoor_sun` are all computed from that one direction, so there
  is still exactly one sun.

THE POP-UP

  A page like the bulletin board's: a compass rose with the house
  outline drawn on it at its heading, three fields, and the resulting sun
  path for today drawn as an arc across the rose with sunrise, noon and
  sunset bearings and times printed under it.

    Left / Right    nudge the heading by 1 degree (shift: 15)
    Tab             move between heading, latitude, longitude
    typing          enter a value
    Enter           apply (a plan edit; the house relights)
    Esc             close without applying

  Applying is a request on the house's own ports; the relit sky arrives
  on the graph's own ticks. The page shows the last applied values until
  then. The shell does not compute the sun.

THE MATH (WHERE IT LIVES)

  Solar position from latitude, longitude, day of year and local solar
  time: declination, hour angle, then elevation and azimuth (the NOAA
  simplified form is enough for lighting). It belongs with the existing
  weather rows as laws, so the same expression serves the export, the
  card rows and any compiled form; the roof cards already declare
  elevation and azimuth outputs, so the pins do not change.

  House frame from compass: azimuth_house = azimuth_compass - heading,
  with the house's +z as its 0.

OPEN QUESTIONS

  1. Does time of day run on the house clock, or does the sun card keep
     its own time?
  2. Should the default place be a real location (and which), or 0, 0
     with north along the house's front?
  3. Wind: a fourth output on the cloud card, or its own card in a fifth
     bay?
  4. Does turning the property also turn the lot (garden, driveway,
     pond) as one, or only the compass under a fixed lot? As written it
     only turns the compass, which is what changes the sun and shadows.
