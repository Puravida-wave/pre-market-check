"""The terminal: one program on a pseudo-terminal, in the repo folder, shown in the app.

It is one of two things. By default it is Claude Code: `claude`, started directly as the child of the terminal, with the
app's own environment and with this repo's settings only (agent_run.project_only_flags), so the person's own plugins,
hooks, helpers and connectors are not part of the session. It stays interactive: no permission mode is passed. Or it is the
person's own shell ($SHELL), started as an interactive login shell. Claude Code is held by .claude/settings.json and the
guard hook, like anywhere else. A page names what it wants with `command`, and the only name it may give is "claude": a
request never carries a path, arguments or any other program.
One thread reads what the program prints, keeps the last 512 KB in memory and sends every piece to the open pages as a
`terminal` event. It is never written to the activity log or to disk. macOS and Linux only: Windows has no `pty`."""
from __future__ import annotations

import codecs
import os
import select
import shutil
import signal
import struct
import sys
import threading
import time
import traceback
from collections import deque

from premarket.agent.run import project_only_flags
from premarket.practice.common import ApiError
from premarket.core.timeutil import now_z

try:
    import fcntl
    import pty
    import termios
except ImportError:   # Windows has none of the three
    fcntl = pty = termios = None

BUFFER_LIMIT = 512 * 1024      # bytes of output kept for a page that opens late
READ_SIZE = 64 * 1024          # the most bytes taken from the shell in one read
MAX_INPUT = 64 * 1024          # bytes of typing in one call
COLS = (2, 500)                # the widths and heights a page may ask for
ROWS = (2, 300)
LOOK_EVERY = 0.25              # seconds of quiet before the reader looks whether the shell has ended
HANGUP_WAIT = 1.0              # seconds the shell gets to end after SIGHUP, then after SIGTERM, then after SIGKILL
GIVE_UP_AFTER = 2.0            # seconds a shell may live on after its terminal has closed
WRITE_PATIENCE = 5.0           # seconds a write waits for a shell that is not reading
UNKNOWN_EXIT = -1              # the exit code when the system did not say
COMMANDS = ("claude",)         # the only programs a page may ask for, by name. No command at all is the person's own shell.
INSTALL_PLACES = ("~/.local/bin", "~/.claude/local")   # where Claude Code's own installer puts it, if the app's PATH misses it


def available():
    """True where this machine can give a terminal: macOS and Linux. Not Windows, and not where `pty` is missing."""
    return os.name != "nt" and pty is not None and termios is not None and fcntl is not None


def need_available():
    if not available():
        raise ApiError(501, "terminal_unavailable", "The terminal needs macOS or Linux. Use your own terminal beside the app.")


def not_running():
    return ApiError(409, "terminal_not_running", "There is no shell running. Start the terminal first.")


def find_shell():
    """The person's own shell: $SHELL, else /bin/zsh, else /bin/bash, else /bin/sh. None when none can run."""
    for path in (os.environ.get("SHELL"), "/bin/zsh", "/bin/bash", "/bin/sh"):
        if path and os.path.isabs(path) and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def need_command(value):
    """What a page asked the terminal to run: None for the person's own shell, or one of COMMANDS. Anything else is refused."""
    if value is None:
        return None
    if isinstance(value, str) and value in COMMANDS:
        return value
    raise ApiError(400, "bad_command", "The terminal runs Claude Code (claude) or your own shell, and nothing else.")


def find_command(name, env):
    """The full path of one of COMMANDS: on the PATH the app has, else where its installer puts it. None when it is nowhere."""
    places = os.pathsep.join([env.get("PATH") or os.defpath] + [os.path.expanduser(place) for place in INSTALL_PLACES])
    return shutil.which(name, path=places)


def exit_code_of(status):
    """The code the way a shell says it: the shell's own, or 128 plus the number of the signal that ended it."""
    if os.WIFSIGNALED(status):
        return 128 + os.WTERMSIG(status)
    return os.WEXITSTATUS(status)


def become_the_shell(shell, argv, env, folder):
    """Runs in the new process, right after the fork. It goes to the folder and turns into the program. Never returns.

    Python switches a few signals off for itself, and a shell would keep that. Here they go back to normal."""
    try:
        for name in ("SIGPIPE", "SIGXFSZ", "SIGHUP", "SIGINT", "SIGQUIT", "SIGTERM"):
            if hasattr(signal, name):
                signal.signal(getattr(signal, name), signal.SIG_DFL)
        os.chdir(folder)
        os.execve(shell, argv, env)
    except BaseException:   # noqa: BLE001 - nothing may run on in this copy of the app
        pass
    try:
        os.write(2, b"The app could not start the program.\r\n")   # the person sees this in the terminal
    except OSError:
        pass
    os._exit(127)


