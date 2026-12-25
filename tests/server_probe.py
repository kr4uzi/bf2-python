"""BF2 admin script. Keep this file compatible with the embedded Python 2.3.4."""
import sys

import bf2
import host

playing = False
ticks = 0


def report(message):
    log = open('probe.txt', 'a')
    log.write(message + '\n')
    log.close()


def on_status(status):
    global playing
    playing = status == bf2.GameStatus.Playing
    report('status %d' % status)


def init():
    report('Python %s %s' % (sys.version.split()[0], sys.platform))
    # Module initialization runs without a Python frame. CPython records
    # its warnings on sys even when the server owns a separate console.
    report('Interpreter C API %d' % sys.api_version)
    for key in getattr(sys, '__warningregistry__', {}):
        if isinstance(key, tuple) and key[0].startswith('Python C API version mismatch'):
            report(key[0])
    host.registerGameStatusHandler(on_status)


def update():
    global ticks
    if not playing:
        return
    ticks += 1
    if ticks != 5:
        return
    try:
        # These are live objects and ticket counters initialized by the stock mode.
        from game.gamemodes import gpm_cq
        game = bf2.gameLogic
        report('playing %s %s points=%d tickets=%d,%d' %
               (game.getMapName().lower(), bf2.serverSettings.getGameMode().lower(),
                len(gpm_cq.g_controlPoints), game.getTickets(1), game.getTickets(2)))
    except Exception:
        report('probe failed: %s' % sys.exc_info()[1])
    host.rcon_invoke('quit')


def shutdown():
    pass
