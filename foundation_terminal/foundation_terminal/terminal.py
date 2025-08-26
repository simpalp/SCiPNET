from typing import Optional
import random
import sys
import json
import time
from . import content, __version__
from .puzzles import build_puzzle


ANSI_RESET = "\033[0m"
ANSI_GREEN = "\033[32m"
ANSI_YELLOW = "\033[33m"
ANSI_RED = "\033[31m"
ANSI_CYAN = "\033[36m"
ANSI_MAGENTA = "\033[35m"
ANSI_DIM = "\033[2m"


SCP_ASCII = r"""
   _____   _____   _____
  / ____| / ____| / ____|
 | (___  | |     | |     ___  _ __  ___   ___
  \___ \ | |     | |    / _ \| '_ \/ __| / _ \
  ____) || |____ | |___| (_) | | | \__ \|  __/
 |_____/  \_____| \_____|\___/|_| |_|___/ \___|
         Secure. Contain. Protect.
"""


def glitch_line():
    # Occasionally return a system glitch line for atmosphere (increased frequency)
    if random.random() < 0.22:
        garble = ''.join(random.choice("█#$%&@/\\|_-~^∷⟟⟨⟩⟦⟧") for _ in range(random.randint(8, 24)))
        return f"{ANSI_RED}[SYSTEM WARNING]{ANSI_RESET} Transmission integrity fault: {ANSI_YELLOW}{garble}{ANSI_RESET}"
    return None


def banner():
    lines = [
        SCP_ASCII,
        f"{ANSI_GREEN}=== SCiPNET v{__version__} ==={ANSI_RESET}",
        f"{ANSI_DIM}Secure Containment Interface (SCiPNET) node. Unauthorized access is ████.{ANSI_RESET}",
        f"Type 'help' for available commands. Type 'exit' to disconnect.",
    ]
    return "\n".join(lines)


class GameState:
    def __init__(self):
        self.clearance = 0  # 0..5, 6 for O5, 7 for O5-X
        self.keys = set()
        self.subkeys = set()
        self.active_puzzle_id = None
        self.solved = set()  # file ids solved
        self.cwd = "/"  # current working directory
        self.suspicion = 0  # 0..100 Threat level
        # Store system
        self.corrupt_files = 0  # currency
        self.items = set()  # e.g., {'br3achr'}

    def clearance_name(self):
        if self.clearance == 6:
            return "O5"
        if self.clearance >= 7:
            return "O5-X"
        return f"Level {self.clearance}"

    def next_required_key(self):
        mapping = {
            0: "L1",
            1: "L2",
            2: "L3",
            3: "L4",
            4: "L5",
            5: "O5",
            6: "OMEGA",  # Optional, for O5-X
        }
        return mapping.get(self.clearance)


