# Display

* [PLS916H SPI frame](pls916h-spi-protocol.md) - The bit-banged SPI frame (upstream says 161 bytes) that drives the PLS916H LED matrix: header, 144 LED bytes, checksum, tail.
* [LED frame layout](led-frame-layout.md) - What each of the 144 LED bytes controls: seven-segment digits, halo ring, icons, outer ring, bar levels and column LEDs.
* [Pulse X body geometry](pulsex-body-geometry.md) - How the display wraps the half-circle front of the body: the owner's measurements, our assumed scale and apex, and the maths behind the wipe and the simulator.
* [Pulse X display sketch](pulsex-sketch-layout.md) - Our approximate x/y positions for 144 LEDs read from a third-party sketch; its numbering conflicts with ours, so it is not tied to our byte indices yet.
