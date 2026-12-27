"""Decky backend for the original GameSir Tarantula Pro (2.4 GHz dongle 3537:103e).

Talks to the pad through its vendor HID channel with Deadband's own protocol
module (vendors/gamesir/models/t3pro/protocol.py, copied into py_modules by
package.sh). Every call is short and serialised, so Deadband can stay open
alongside (hidraw allows several readers).
"""
import asyncio
import json
import os
import select
import struct
import threading
import time

import decky

import t3pro_protocol as p          # vendors/gamesir/models/t3pro/protocol.py

HOME = decky.DECKY_USER_HOME
CFG = os.path.join(HOME, '.config', 'deadband', 'decky-tarantula-pro.json')
MODES = ['off', 'solid', 'breathing', 'phantom', 'streamer', 'radar']
_lock = threading.Lock()



def _load_cfg():
    try:
        with open(CFG) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save_cfg(cfg):
    os.makedirs(os.path.dirname(CFG), exist_ok=True)
    tmp = CFG + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CFG)


def _status():
    out = {'present': False, 'battery': -1, 'charging': False, 'firmware': '',
           'light_mode': 0, 'brightness': 0, 'gyro_output': 0, 'gyro_activation': 0,
           'error': ''}
    if not p.find_nodes():
        return out
    with _lock:
        try:
            with p.open_pad(timeout=0.4) as t:
                info = t.device_info()
                raw = t.request(0x0A, 0x01)
                lp = t.get_light_param()
                mapping = t.get_motion_mapping()
        except (p.ProtocolError, OSError) as e:
            out['error'] = str(e)
            return out
    b = raw[9] if len(raw) > 9 else 0
    out.update({'present': True, 'firmware': info['firmware'],
                'battery': min(b & 0x7F, 100) if b != 0xFF else 100,
                'charging': b == 0xFF or bool(b & 0x80),
                'light_mode': lp['mode'], 'brightness': lp['brightness'],
                'gyro_output': mapping[2], 'gyro_activation': mapping[6]})
    return out


# --- Steam actions on back buttons -------------------------------------------
# A back button given a Steam action is mapped on the pad to a signal key
# (L4 = F13 ... T3 = F21, keys no keyboard has). The dongle's keyboard device
# sends it, this backend sees it, and the panel opens the menu from inside
# Steam's UI, so it works whatever app has keyboard focus and whatever key
# Steam binds to that menu.
SIGNAL_KEYS = {k: f'F{13 + i}' for i, k in enumerate(('L4', 'R4', 'C1', 'C2', 'C3', 'C4', 'T1', 'T2', 'T3'))}
EV_KEY = 1
KEY_F13 = 183
EV_FMT = 'llHHi'
EV_SZ = struct.calcsize(EV_FMT)
SIGNAL = {KEY_F13 + i: btn for i, btn in enumerate(SIGNAL_KEYS)}


def _dongle_keyboard():
    for name in sorted(os.listdir('/sys/class/input')):
        if not name.startswith('event'):
            continue
        base = f'/sys/class/input/{name}/device'
        try:
            vid = open(f'{base}/id/vendor').read().strip()
            pid = open(f'{base}/id/product').read().strip()
            dname = open(f'{base}/name').read().strip()
        except OSError:
            continue
        if vid == '3537' and pid == '103e' and dname.endswith('Keyboard'):
            try:
                return os.open(f'/dev/input/{name}', os.O_RDONLY | os.O_NONBLOCK)
            except OSError:
                return None
    return None


def _steam_action(btn):
    return _load_cfg().get('buttons', {}).get(btn)


def _watch(loop, stop):
    fd = None
    while not stop.is_set():
        if fd is None:
            fd = _dongle_keyboard()
            if fd is None:
                stop.wait(3)
                continue
            decky.logger.info('watching the dongle keyboard for Steam actions')
        try:
            r, _, _ = select.select([fd], [], [], 1.0)
            if not r:
                continue
            data = os.read(fd, EV_SZ * 64)
        except BlockingIOError:
            continue
        except OSError:
            os.close(fd)
            fd = None
            continue
        for off in range(0, len(data) - EV_SZ + 1, EV_SZ):
            _, _, etype, code, value = struct.unpack_from(EV_FMT, data, off)
            if etype == EV_KEY and value == 1 and code in SIGNAL:
                action = _steam_action(SIGNAL[code])
                if action:
                    decky.logger.info(f'{SIGNAL[code]} -> steam {action}')
                    asyncio.run_coroutine_threadsafe(decky.emit('t3pro_steam', action), loop)
    if fd is not None:
        os.close(fd)