class Shell:
    """One program, from its start to its end: what the reader, the writer and stop() all need to know about it."""

    def __init__(self, pid, fd, command):
        self.pid = pid
        self.command = command              # "claude", or None for the person's own shell
        self.fd = fd                        # the app's end of the pseudo-terminal. None once it is closed.
        self.started_at = now_z()
        self.running = True
        self.reaped = False                 # waitpid has answered: the pid must not be signalled any more
        self.exit_code = None
        self.ended = threading.Event()      # set when it has ended and every page has been told
        self.fd_lock = threading.Lock()     # one writer at a time, and the fd is never closed under a writer


class Terminal:
    """The one terminal of the app. It starts the shell, keeps what it prints, types for the person and stops it."""

    def __init__(self, app):
        self.app = app
        self._lock = threading.RLock()      # the shell record, the output kept and the sequence number
        self._shell = None                  # the running shell, or the last one that ran
        self._seq = 0                       # the number of the last piece of output. It never goes back, even for a new shell.
        self._chunks = deque()              # (seq, text) of the most recent output
        self._size = 0                      # bytes in _chunks

    # ---- what the app asks ----------------------------------------------------------------------------
    def status(self):
        with self._lock:
            shell = self._shell
            if shell is None:
                return {"available": available(), "running": False, "pid": None, "started_at": None, "exit_code": None,
                        "command": None}
            return {"available": available(), "running": shell.running, "pid": shell.pid if shell.running else None,
                    "started_at": shell.started_at, "exit_code": None if shell.running else shell.exit_code,
                    "command": shell.command}

    def page(self, after=0):
        """The status, the output with seq >= after that is still kept, and the seq to ask for next."""
        with self._lock:
            chunks = [{"seq": seq, "data": text} for seq, text in self._chunks if seq >= after]
            return dict(self.status(), chunks=chunks, next=self._seq + 1)

    def start(self, cols, rows, command=None):
        """Start `command` ("claude", or None for the person's own shell). When a terminal is running already, whatever it runs,
        only change its size: the status says what it runs, and ending it is stop()'s job. Returns the status."""
        need_available()
        command = need_command(command)
        with self._lock:
            if self.app.closing.is_set():
                raise ApiError(503, "app_closing", "The app is closing, so the terminal was not started.")
            if self._shell is not None and self._shell.running:
                self._set_size(self._shell, cols, rows)
                return self.status()
            env = dict(os.environ, TERM="xterm-256color", COLORTERM="truecolor", PWD=str(self.app.root))
            if command is None:
                program = find_shell()
                if program is None:
                    raise ApiError(503, "shell_not_found", "No shell was found on this machine.")
                argv = ["-" + os.path.basename(program), "-i"]   # a leading dash is how every shell is told it is a login shell
            else:
                program = find_command(command, env)
                if program is None:
                    raise ApiError(503, "command_not_found", "Claude Code is not installed on this machine, or the app cannot find it. "
                                   "Ask the facilitator.")
                argv = [command] + project_only_flags()   # the program itself, not typed into a shell, with this repo's settings only
            try:
                # Python 3.12 and later warn that the app has threads. The new process only changes folder and starts the shell.
                pid, fd = pty.fork()
            except OSError:
                raise ApiError(503, "terminal_not_started", "The terminal could not be started on this machine.")
            if pid == pty.CHILD:
                become_the_shell(program, argv, env, str(self.app.root))
            os.set_inheritable(fd, False)   # no other program the app starts may hold this
            os.set_blocking(fd, False)      # the reader waits with select, the writer must never wait for ever
            shell = Shell(pid, fd, command)
            self._set_size(shell, cols, rows)
            self._shell = shell
            self._chunks.clear()            # a new program starts with a clean screen. The numbers go on.
            self._size = 0
            threading.Thread(target=self._follow, args=(shell,), name="premarket-terminal", daemon=True).start()
            return self.status()

    def resize(self, cols, rows):
        with self._lock:
            shell = self._shell
            if shell is None or not shell.running:
                raise not_running()
            self._set_size(shell, cols, rows)

    def send(self, raw):
        """Type these bytes into the shell, as the person would. Every byte is written, or an error is raised."""
        with self._lock:
            shell = self._shell
            if shell is None or not shell.running:
                raise not_running()
        waiting_until = time.monotonic() + WRITE_PATIENCE
        view = memoryview(raw)
        with shell.fd_lock:
            while view:
                if shell.fd is None or not shell.running:
                    raise not_running()
                try:
                    view = view[os.write(shell.fd, view):]
                except BlockingIOError:
                    pass                        # the shell is not reading yet
                except OSError:
                    raise not_running()         # its end is closed
                if view:
                    left = waiting_until - time.monotonic()
                    if left <= 0:
                        raise ApiError(503, "terminal_busy", "The shell is not reading what you type. Try again in a moment.")
                    try:
                        select.select([], [shell.fd], [], min(left, LOOK_EVERY))
                    except (OSError, ValueError):
                        time.sleep(0.01)

    def stop(self):
        """Hang up the shell and everything in its process group. Returns when it has ended, or refused to."""
        with self._lock:
            shell = self._shell
            if shell is None or not shell.running:
                return self.status()
        self._hang_up(shell, shell.ended.wait)
        return self.status()

    def forget(self):
        """Stop the program and drop what it printed, so the next start is a new session on a clean screen: a new Claude Code
        knows nothing of the last one's conversation. A program that would not end is left as it is. Returns the status."""
        self.stop()
        with self._lock:
            if self._shell is not None and not self._shell.running:
                self._shell = None
                self._chunks.clear()
                self._size = 0
            return self.status()

    # ---- the shell and its signals --------------------------------------------------------------------
    @staticmethod
    def _set_size(shell, cols, rows):
        try:
            fcntl.ioctl(shell.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        except OSError:
            pass   # the shell is going away: the size no longer matters

    def _hang_up(self, shell, has_ended):
        """SIGHUP, then SIGTERM, then SIGKILL to the shell's process group, with a short wait after each.
        has_ended(seconds) waits that long and says whether the shell has ended. Returns what it said last."""
        for name in ("SIGHUP", "SIGTERM", "SIGKILL"):
            with self._lock:
                if shell.reaped:   # the pid is free again: it may belong to somebody else
                    return True
                try:
                    os.killpg(shell.pid, getattr(signal, name))
                except OSError:
                    pass
            if has_ended(HANGUP_WAIT):
                return True
        return False

    def _reap(self, shell):
        """Collect the shell if it has ended, so it never stays as a zombie. True when it has ended."""
        with self._lock:
            if shell.reaped:
                return True
            try:
                done, status = os.waitpid(shell.pid, os.WNOHANG)
            except ChildProcessError:   # somebody else collected it
                done, status = shell.pid, None
            if done == 0:
                return False
            shell.reaped = True
            shell.exit_code = UNKNOWN_EXIT if status is None else exit_code_of(status)
            return True

    def _reaped_within(self, shell, seconds):
        end = time.monotonic() + seconds
        while not self._reap(shell):
            if time.monotonic() >= end:
                return False
            time.sleep(0.02)
        return True

    # ---- reading what it prints -----------------------------------------------------------------------
    def _follow(self, shell):
        """The reader thread of one shell. It always ends by collecting the shell and telling every page."""
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")   # a character is never split between two pieces
        try:
            self._read_until_gone(shell, decoder)
            self._read_what_is_left(shell, decoder)
        except Exception:   # noqa: BLE001 - a bug here must not leave a shell that nobody reads
            traceback.print_exc(file=sys.stderr)
        finally:
            self._end(shell, decoder)

    def _read_until_gone(self, shell, decoder):
        """Keep the output until the shell's end of the terminal is closed, or the shell has been seen to end."""
        look_at = time.monotonic() + LOOK_EVERY
        while True:
            try:
                ready = select.select([shell.fd], [], [], LOOK_EVERY)[0]
            except (OSError, ValueError):
                return
            if ready:
                data = self._read_some(shell)
                if data is None:
                    return
                self._keep(decoder.decode(data))
            if time.monotonic() >= look_at:
                look_at = time.monotonic() + LOOK_EVERY
                if self._reap(shell):   # the shell is gone, though a program it started may still hold the terminal
                    return

    @staticmethod
    def _read_some(shell):
        """One read of what the shell has printed. b"" when nothing was waiting. None at the end of the terminal."""
        try:
            data = os.read(shell.fd, READ_SIZE)
        except BlockingIOError:
            return b""
        except OSError:   # Linux says this when every program on the shell's end has closed it
            return None
        return data or None   # macOS says end of file

    def _read_what_is_left(self, shell, decoder):
        """After the end: the output that was still waiting. A program that keeps printing is not waited for."""
        for _ in range(8):
            data = self._read_some(shell)
            if not data:
                return
            self._keep(decoder.decode(data))

    def _keep(self, text):
        """Remember a piece of output and send it to every open page. Kept and sent under one lock, so the
        pages hear the pieces in the order of their numbers."""
        if not text:
            return
        with self._lock:
            self._seq += 1
            self._chunks.append((self._seq, text))
            self._size += len(text.encode("utf-8"))
            while self._size > BUFFER_LIMIT and len(self._chunks) > 1:
                self._size -= len(self._chunks.popleft()[1].encode("utf-8"))
            self.app.bus.publish("terminal", {"seq": self._seq, "data": text})

    def _end(self, shell, decoder):
        """The shell is over (or its terminal is). Make sure it is gone and collected, say so, close the terminal."""
        try:
            if not self._reaped_within(shell, GIVE_UP_AFTER):   # its terminal closed, but it lives on: it is of no use
                self._hang_up(shell, lambda seconds: self._reaped_within(shell, seconds))
            self._keep(decoder.decode(b"", final=True))
        finally:
            with self._lock:
                if shell.exit_code is None:
                    shell.exit_code = UNKNOWN_EXIT
                shell.running = False
                self._seq += 1
                self.app.bus.publish("terminal", {"seq": self._seq, "data": "", "exited": shell.exit_code})
                shell.ended.set()
            with shell.fd_lock:   # a writer that is still waiting lets go within a moment
                if shell.fd is not None:
                    os.close(shell.fd)
                    shell.fd = None
