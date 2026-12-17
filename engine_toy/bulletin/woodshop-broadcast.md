WOODSHOP BROADCAST SYSTEM (owner's plan, 2026-12-17; nothing below is built yet)

Everything that connects the house to the outside world, and everything it
broadcasts inside the game, lives in the wood shop. The shell stays a bridge
to system calls; each outside connection is a machine in the shop with a
wire in and a wire out.

ON THE ROOF: TWO SATELLITE DISHES

1. Internet dish.
   The SDL crossover (shell side) exposes a gateway/bridge to the real
   internet. In the house it arrives on the internet dish.
   The dish's coax runs into the house to a company box on the wall. That box
   is the central control of the house's virtual Ethernet (RestRoute, the
   RJ45 cards, the switch): it bridges the virtual Ethernet to the internet.

2. A/V dish.
   The shell offers, as part of the SDL crossover, a way to pipe video in
   (a video source, or through an API). That video arrives on the A/V dish.
   The A/V dish is also the device that takes the video going out to the SDL
   window: the window's one video wire ends at the A/V dish, not at the
   antenna.

THE ANTENNA: IN-GAME WIRELESS A/V BROADCAST

3. The Antenna Driver and mast already in the shop's radio rack
   (game_io_parts.pirate_radio_rack, yard_workshops) change use: no longer
   the SDL link, but the house's in-game wireless A/V broadcast. Receivers in
   the house (TVs, radios) tune to it.

THE BROADCAST RACK: PROGRAMME AND STREAMS

4. Playlist management: what the station plays, in order, on a machine with
   its own controls.
5. Suno: API connection for generated music (connection facts in memory
   note project-suno-connection-facts).
6. The Nodus + Apache stream service: the rows that already exist for it
   (UDP router and system port, HLS radio, jukebox, uploads) are brought into
   the shop's rack as its machines.
7. All of that connectivity (UDP, streams, APIs) sits in the wood shop
   broadcast system, not in the house's other racks and not in the shell.

THE SKY: SATELLITES, SUN AND THE PROPERTY'S PLACE ON EARTH (added 2026-12-17)

8. The satellites are in the sky. Each service's satellite is a body in the
   sky with a position (a geostationary slot: a longitude over the equator),
   the same sky the sun is drawn in.
9. One sky, one frame. The sun (weather station sun card, `outdoor_sun`,
   and the solar array's `available_solar_inputs` in home_services) and the
   satellites take their directions from the weather vane's settings
   (bulletin weather-vane.md): property heading, latitude, longitude. The
   sun's path and each satellite's look angle (azimuth and elevation from
   the property) are computed for that place; rotating the property turns
   every dish's required aim along with every shadow and panel.
10. Alignment is connection quality. Each dish has a real aim (its mount's
    azimuth and elevation). The link's quality falls off with the pointing
    error between the dish's aim and its satellite's look angle: a dish
    aimed wrong gets a weak or no signal, and turning the house (heading)
    without re-aiming the dishes breaks the link.
11. Weather disturbs the link. Atmospheric disturbance from the weather
    station (cloud and rain cards, the same cloud cover the solar array
    uses) attenuates the signal (rain fade), on top of the pointing loss.
12. Critical services are exempt. A service marked critical (in the company
    box's service list) keeps full quality whatever the aim and weather, so
    the house can never lose what it must not lose (the SDL link the game
    needs to run, for example). Everything else lives with real alignment
    and weather.

ORDER WHEN THIS IS PICKED UP

  a. The two dishes on the shop roof, coax into the house, the company box on
     the wall (machines with pins, no function yet).
  b. Move the window's video wire and the SDL receiver from the Antenna Driver
     to the A/V dish; the internet gateway onto the internet dish.
  c. The company box bridges the virtual Ethernet (RestRoute) to the gateway.
  d. The antenna as in-game broadcast; receivers tune to it.
  e. Playlist, Suno, stream service rows in the broadcast rack.
  f. The weather vane (heading, latitude, longitude), then the sun and the
     satellites placed in one sky from it.
  g. Dish aim to link quality, rain fade from the weather cards, the
     critical-service exemption in the company box.