def _write(fn):
    with _lock:
        with p.open_pad(timeout=0.4) as t:
            fn(t)
            t.save()


STEAM_ACTIONS = ('qam', 'menu', 'keyboard')


def _describe(r):
    if r['vacant']:
        return 'macro on the pad'
    names = ' + '.join(r['names'])
    pre = {'kb': 'keyboard: ', 'mouse': 'mouse: ', 'media': 'media: '}.get(r['kind'], '')
    return pre + names + (f' · turbo {r["turbo"]} Hz' if r['turbo'] else '') + (' · toggle' if r['toggle'] else '')


def _buttons():
    """Each back button: the Steam action it runs, or what else it does."""
    actions = _load_cfg().get('buttons', {})
    out = []
    with _lock:
        with p.open_pad(timeout=0.4) as t:
            remaps = {k: t.get_remap(k) for k in SIGNAL_KEYS}
    for k, sig in SIGNAL_KEYS.items():
        r = remaps[k]
        signal = r['kind'] == 'kb' and r['names'] == [sig] and not r['vacant']
        steam = actions.get(k)
        if signal and steam in STEAM_ACTIONS:
            action, detail = steam, ''
        else:
            default = r['kind'] == 'pad' and r['names'] == [k] and not r['turbo'] and not r['toggle']
            action, detail = 'none', '' if default else _describe(r)
        out.append({'key': k, 'action': action, 'detail': detail})
    return out


def _set_button(key, action):
    if key not in SIGNAL_KEYS or action not in (*STEAM_ACTIONS, 'none'):
        raise ValueError(f'{key} {action}')
    k = p.KEYS[key]

    def job(t):
        t.request(0x01, 0x01, bytes([k, 0xFF]) + bytes(14))     # a macro on the pad would win
        if action == 'none':
            t.set_key_mapping(key, [key])
        else:
            t.set_key_mapping(key, [SIGNAL_KEYS[key]], kind='kb')
    _write(job)
    with _lock:
        with p.open_pad(timeout=0.4) as t:
            got = t.get_remap(key)
    want = [key] if action == 'none' else [SIGNAL_KEYS[key]]
    if got['names'] != want or got['vacant']:
        raise p.ProtocolError(f'{key}: the pad kept {got}')
    cfg = _load_cfg()
    buttons = cfg.setdefault('buttons', {})
    buttons.pop(key, None)
    if action != 'none':
        buttons[key] = action
    _save_cfg(cfg)


class Plugin:
    async def get_buttons(self):
        try:
            return await asyncio.get_running_loop().run_in_executor(None, _buttons)
        except (p.ProtocolError, OSError) as e:
            decky.logger.error(f'get_buttons: {e}')
            return []

    async def set_button(self, key: str, action: str):
        try:
            await asyncio.get_running_loop().run_in_executor(None, _set_button, key, action)
            decky.logger.info(f'{key} -> {action}')
            return True
        except (p.ProtocolError, OSError, ValueError) as e:
            decky.logger.error(f'set_button: {e}')
            return False

    async def get_status(self):
        return await asyncio.get_running_loop().run_in_executor(None, _status)

    async def set_light(self, mode: int, brightness: int):
        def job(t):
            cur = t.get_light_param()
            t.set_light_param(brightness=max(0, min(100, int(brightness))), speed=cur['speed'],
                              mode=max(0, min(5, int(mode))))
        try:
            await asyncio.get_running_loop().run_in_executor(None, _write, job)
            return True
        except (p.ProtocolError, OSError) as e:
            decky.logger.error(f'set_light: {e}')
            return False

    async def set_gyro_mouse(self, on: bool):
        """Pad-side gyro: output Mouse (activation kept, 'always' if it was off),
        or output off."""
        def job(t):
            m = t.get_motion()
            m['output'] = 4 if on else 0
            if on and m['activation'] == 0:
                m['activation'] = 3
            t.set_motion(m)
        try:
            await asyncio.get_running_loop().run_in_executor(None, _write, job)
            return True
        except (p.ProtocolError, OSError) as e:
            decky.logger.error(f'set_gyro_mouse: {e}')
            return False

    async def log_ui(self, msg: str):
        decky.logger.info(f'ui: {msg}')

    async def _main(self):
        self._stop = threading.Event()
        threading.Thread(target=_watch, args=(asyncio.get_running_loop(), self._stop),
                         daemon=True).start()
        decky.logger.info('Tarantula Pro plugin loaded')

    async def _unload(self):
        if getattr(self, '_stop', None):
            self._stop.set()
