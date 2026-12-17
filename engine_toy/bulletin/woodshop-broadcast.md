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

ORDER WHEN THIS IS PICKED UP

  a. The two dishes on the shop roof, coax into the house, the company box on
     the wall (machines with pins, no function yet).
  b. Move the window's video wire and the SDL receiver from the Antenna Driver
     to the A/V dish; the internet gateway onto the internet dish.
  c. The company box bridges the virtual Ethernet (RestRoute) to the gateway.
  d. The antenna as in-game broadcast; receivers tune to it.
  e. Playlist, Suno, stream service rows in the broadcast rack.
