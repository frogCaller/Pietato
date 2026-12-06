#!/usr/bin/env python3
"""Housewalk bridge: connects the GBA game running in RetroArch to Home Assistant.

It reads/writes a small block of the game's memory through RetroArch's network
commands (UDP 55355), and turns devices on/off through the Home Assistant REST API.
The list of devices and their entity ids comes from the game (set in the house
editor); "devices" in config.json can override an entity id by device id.
Python 3 standard library only.

On a Pietato you don't need this: Pietato links the game to your house by itself,
with the Home Assistant address and token in its own settings (and reaches your
other Pietatos, which this bridge can't).

    python3 housewalk_bridge.py [config.json]
"""
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request

LINK_ADDR = 0x0203FF00
LINK_SIZE = 32
KINDS_AT = 0x20              # (link version 3) each device's kind, 16 bytes, written by the game at boot
NOTE_AT = 0x40               # (link version 3) a few words about an answer, 64 bytes, for the game to show
DEVTABLE_ADDR = 0x0203FA00   # 16 x (id[32] + entity[48]), written by the game at boot
DEV_SIZE = 80
MAGIC = b'HWLK'
SLOT_ALL_OFF = 0xF0
OK, ERROR, NOT_SET_UP = 0, 1, 2
K_PIETATO = 5                # a Pietato in the house: only a Pietato reaches those
NO_PIETATO = 'Pietatos answer only when the game plays on a Pietato.'
OFF_STATES = ('off', 'standby', 'closed', 'idle_off')
UNKNOWN_STATES = ('unavailable', 'unknown')


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


class RetroArch:
    def __init__(self, host, port):
        self.addr = (host, port)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(0.5)

    def _cmd(self, text, expect_reply=True):
        self.sock.sendto(text.encode(), self.addr)
        if not expect_reply:
            return None
        while True:
            data, _ = self.sock.recvfrom(4096)
            reply = data.decode(errors='replace').strip()
            if reply.split(' ', 1)[0] == text.split(' ', 1)[0]:
                return reply

    def read(self, addr, n):
        reply = self._cmd('READ_CORE_MEMORY %x %d' % (addr, n))
        parts = reply.split()
        if len(parts) < 3 or parts[2] == '-1':
            raise IOError(reply)
        return bytes(int(b, 16) for b in parts[2:2 + n])

    def write(self, addr, data):
        self._cmd('WRITE_CORE_MEMORY %x %s' % (addr, ' '.join('%02x' % b for b in data)))


class HomeAssistant:
    def __init__(self, url, token):
        self.url = url.rstrip('/')
        self.token = token
        self.ok = False

    def _req(self, method, path, body=None):
        req = urllib.request.Request(self.url + path, method=method,
                                     data=json.dumps(body).encode() if body is not None else None)
        req.add_header('Authorization', 'Bearer ' + self.token)
        req.add_header('Content-Type', 'application/json')
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read() or b'null')

    def states(self, entity_ids):
        try:
            allstates = self._req('GET', '/api/states')
            self.ok = True
        except Exception as e:
            if self.ok:
                log('Home Assistant unreachable:', e)
            self.ok = False
            return None
        return {s['entity_id']: s['state'] for s in allstates if s['entity_id'] in entity_ids}

    def set(self, entity_id, turn_on):
        domain = entity_id.split('.', 1)[0]
        if domain in ('scene', 'script'):
            service = 'turn_on'
        elif domain == 'button':
            service = 'press'
        elif domain == 'lock':
            service = 'unlock' if turn_on else 'lock'
        elif domain == 'cover':
            service = 'open_cover' if turn_on else 'close_cover'
        else:
            service = 'turn_on' if turn_on else 'turn_off'
        self._req('POST', '/api/services/%s/%s' % (domain, service), {'entity_id': entity_id})


