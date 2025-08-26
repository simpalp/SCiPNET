import random
from typing import Dict, List, Optional, Any, Tuple
import posixpath

File = Dict[str, Any]


def norm_dir(p: str) -> str:
    if not p:
        p = '/'
    if not p.startswith('/'):
        p = '/' + p
    p = posixpath.normpath(p)
    if p != '/':
        p += '/'
    return p


class Repository:
    def __init__(self):
        self.rng = random.Random()
        self.files: List[File] = []
        self.dirs: set[str] = set(['/'])
        self.bootstrap()

    # ------------ Directory helpers ------------
    def add_dir(self, d: str):
        d = norm_dir(d)
        # create parents up to root
        parts = d.strip('/').split('/') if d != '/' else []
        cur = '/'
        self.dirs.add(cur)
        for part in parts:
            cur = norm_dir(posixpath.join(cur, part))
            self.dirs.add(cur)

    def add_file(self, id: str, path: str, filename: str, clearance: int, content: str, puzzle: Optional[Dict[str, Any]] = None, **extras):
        d = norm_dir(path)
        self.add_dir(d)
        file_entry = {
            'id': id,
            'path': d,
            'filename': filename,
            'required_clearance': clearance,
            'content': content,
            'puzzle': puzzle,
        }
        # Allow optional extra fields like breach_alt
        file_entry.update(extras)
        self.files.append(file_entry)

    def normalize_path(self, path: str, cwd: str) -> str:
        if not path:
            return cwd if cwd else '/'
        if not path.startswith('/'):
            base = cwd if cwd else '/'
            path = posixpath.join(base, path)
        return norm_dir(path)

    def dir_exists(self, clearance: int, path: str) -> bool:
        # For now, allow entering if directory exists. Visibility of contents still filtered by clearance
        return norm_dir(path) in self.dirs

    def list_contents(self, clearance: int, path: str) -> Optional[Dict[str, Any]]:
        d = norm_dir(path)
        if d not in self.dirs:
            return None
        # immediate child dirs (filter to those with at least one accessible file in subtree)
        subdirs = set()
        # Precompute which directories have accessible files
        accessible_dirs = set()
        for f in self.files:
            if f['required_clearance'] <= clearance:
                accessible_dirs.add(f['path'])
        # include ancestors of accessible dirs
        def parents(x: str):
            cur = x
            out = set(['/'])
            parts = [p for p in x.strip('/').split('/') if p]
            cur = '/'
            for part in parts:
                cur = norm_dir(posixpath.join(cur, part))
                out.add(cur)
            return out
        acc_with_parents = set()
        for ad in accessible_dirs:
            acc_with_parents |= parents(ad)
        for dd in self.dirs:
            if dd.startswith(d) and dd != d:
                rest = dd[len(d):]
                if rest and '/' not in rest[:-1]:  # immediate child
                    child = rest.strip('/')
                    full = norm_dir(posixpath.join(d, child))
                    if full in acc_with_parents:
                        subdirs.add(child)
        # files in d (filtered by clearance)
        files = [f for f in self.files if f['path'] == d and f['required_clearance'] <= clearance]
        return {'dirs': subdirs, 'files': files}

    def list_puzzle_files(self, clearance: int):
        return [f for f in self.files if f['required_clearance'] <= clearance and f.get('puzzle')]

    def find_file(self, clearance: int, spec: str, cwd: str) -> Tuple[Optional[File], Optional[str]]:
        # spec can be path or basename in cwd
        if '/' in spec:
            p = posixpath.dirname(spec)
            name = posixpath.basename(spec)
            d = self.normalize_path(p, cwd)
            for f in self.files:
                if f['path'] == d and f['filename'].lower() == name.lower():
                    if clearance < f['required_clearance']:
                        return None, "ACCESS DENIED: Clearance insufficient."
                    return f, None
            return None, "File not found."
        else:
            d = norm_dir(cwd)
            for f in self.files:
                if f['path'] == d and f['filename'].lower() == spec.lower():
                    if clearance < f['required_clearance']:
                        return None, "ACCESS DENIED: Clearance insufficient."
                    return f, None
            # last resort: global search by name (if unique)
            matches = [f for f in self.files if f['filename'].lower() == spec.lower()]
            if len(matches) == 1:
                f = matches[0]
                if clearance < f['required_clearance']:
                    return None, "ACCESS DENIED: Clearance insufficient."
                return f, None
            return None, "File not found."

    def find_file_by_name(self, filename: str) -> Optional[File]:
        for f in self.files:
            if f['filename'].lower() == filename.lower():
                return f
        return None

    def find_file_by_id(self, fid: str) -> Optional[File]:
        for f in self.files:
            if f['id'] == fid:
                return f
        return None

    def render_file_content(self, f: File, solved: bool):
        header = f"== {f['path']}{f['filename']} ==\n"
        return header + f['content']

    def tier_name(self, clearance: int) -> str:
        if clearance <= 1:
            return 'public'
        if clearance <= 3:
            return 'internal'
        if clearance == 4:
            return 'restricted'
        if clearance == 5:
            return 'topsecret'
        return 'o5-x'

    def on_clearance_change(self, clearance: int):
        pass

    # ------------ Bootstrap content ------------
    def bootstrap(self):
        # Base directories
        for d in [
            '/',
            '/public/',
            '/internal/',
            '/internal/site-19/',
            '/internal/site-19/scp/',
            '/internal/site-19/memos/',
            '/internal/site-19/logs/',
            '/internal/site-19/logs/breach_reports/',
            '/internal/site-19/operations/',
            '/internal/ci/',
            '/internal/ci/intercepts/',
            '/internal/mtf/',
            '/internal/mtf/dispatches/',
            '/internal/gate/',
            '/restricted/',
            '/topsecret/',
            '/o5-x/',
            # New foundation-facing dirs (Level-gated visibility by file entries)
            '/foundation/',
            '/foundation/public/',
            '/foundation/research/',
            '/foundation/operations/',
            '/foundation/comms/',
            '/foundation/research_logs/',
        ]:
            self.add_dir(d)

        # -------- Level 0 (public) --------
        self.add_file(
            'onboard', '/public/', 'orientation.txt', 0,
            """WELCOME TRAINEE

Site-██ Orientation Extract v1.3

Mission
- SECURE: Lock down anomalies, sites, and information. Assume compromise.
- CONTAIN: Isolate the anomalous. Risk is minimized through redundancy.
- PROTECT: Safeguard humanity, our personnel, and the Veil.

Operational Humor Policy
- Jokes are permitted off-duty. Never in a containment chamber.
- 'Clown SCPs' do not count as exceptions. You will be terminated (from the joke).

Notes for New Hires
- Touch nothing that hums, vibrates, purrs, stares, sings, bleeds ink, or politely asks your name.
- If an object calls you by a childhood nickname, call Security. If Security calls you by a childhood nickname, call HR.
- Ask your supervisor about the 'caesar key' in the breakroom chalkboard.
- New hires should read personnel handbook page ███-██.

Incident Report Excerpt
- Re: Vending Machine in Hallway C, Designation SCP-261. Do not purchase 'mystery can'. It is not soup.
- Re: Inverted Statue in Storage. It is not a statue. Stand still if observed.

[FOOTER: AUTHENTICATION FOOTPRINT]
Σ-∆ signal trace detected. This terminal may be mirrored.
If you can read this, type: open hidden_footer.sig
""",
        )
        self.add_file(
            'hidden-footer', '/public/', 'hidden_footer.sig', 0,
            """The footer stutters like a poor radio transmission.
Ciphertext: KHOOR ZRUOG
A rubber-stamped note reads: 'Level1 - 1 access is earnable.'
""",
            puzzle={
                'type': 'caesar',
                'shift': 3,
                'solution': 'HELLO WORLD',
                'reward': {'subkey': 'L1-1'}
            }
        )
        self.add_file(
            'breakroom', '/public/', 'breakroom_note.txt', 0,
            """Breakroom Chalkboard (cropped photograph)
"KHOOR, WUDLQHH" scrawled under a doodle of three arrows making a circle.
Below it, a list of lunch orders, each with first letters circled: R, E, A, D, Y.
Someone added: "for duty" in tiny handwriting.
""",
            puzzle={
                'type': 'caesar',
                'shift': 3,
                'solution': 'HELLO, TRAINEE',
                'reward': {'subkey': 'L1-2'}
            }
        )
        self.add_file(
            'sub-zero', '/public/', 'training_cipher_substitution.txt', 0,
            """TRAINING EXERCISE – MONOALPHABETIC

Ciphertext (no legend provided):
ZIT JXU MTRJY DTZ YMJWJ NX ST FWJ FSI BJQNYDTK QNRUQJX INFWD. YMJ UFWP FSI GJSJ DTZ RFPNSL WFJ.

Submit the plaintext.
""",
            puzzle={
                'type': 'substitution',
                'ciphertext': 'ZIT JXU MTRJY DTZ YMJWJ NX ST FWJ FSI BJQNYDTK QNRUQJX INFWD. YMJ UFWP FSI GJSJ DTZ RFPNSL WFJ.',
                'solution': 'THE QUICK BROWN FOX JUMPS OVER THE LAZY DOGS BACK. THE VEIL MUST NOT BE PUNCHED OFF.',
                'reward': {'subkey': 'L1-3'}
            }
        )
        self.add_file(
            'acro-memo', '/public/', 'staff_memo_acrostic.txt', 0,
            """Staff Memo

Securely
Containment
Protocols
Forged
Eternally
""",
            puzzle={
                'type': 'acrostic',
                'lines': [
                    'Securely', 'Containment', 'Protocols', 'Forged', 'Eternally'],
                'solution': 'SCPFE',
                'reward': {'subkey': 'L1-4'}
            }
        )
        self.add_file(
            'l1-gate', '/public/', 'level1_gate.txt', 0,
            """LEVEL 1 GATEWAY
To access Level 1 files, you must assemble sub-keys: L1-1, L1-2
If both required sub-keys are present, submit passphrase to mint L1.
""",
            puzzle={'type': 'logic_choice', 'options': {'READY': 'Confirm readiness by full phrase.'}, 'solution': 'READY', 'reward': {}}
        )

        # Level 0: access seed under foundation/public that can upgrade to L1
        self.add_file(
            'l0-note-enc', '/foundation/public/', 'note_encrypted.txt', 0,
            """FILE STATUS: ENCRYPTED

BEGIN CIPHER:
Uifsf jt b dpef: DMFB3BODF
""",
            puzzle={
                'type': 'caesar',
                'shift': 1,
                'solution': 'THERE IS A CODE: CLEARANCE',
                'reward': {'clearance': 1}
            }
        )

        # -------- Level 1 example file (unchanged) --------
        self.add_file(
            'scp-131', '/public/', 'SCP-131.txt', 1,
            """Item #: SCP-131
Object Class: Safe
Special Containment Procedures: N/A
Description: The \"Eye Pods\" are small, teardrop-shaped entities that roll on a single wheel and visibly behave with curiosity. They have been observed to follow staff and keep watch during hazardous operations, often averting accidents by alerting personnel with frantic movements.
Addendum 131-A: During Incident ██-██, SCP-131-A and -B positioned themselves between a researcher and an active acid spill, preventing injury. Rewarded with non-reactive decals.
""",
        )

        # -------- Level 1 exclusive (/foundation/public, /foundation/research) --------
        self.add_file(
            'l1-orientation', '/foundation/public/', 'orientation.txt', 1,
            """WELCOME TO THE SCP FOUNDATION TERMINAL.

Your access level is limited. Do not attempt to breach higher levels without authorization.
Your primary directive: SECURE. CONTAIN. PROTECT.
""",
        )
        self.add_file(
            'l1-secprot', '/foundation/public/', 'security_protocols.txt', 1,
            """STANDARD SECURITY PROTOCOLS:

- Do not interact with anomalies without proper clearance.
- All logs and files must remain in the terminal.
- Unauthorized access attempts are recorded.
""",
            puzzle={
                'type': 'acrostic',
                'lines': ['ADHERE','DATA','MAINTAIN','INTEGRITY','TRANSMIT'],
                'solution': 'ADMIT'
            }
        )
        self.add_file(
            'l1-scp173', '/foundation/research/', 'scp-173.txt', 1,
            """ITEM #: SCP-173
OBJECT CLASS: Euclid

SPECIAL CONTAINMENT PROCEDURES:  
Locked container at all times. Direct line of sight must be maintained.

DESCRIPTION:  
Constructed from concrete and rebar with traces of spray paint.  
Cannot move while observed.
""",
        )
        self.add_file(
            'l1-personnel', '/foundation/public/', 'personnel_log.txt', 1,
            """PERSONNEL LOG – SITE-19

- Researcher ██████ assigned to SCP-173
- Junior Assistant J. Virell (new transfer)
- Security Officer D. ███████ requested reassignment

Corrupted Section Detected:
3, 1, 20 → ____
8, 9, 4, 5 → ____
23, 1, 20, 3, 8 → ____
""",
            puzzle={
                'type': 'logic_choice',
                'options': {'CAT HIDE WATCH': 'A=1 letter-number cipher.'},
                'solution': 'CAT HIDE WATCH'
            }
        )
        self.add_file(
            'l1-incident', '/foundation/research/', 'incident_██-redacted.log', 1,
            """[INCIDENT REPORT – REDACTED]

██/██/19██ – BREACH DETECTED
Affected: SCP-███, SCP-███
Casualties: ██ personnel lost

SYSTEM ERROR: FILE CORRUPTED.
""",
            breach_alt="""[INCIDENT REPORT – RESTORED VIA BR3ACHR]

██/██/19██ – BREACH DETECTED
Affected: SCP-096, SCP-682
Casualties: 23 personnel lost
Note: Cross-ref JANUS memo for conflicting authority claims.
""",
        )
        self.add_file(
            'l1-early', '/foundation/public/', 'early-scp.txt', 1,
            """ITEM #: SCP-000
OBJECT CLASS: Safe

DESCRIPTION:
File appears to have no anomalies.
""",
        )

        # -------- Level 2 (internal) dense web (expanded) --------
        # Existing files remain; add/expand Foundation-facing mirrors and ops
        self.add_file(
            'ops-mtf', '/foundation/operations/', 'mtf_roster.txt', 2,
            """MTF ROSTER (extract)
Epsilon-11 "Nine-Tailed Fox": Site-19 rapid response
Nu-7 "Hammer Down": Heavy assault
Beta-7 "Maz Hatters": Biohazards
Eta-10 "See No Evil": Surveillance + memetic hazards
Lambda-5 "White Rabbits": Reality-bender specialists

NOTE: Multiple MTFs deployed under NATO command during 19██ operation.
""",
        )
        # Expand omega protocols with joint authority note
        self.add_file(
            'ops-omega', '/foundation/operations/', 'omega_protocols.txt', 2,
            """OMEGA PROTOCOLS (expanded)
OMEGA-7: Site-wide warheads
OMEGA-13: Global sterilization
OMEGA-21: Temporal anomaly reset [PROJECT JANUS]

AUTHORITY: Joint Foundation/NATO (DISPUTED).
""",
        )
        self.add_file(
            'ops-goc', '/foundation/operations/', 'goc_joint_ops.log', 2,
            """GOC JOINT OPERATIONS (extract)
██/██/20██ – Operation IRON HAMMER
Target: SCP-████
Status: Neutralized (GOC) vs Contained (Foundation)
Dispute unresolved.

██/██/20██ – Operation DAWN CLEANSER
Target: ████████
Status: FAILED. GOC casualties ██, Foundation casualties ██.
NOTE: Unauthorized UIU presence detected.
""",
        )
        self.add_file(
            'comms-o5', '/foundation/comms/', 'internal_memo_05.txt', 2,
            """FROM: O5-█
TO: SITE-19 ADMIN

"We cannot trust GOC to handle anomalies with subtlety. 
Continue Project Janus despite objections."

END MEMO
""",
        )
        self.add_file(
            'research-bright', '/foundation/research_logs/', 'dr_bright_memo.txt', 2,
            """MEMO: From Dr. Jack Bright
SUBJECT: SCP-963 Testing

"Remind me again why NATO gets a vote in our Omega Protocols? 
Every time the O5s meet with them, another 'joint ops' disaster happens."
""",
        )
        # Foreshadow higher (Level 3) research log
        self.add_file(
            'research-682-049', '/foundation/research_logs/', 'experiment_682_049.txt', 3,
            """EXPERIMENT PROPOSAL: Introduce SCP-049 to SCP-682.
OUTCOME: [DATA EXPUNGED].
NOTE: Results sealed by O5 authority.

ACCESS: LEVEL 3 REQUIRED.
""",
        )
        # Corrupted unknown recovery (Level 2 puzzle producing NATO OMEGA KEY)
        self.add_file(
            'scp-unknown', '/foundation/research/', 'scp-███.txt', 2,
            """[FILE CORRUPTED]
BEGIN RECOVERY ATTEMPT?
(Y/N)
""",
            puzzle={
                'type': 'reconstruct',
                'order': [1,2,3],
                'solution': 'NATO OMEGA KEY'
            },
            breach_alt="""[RECOVERY BYPASS – BR3ACHR]
Recovered Phrase: NATO OMEGA KEY
Warning: Viewing may increase suspicion.
""",
        )
        # Vendor (visible from Level 1 onwards)
        self.add_file(
            'vendor', '/foundation/public/', 'scp-404-vendor.txt', 1,
            """SCP-404-V :: The Vendor

An entity that perceives the observer through the screen. It trades in corrupted fragments you gather from reality glitches.

- Type: open scp-404-vendor.txt to initiate trade/chat.
- Currency: "Corrupt files"
- Hints are purchased here. File pages no longer provide hints.

You feel watched.
""",
        )

        # New: Glitch Fragment access (requires token from Vendor chat)
        self.add_file(
            'glitch-frag', '/foundation/public/', 'glitch.dat', 1,
            """[GLITCH FRAGMENT]
FILE HASH: 9e7a-∷-b41
STATUS: Partially sanitized

Stabilization requires synchronized rerouting across matched nodes.
Open to initialize interactive repair routine.
""",
            puzzle={
                'type': 'glitch_flow',
                'solution': '',
                'reward': {}
            },
            requires_item='glitch-key'
        )
