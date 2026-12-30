# Tarantula Pro for Decky (Game Mode)

A [Decky Loader](https://decky.xyz) plugin for the original GameSir Tarantula
Pro on its 2.4 GHz dongle (`3537:103e`, pad in XInput mode). It talks to the
pad with Deadband's own protocol module, so it needs no other program running.

From the quick access menu:

* **Battery:** level and charging, a pill next to the clock in Steam's top bar,
  and a warning at 20 % and 10 %.
* **Lights:** effect and brightness.
* **Gyro as mouse:** turns the pad-side gyro mouse on or off (the activation
  button and the rest are set in Deadband).
* **Back buttons:** L4, R4, C1-C4 and T1-T3 can open Steam's quick access
  menu, the Steam menu or the on-screen keyboard.
  * The button is mapped on the pad to a key no keyboard has (L4 = F13 …
    T3 = F21). The plugin sees it on the dongle's keyboard device and opens
    the menu from inside Steam's UI.
  * So it works whatever app has the keyboard, and whatever shortcut Steam
    binds to these menus (Steam has moved the quick access one before).
  * *Normal* maps the button back to itself. Choosing an action replaces a
    macro stored on that button.
  * The choices are kept in `~/.config/deadband/decky-tarantula-pro.json`.

Only the Tarantula Pro for now; the same panel could carry other pads Deadband
supports.

## Install

Each Deadband release has the plugin ready-made as
`deadband-decky-tarantula-pro.zip` on its
[release page](https://github.com/broroeror/deadband/releases), built by
GitHub from this folder. In Game Mode, open Decky's settings, turn on
**Developer mode**, then under **Developer** choose **Install plugin from URL**
and give it that zip's link.

## Build it yourself

Needs Node.js and npm:

```sh
cd decky/tarantula-pro
./package.sh
sudo cp -r out/tarantula-pro ~/homebrew/plugins/
sudo systemctl restart plugin_loader
```

The backend runs as the desktop user, so the udev rule from Deadband's
`install.sh` (`70-gamesir.rules`) must be in place for it to reach the dongle.