class FoundationTerminal:
    def __init__(self):
        self.state = GameState()
        self.repo = content.Repository()
        self.rng = random.Random()
        # Optional GUI hooks
        self.on_cheat = None
        self.on_suspicion_changed = None  # callable(level:int)
        self.on_hack = None  # callable(engine, text:str, time_limit:float) -> bool
        self.on_glitch_minigame = None  # callable(engine) -> int (awarded corrupt files)
        self.on_vendor = None  # callable(engine) -> None
        self.dialogue = self._load_dialogue()

    def _emit_suspicion(self):
        cb = getattr(self, 'on_suspicion_changed', None)
        if callable(cb):
            try:
                cb(self.state.suspicion)
            except Exception:
                pass

    def _set_suspicion(self, value: int):
        self.state.suspicion = max(0, min(100, int(value)))
        self._emit_suspicion()

    def _bump_suspicion(self, delta: int):
        self._set_suspicion(self.state.suspicion + int(delta))

    def _load_dialogue(self):
        try:
            import importlib.resources as ir
            with ir.files('foundation_terminal.data').joinpath('dialogue.json').open('r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {"default": {}, "by_file": {}}

    def _thought(self, line: str):
        # Prefix with tag and colorize so GUI can pick it out
        print(f"{ANSI_MAGENTA}[THOUGHT]{ANSI_RESET} {line}")

    def _say(self, kind: str, filename: str):
        # Disable inline dialogue foreshadowing on file pages
        return

    def _present_file_with_dialogue(self, f: dict, confirm: Optional[str] = None):
        # Present only raw file content (no preface/guard/inserts/after)
        print(f"== {f['path']}{f['filename']} ==")
        body = f.get('content', '')
        print(body)

    # --- Hack sentence generator ---
    def _hack_sentence(self) -> str:
        core = self.rng.choice([
            "INTRUSION DETECTED",
            "COUNTERMEASURE ACTIVE",
            "JANUS PROTOCOL STANDBY",
            "OMEGA-21 AUTH KEY PENDING",
            "SCiPNET NODE HARDENING",
            "MEMETIC FILTER ENABLED",
            "SEGMENTATION FAULT AVOIDED",
            "VEIL INTEGRITY CHECK",
            "SIGMA-9 TRIPWIRE",
            "z$*30zp",
        ])
        suffix = self.rng.choice([
            "// confirm",
            "// counter",
            "// isolate",
            "// purge",
            "// trace",
            "",
        ])
        deco = self.rng.choice(['', ' :: ', ' — ', ' | '])
        salt = ''.join(self.rng.choice('0123456789ABCDEF') for _ in range(self.rng.randint(2, 6)))
        maybe_hex = self.rng.choice(['', f" [{salt}]", f" <{salt}>"])
        s = f"{core}{deco}{suffix}{maybe_hex}".strip()
        # Occasionally change case or insert spaces
        mode = self.rng.randint(0, 4)
        if mode == 1:
            s = s.lower()
        elif mode == 2:
            s = s.upper()
        elif mode == 3:
            s = ' '.join(list(s))  # spaced letters
        return s

    def _maybe_trigger_hack(self):
        if self.state.suspicion < 70:
            return
        # Generate a sentence and compute time limit (shrinks with clearance; >=7s)
        text = self._hack_sentence()
        base = 16 - self.state.clearance * 2
        # add small jitter so it varies slightly
        base += self.rng.randint(-1, 2)
        time_limit = max(7, base)
        cb = getattr(self, 'on_hack', None)
        success = None
        if callable(cb):
            try:
                success = cb(self, text, time_limit)
            except Exception:
                success = None
        if success is None:
            # CLI fallback
            success = self._hack_cli(text, time_limit)
        if success:
            print(f"{ANSI_GREEN}Hack averted.{ANSI_RESET}")
            self._bump_suspicion(-30)
        else:
            print(f"{ANSI_RED}Hack succeeded. System instability increased.{ANSI_RESET}")
            self._bump_suspicion(+15)

    def _hack_cli(self, text: str, time_limit: float) -> bool:
        print(f"{ANSI_RED}[HACK]{ANSI_RESET} Type the following within {time_limit:.0f}s:")
        print(text)
        print("> ", end="", flush=True)
        start = time.monotonic()
        try:
            line = sys.stdin.readline().rstrip("\n")
        except Exception:
            return False
        dt = time.monotonic() - start
        return line == text and dt <= time_limit

    def run(self):
        self._clear_screen()
        print(banner())
        while True:
            g = glitch_line()
            if g:
                print(g)
            try:
                raw = input(f"{ANSI_CYAN}{self.state.clearance_name()}{ANSI_RESET} {self.state.cwd} > ")
            except (KeyboardInterrupt, EOFError):
                print("\nDisconnecting.")
                break
            cmd = raw.strip()
            if not cmd:
                continue
            if cmd.lower() in ("exit", "quit", "logout", "disconnect"):
                print("Session terminated.")
                break
            handled = self.handle_command(cmd)
            if not handled:
                print(f"Unknown command. Type 'help'.")

    def _clear_screen(self):
        # ANSI clear screen and move cursor home
        print("\033[2J\033[H", end="")

    def handle_command(self, cmd: str) -> bool:
        parts = cmd.split()
        base = parts[0].lower()
        args = parts[1:]

        if cmd.lower() == "help":
            self.cmd_help()
            return True
        if base == "ls":
            path = ' '.join(args) if args else self.state.cwd
            self.cmd_ls(path)
            return True
        if base == "cd":
            path = ' '.join(args) if args else "/"
            self.cmd_cd(path)
            return True
        if base == "pwd":
            print(self.state.cwd)
            return True
        if base == "cat":
            if not args:
                print("Usage: cat <path or filename>")
            else:
                self.cmd_cat(' '.join(args))
            return True
        if base == "open":
            if not args:
                print("Usage: open <path or filename>")
            else:
                self.cmd_open(' '.join(args))
            return True
        if base == "breach":
            # Use the Br3achr item on a file to see alternate content
            if not args:
                print("Usage: breach <file>")
            else:
                self.cmd_breach(' '.join(args))
            return True
        if base == "vendor":
            self.cmd_vendor()
            return True
        if base == "glitch":
            self.cmd_glitch()
            return True
        if base == "solve":
            if not args:
                print("Usage: solve <answer>")
            else:
                self.cmd_solve(' '.join(args))
            return True
        if base == "clearance":
            if args and args[0].lower() == "upgrade":
                self.cmd_clearance_upgrade()
            else:
                self.cmd_clearance()
            return True
        if base == "scan":
            self.cmd_scan()
            return True
        if base == "status" or base == "whoami":
            self.cmd_status()
            return True
        if base in ("clear", "cls"):
            self._clear_screen()
            print(banner())
            return True
        if base == "version":
            print(f"SCiPNET {__version__}")
            return True
        if base == "cheat":
            self.cmd_cheat(args)
            return True
        if cmd.lower().strip() == "unlock ouroboros":
            self.cmd_ouroboros()
            return True
        return False

    # Commands
    def cmd_help(self):
        print("Available commands:")
        print("  help                         - Show this help")
        print("  ls [path]                    - List directories/files")
        print("  cd [path]                    - Change directory")
        print("  pwd                          - Print working directory")
        print("  cat <file>                   - View file (if permitted)")
        print("  open <file>                  - Open a file's puzzle (if any)")
        print("  solve <answer>               - Submit an answer to the active puzzle")
        print("  clearance                    - Show current clearance and next requirement")
        print("  clearance upgrade            - Convert keys to clearance increase")
        print("  scan                         - List accessible unsolved puzzles (breach-ready flagged)")
        print("  status                       - Show keys and solved count")
        print("  glitch                       - Open the glitch fragment (requires vendor access token)")
        print("  vendor                       - Visit SCP-404-V (shop)")
        print("  breach <file>                - Use Br3achr to view alternate content (requires Br3achr)")
        print("  clear / cls                  - Clear screen")
        print("  version                      - Show app version")
        print("  cheat [level N|suspicion|menu] - Testing tools")
        print("  exit                         - Disconnect")

    def cmd_ls(self, path):
        path = self.repo.normalize_path(path, self.state.cwd)
        items = self.repo.list_contents(self.state.clearance, path)
        if items is None:
            print("Directory not found or not accessible.")
            return
        print("Directories:")
        for d in sorted(items['dirs']):
            print(f"  {d}/")
        print("Files:")
        for f in sorted(items['files'], key=lambda x: x['filename'].lower()):
            print(f"  {f['filename']}")

    def cmd_cd(self, path):
        newp = self.repo.normalize_path(path, self.state.cwd)
        if self.repo.dir_exists(self.state.clearance, newp):
            self.state.cwd = newp
        else:
            print("No such directory or insufficient clearance.")

    def _resolve_file(self, spec):
        # Accept absolute path or basename in cwd
        f, err = self.repo.find_file(self.state.clearance, spec, self.state.cwd)
        if err:
            print(err)
            return None
        return f

    def cmd_cat(self, spec):
        f = self._resolve_file(spec)
        if not f:
            return
        # Enforce item-gated access if required
        req_item = f.get('requires_item')
        if req_item and req_item not in self.state.items:
            print(f"ACCESS DENIED: Access token required ({req_item}). Obtain it from the Vendor.")
            return
        # Clear screen so only this file displays
        self._clear_screen()
        if f.get('puzzle') and f['id'] not in self.state.solved:
            print(f"{ANSI_YELLOW}REDACTED{ANSI_RESET}. Solve the file's puzzle.")
            return
        self._say('on_cat', f['filename'])
        print(self.repo.render_file_content(f, solved=True))

    def cmd_open(self, spec):
        # Allow confirmation token: open <file> y
        confirm = None
        name = spec
        toks = spec.split()
        if len(toks) >= 2 and toks[-1].lower() in ("y", "yes", "n", "no"):
            confirm = toks[-1]
            name = ' '.join(toks[:-1])
        f = self._resolve_file(name)
        if not f:
            return
        # Enforce item-gated access (except for vendor)
        if f.get('id') != 'vendor':
            req_item = f.get('requires_item')
            if req_item and req_item not in self.state.items:
                print(f"ACCESS DENIED: Access token required ({req_item}). Obtain it from the Vendor.")
                return
        # Clear screen so only this file/puzzle session displays
        self._clear_screen()
        pdef = f.get('puzzle')
        if not pdef:
            # No puzzle: show file with dialogue presentation if available
            self._say('on_open', f['filename'])
            # Redirect: if this is the vendor file, open vendor UI instead
            if f['id'] == 'vendor':
                if callable(self.on_vendor):
                    self.on_vendor(self)
                else:
                    self.cmd_vendor()
                return
            self._present_file_with_dialogue(f, confirm=confirm)
            return
        # Intercept special GUI-driven glitch flow
        if pdef.get('type') == 'glitch_flow':
            # Prefer GUI hook
            cb = getattr(self, 'on_glitch_minigame', None)
            if callable(cb):
                try:
                    reward = int(cb(self))
                except Exception as ex:
                    print(f"Glitch repair failed: {ex}")
                    reward = 0
                if reward > 0:
                    self.state.corrupt_files += reward
                    print(f"Recovered {reward} corrupt files. Total: {self.state.corrupt_files}")
                return
            print("Interactive repair not available in CLI. Use the GUI to attempt this glitch.")
            return
        puzzle = build_puzzle(f['id'], pdef)
        self.state.active_puzzle_id = f['id']
        self._say('on_open', f['filename'])
        print(f"Opening puzzle in {f['filename']}\n")
        # Special instruction for Level1 gate
        if f['id'] == 'l1-gate':
            print("Gateway requires sub-keys L1-1 and L1-2. Then submit: READY FOR DUTY")
            if {'L1-1', 'L1-2'}.issubset(self.state.subkeys):
                print(f"Sub-keys detected: {ANSI_GREEN}OK{ANSI_RESET}")
            else:
                missing = {'L1-1', 'L1-2'} - set(self.state.subkeys)
                print(f"Missing sub-keys: {', '.join(sorted(missing))}")
        elif f['id'] == 'l2-gate':
            req = {'L2-1', 'L2-2'}
            print("LEVEL 2 GATE: submit JANUS AUTHORIZED when sub-keys L2-1 and L2-2 are present.")
            if req.issubset(self.state.subkeys):
                print(f"Sub-keys detected: {ANSI_GREEN}OK{ANSI_RESET}")
            else:
                print(f"Missing: {', '.join(sorted(req - set(self.state.subkeys)))}")
        else:
            self._say('on_puzzle', f['filename'])
            print(puzzle.prompt())
        print(f"\nSubmit with: solve <answer>")

    def cmd_solve(self, answer):
        if not self.state.active_puzzle_id:
            print("No active puzzle. Use 'open <file>' first.")
            return
        f = self.repo.find_file_by_id(self.state.active_puzzle_id)

        # Special handling: Level1 gateway minting L1 from sub-keys
        if f['id'] == 'l1-gate':
            req_subs = {'L1-1', 'L1-2'}
            if not req_subs.issubset(self.state.subkeys):
                missing = ', '.join(sorted(req_subs - set(self.state.subkeys)))
                print(f"Missing required sub-keys: {missing}")
                self._bump_suspicion(+6)
                self._maybe_trigger_hack()
                return
            if answer.strip().upper() != 'READY FOR DUTY':
                print("Incorrect passphrase.")
                self._bump_suspicion(+8)
                self._maybe_trigger_hack()
                return
            # Mint L1
            self.state.keys.add('L1')
            self.state.solved.add(f['id'])
            self.state.active_puzzle_id = None
            print(f"Credentials validated. Minted KEY: {ANSI_YELLOW}L1{ANSI_RESET}")
            print("Proceed with 'clearance upgrade'.")
            return
        if f['id'] == 'l2-gate':
            req_subs = {'L2-1', 'L2-2'}
            if not req_subs.issubset(self.state.subkeys):
                missing = ', '.join(sorted(req_subs - set(self.state.subkeys)))
                print(f"Missing required sub-keys: {missing}")
                self._bump_suspicion(+6)
                self._maybe_trigger_hack()
                return
            if answer.strip().upper() != 'JANUS AUTHORIZED':
                print("Incorrect passphrase.")
                self._bump_suspicion(+8)
                self._maybe_trigger_hack()
                return
            # Mint L2
            self.state.keys.add('L2')
            self.state.solved.add(f['id'])
            self.state.active_puzzle_id = None
            print(f"Credentials validated. Minted KEY: {ANSI_YELLOW}L2{ANSI_RESET}")
            print("Proceed with 'clearance upgrade'.")
            return

        puzzle = build_puzzle(f['id'], f['puzzle'])
        ok, msg, reward = puzzle.check(answer)
        print(msg)
        if ok:
            self.state.solved.add(f['id'])
            self.state.active_puzzle_id = None
            # Rewards
            if reward.get('key'):
                key = reward['key']
                self.state.keys.add(key)
                print(f"Obtained KEY: {ANSI_YELLOW}{key}{ANSI_RESET}")
            # Handle subkey(s)
            if reward.get('subkey'):
                sk = reward['subkey']
                self.state.subkeys.add(sk)
                print(f"Obtained SUB-KEY: {ANSI_YELLOW}{sk}{ANSI_RESET}")
            if isinstance(reward.get('subkeys'), (list, tuple, set)):
                for sk in reward['subkeys']:
                    self.state.subkeys.add(sk)
                    print(f"Obtained SUB-KEY: {ANSI_YELLOW}{sk}{ANSI_RESET}")
            if reward.get('clearance') is not None:
                prev = self.state.clearance
                self.state.clearance = max(self.state.clearance, reward['clearance'])
                if self.state.clearance != prev:
                    print(f"Clearance upgraded to {ANSI_GREEN}{self.state.clearance_name()}{ANSI_RESET}")
                    self.repo.on_clearance_change(self.state.clearance)
            # Currency reward
            if isinstance(reward.get('corrupt_files'), int) and reward['corrupt_files'] > 0:
                self.state.corrupt_files += reward['corrupt_files']
                print(f"Recovered {reward['corrupt_files']} corrupt files. Total: {self.state.corrupt_files}")
            # Auto messages
            print("You may now 'cat' the file to view its contents.")
        else:
            # Failed attempt bumps threat and may trigger hack
            self._bump_suspicion(+8)
            self._maybe_trigger_hack()

    def cmd_clearance(self):
        print(f"Current clearance: {ANSI_GREEN}{self.state.clearance_name()}{ANSI_RESET}")
        req = self.state.next_required_key()
        if req:
            have = req in self.state.keys
            status = "ready" if have else "missing"
            print(f"Next upgrade requires KEY: {req} ({status})")
        else:
            print("Maximum clearance reached or special procedure required.")

    def cmd_clearance_upgrade(self):
        req = self.state.next_required_key()
        if not req:
            print("No further standard upgrades available.")
            return
        if req not in self.state.keys:
            print(f"Missing required key: {req}")
            return
        self.state.keys.remove(req)
        self.state.clearance += 1
        print(f"Clearance upgraded to {ANSI_GREEN}{self.state.clearance_name()}{ANSI_RESET}")
        self.repo.on_clearance_change(self.state.clearance)

    def cmd_scan(self):
        files = self.repo.list_puzzle_files(self.state.clearance)
        if not files:
            print("No accessible puzzles found.")
            return
        print("Accessible puzzles:")
        for f in files:
            status = "SOLVED" if f['id'] in self.state.solved else "UNSOLVED"
            breachable = bool(f.get('breach_alt'))
            if breachable:
                tag = "BREACHABLE (ready)" if 'br3achr' in self.state.items else "BREACHABLE (need Br3achr)"
            else:
                tag = ""
            extra = f"  [{tag}]" if tag else ""
            print(f"  {f['path']}{f['filename']} - {status}{extra}")
            # Add an easy-to-copy filename hint
            print(f"    name: {f['filename']}")

    def cmd_breach(self, spec: str):
        f = self._resolve_file(spec)
        if not f:
            return
        if 'br3achr' not in self.state.items:
            print("Item required: Br3achr. Purchase from the Vendor.")
            return
        alt = f.get('breach_alt')
        if not alt:
            print("This file has no alternate layer to breach.")
            return
        self._clear_screen()
        print(f"== {f['path']}{f['filename']} :: BREACHED ==")
        print(alt)
        # Small suspicion bump for using breach
        self._bump_suspicion(+3)

    def cmd_vendor(self):
        cb = getattr(self, 'on_vendor', None)
        if callable(cb):
            try:
                cb(self)
                return
            except Exception as ex:
                print(f"Vendor unavailable: {ex}")
        # CLI fallback shop loop
        print("SCP-404-V :: The Vendor")
        while True:
            print(f"Corrupt files: {self.state.corrupt_files} | Threat: {self.state.suspicion}% | Items: {', '.join(sorted(self.state.items)) or '(none)'}")
            print("1) Buy Hint (3)  2) Buy Br3achr (8)  3) Purge Static (2)  4) Ask about Glitch (free)  0) Exit")
            try:
                sel = input("> ").strip()
            except (KeyboardInterrupt, EOFError):
                print()
                break
            if sel == '0' or sel.lower() in ("exit","q","quit"):
                break
            if sel == '1':
                name = input("File name: ").strip()
                f = self.repo.find_file_by_name(name)
                if not f or not f.get('puzzle'):
                    print("[Vendor] That file holds no puzzle.")
                    continue
                if self.state.corrupt_files < 3:
                    print("[Vendor] Not enough fragments.")
                    continue
                from .puzzles import describe_puzzle
                self.state.corrupt_files -= 3
                desc = describe_puzzle(f['puzzle'])
                print("[Hint] " + (desc.get('how') or 'No hint metadata.'))
            elif sel == '2':
                if self.state.corrupt_files < 8:
                    print("[Vendor] You lack the noise.")
                    continue
                self.state.corrupt_files -= 8
                self.state.items.add('br3achr')
                print("[Vendor] Br3achr bound to your session. Use: breach <file>.")
            elif sel == '3':
                if self.state.corrupt_files < 2:
                    print("[Vendor] Bring more shards.")
                    continue
                self.state.corrupt_files -= 2
                self._bump_suspicion(-2)
                print("[Vendor] The static fades.")
            elif sel == '4':
                if 'glitch-key' in self.state.items:
                    print("[Vendor] You already carry the token.")
                else:
                    print("[Vendor] A glitch is a corrupted file the Foundation failed to erase. Help me collect shards; I help you proceed.")
                    self.state.items.add('glitch-key')
                    print("[Vendor] Access token granted. File is 'glitch.dat'. Use: glitch or open glitch.dat")
            else:
                print("Choose 1, 2, 3, 4, or 0 to exit.")

    def cmd_glitch(self):
        target = self.repo.find_file_by_name('glitch.dat')
        if not target:
            print("Glitch fragment not present.")
            return
        self.cmd_open(f"{target['path']}{target['filename']}")