def state_byte(value):
    if value is None or value in UNKNOWN_STATES:
        return 0xFF
    return 0 if value in OFF_STATES else 1


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')
    with open(path) as f:
        cfg = json.load(f)
    ha_cfg = cfg.get('home_assistant', {})
    token = os.environ.get('HA_TOKEN') or ha_cfg.get('token', '')
    ha = HomeAssistant(ha_cfg.get('url', 'http://homeassistant.local:8123'), token)
    ra_cfg = cfg.get('retroarch', {})
    ra = RetroArch(ra_cfg.get('host', '127.0.0.1'), int(ra_cfg.get('port', 55355)))
    overrides = cfg.get('devices', {})
    poll_every = float(cfg.get('poll_seconds', 2))
    ids, entities, wanted = [], [], set()
    kinds = []
    version = 2
    last_devread = 0

    def read_devices(n):
        nonlocal ids, entities, wanted, last_devread, kinds
        raw = b''
        for i in range(0, n * DEV_SIZE, 160):
            raw += ra.read(DEVTABLE_ADDR + i, min(160, n * DEV_SIZE - i))
        kinds = list(ra.read(LINK_ADDR + KINDS_AT, 16)) if version >= 3 else [0] * 16
        new_ids, new_ents = [], []
        for i in range(n):
            rec = raw[i * DEV_SIZE:(i + 1) * DEV_SIZE]
            dev_id = rec[:32].split(b'\0')[0].decode(errors='replace')
            ent = rec[32:].split(b'\0')[0].decode(errors='replace')
            if kinds[i] == K_PIETATO:        # (its name, not a Home Assistant entity)
                ent = ''
            new_ids.append(dev_id)
            new_ents.append((overrides.get(dev_id) or ent or '').strip())
        if new_ids != ids or new_ents != entities:
            ids, entities = new_ids, new_ents
            for dev_id, ent in zip(ids, entities):
                log('  %-20s %s' % (dev_id, ent or '(not set up)'))
        wanted = set(e for e in entities if e)
        last_devread = time.time()

    log('bridge started')
    heartbeat = 0
    states = {}
    last_poll = 0
    connected = False
    result = OK
    note = ''

    def refresh():
        nonlocal states, last_poll
        s = ha.states(wanted)
        if s is not None:
            states = s
        last_poll = time.time()

    def state_bytes():
        out = []
        for e in entities:
            if not e:
                out.append(0xFE)
            elif not ha.ok:
                out.append(0xFF)
            else:
                out.append(state_byte(states.get(e)))
        return bytes(out + [0] * (16 - len(out)))

    while True:
        try:
            blk = ra.read(LINK_ADDR, LINK_SIZE)
        except (socket.timeout, OSError) as e:
            if connected:
                log('lost RetroArch / game:', e)
                connected = False
            time.sleep(1)
            continue
        if blk[0:4] != MAGIC:
            if connected:
                log('game not running')
                connected = False
            time.sleep(1)
            continue
        req_seq, slot, action, ack_seq = blk[5], blk[6], blk[7], blk[8]
        if not connected:
            log('game found, %d devices:' % blk[12])
            connected = True
            version = blk[4]
            ids = []
            read_devices(blk[12])
            refresh()
            if req_seq != ack_seq:  # old request from before the bridge started: skip it
                ra.write(LINK_ADDR + 8, bytes([req_seq]))
                ack_seq = req_seq

        if req_seq != ack_seq:
            if slot < len(kinds) and kinds[slot] == K_PIETATO:
                result, note = NOT_SET_UP, NO_PIETATO
            else:
                result, note = handle(ha, ids, entities, states, slot, action), ''
                time.sleep(0.3)  # give HA a moment to update the state
                refresh()
        elif time.time() - last_poll >= poll_every:
            if time.time() - last_devread > 10:
                read_devices(blk[12])   # picks up a new ROM / house
            refresh()

        heartbeat = (heartbeat + 1) & 0xFF
        flags = 1 if ha.ok else 0
        try:
            # states first, then the ack, so the game sees the new state when it sees the ack
            ra.write(LINK_ADDR + 9, bytes([result, heartbeat, flags]))
            ra.write(LINK_ADDR + 16, state_bytes())
            if req_seq != ack_seq:
                if version >= 3:
                    ra.write(LINK_ADDR + NOTE_AT, note.encode('ascii', 'replace')[:63].ljust(64, b'\0'))
                ra.write(LINK_ADDR + 8, bytes([req_seq]))
        except OSError:
            pass
        time.sleep(0.15)


def handle(ha, ids, entities, states, slot, action):
    if slot == SLOT_ALL_OFF:
        targets = [e for e in entities if e]
        if not targets:
            return NOT_SET_UP
        log('all off')
        result = OK
        for e in targets:
            if e.split('.', 1)[0] in ('scene', 'script', 'button'):
                continue
            try:
                ha.set(e, False)
            except Exception as ex:
                log('  failed', e, ex)
                result = ERROR
        return result
    if slot >= len(entities) or not entities[slot]:
        log('%s is not set up' % (ids[slot] if slot < len(ids) else 'device %d' % slot))
        return NOT_SET_UP
    e = entities[slot]
    if action == 1:
        turn_on = True
    elif action == 2:
        turn_on = False
    else:
        turn_on = state_byte(states.get(e)) != 1
    log('%s -> %s' % (e, 'on' if turn_on else 'off'))
    try:
        ha.set(e, turn_on)
        states[e] = 'on' if turn_on else 'off'
        return OK
    except Exception as ex:
        log('  failed:', ex)
        return ERROR


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
