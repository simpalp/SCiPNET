from typing import Dict, Tuple, Any


def build_puzzle(fid: str, spec: Dict[str, Any]):
    typ = spec.get('type')
    if typ == 'caesar':
        return CaesarPuzzle(fid, spec)
    if typ == 'vigenere':
        return VigenerePuzzle(fid, spec)
    if typ == 'logic_choice':
        return LogicChoicePuzzle(fid, spec)
    if typ == 'reconstruct':
        return ReconstructPuzzle(fid, spec)
    if typ == 'substitution':
        return SubstitutionPuzzle(fid, spec)
    if typ == 'acrostic':
        return AcrosticPuzzle(fid, spec)
    return NullPuzzle(fid, spec)


def describe_puzzle(spec: Dict[str, Any]) -> Dict[str, Any]:
    typ = spec.get('type')
    if typ == 'caesar':
        return {
            'type': 'Caesar cipher',
            'how': "Shift letters by the opposite of the given shift.",
            'solution': spec.get('solution', '')
        }
    if typ == 'vigenere':
        return {
            'type': 'Vigenère cipher',
            'how': f"Use keyword '{spec.get('key','').upper()}' to decrypt.",
            'solution': spec.get('solution','')
        }
    if typ == 'substitution':
        legend = spec.get('map')
        how = "Frequency analysis and common patterns; apply provided legend if available."
        if legend:
            how += f" Legend entries: {', '.join([f'{k}->{v}' for k,v in legend.items()])}."
        return {'type':'Monoalphabetic substitution','how': how, 'solution': spec.get('solution','')}
    if typ == 'acrostic':
        return {'type':'Acrostic','how':'Take the first letter of each line (or specified pattern).', 'solution': spec.get('solution','')}
    if typ == 'logic_choice':
        return {'type':'Operational choice','how':'Choose the correct option based on doctrine.', 'solution': spec.get('solution','')}
    if typ == 'reconstruct':
        return {'type':'Reconstruction order','how':'Order the fragments by the intended indices/pattern.', 'solution': spec.get('solution','')}
    return {'type':'None','how':'No puzzle.', 'solution': ''}


class NullPuzzle:
    def __init__(self, fid, spec):
        self.fid = fid
        self.spec = spec

    def prompt(self) -> str:
        return "This file has no puzzle."

    def check(self, answer: str) -> Tuple[bool, str, Dict[str, Any]]:
        return False, "No puzzle here.", {}


class CaesarPuzzle:
    def __init__(self, fid, spec):
        self.fid = fid
        self.shift = int(spec.get('shift', 3))
        self.solution = spec.get('solution', '').strip().upper()
        self.reward = spec.get('reward', {})
        # Create simple ciphertext prompt
        self.plain = self.solution
        self.cipher = self._caesar(self.plain, self.shift)

    def _caesar(self, text, shift):
        out = []
        for ch in text:
            if 'A' <= ch <= 'Z':
                out.append(chr((ord(ch) - 65 + shift) % 26 + 65))
            else:
                out.append(ch)
        return ''.join(out)

    def prompt(self) -> str:
        return f"Caesar Cipher: shift={self.shift}\nCiphertext: {self.cipher}\nSubmit plaintext."

    def check(self, answer: str):
        ok = answer.strip().upper() == self.solution
        msg = "Decryption accepted." if ok else "Incorrect."
        return ok, msg, (self.reward if ok else {})


class VigenerePuzzle:
    def __init__(self, fid, spec):
        self.fid = fid
        self.key = ''.join([c for c in spec.get('key', '').upper() if c.isalpha()])
        self.solution = spec.get('solution', '').strip().upper()
        self.reward = spec.get('reward', {})
        self.cipher = self._vig_encrypt(self.solution, self.key)

    def _vig_encrypt(self, text, key):
        out = []
        ki = 0
        for ch in text:
            if 'A' <= ch <= 'Z':
                k = ord(key[ki % len(key)]) - 65
                out.append(chr((ord(ch) - 65 + k) % 26 + 65))
                ki += 1
            else:
                out.append(ch)
        return ''.join(out)

    def prompt(self) -> str:
        return f"Vigenère Cipher: key={self.key}\nCiphertext: {self.cipher}\nSubmit plaintext."

    def check(self, answer: str):
        ok = answer.strip().upper() == self.solution
        msg = "Decryption accepted." if ok else "Incorrect."
        return ok, msg, (self.reward if ok else {})


class LogicChoicePuzzle:
    def __init__(self, fid, spec):
        self.fid = fid
        self.options = spec.get('options', {})
        self.solution = spec.get('solution', '').strip().upper()
        self.reward = spec.get('reward', {})

    def prompt(self) -> str:
        # Do not reveal options or examples here; hints via vendor only
        return "Operational decision required. Submit your choice word."

    def check(self, answer: str):
        parts = answer.strip().split()
        choice = parts[0].upper() if parts else ''
        ok = choice == self.solution
        expl = self.options.get(choice, '')
        msg = ("Operational doctrine affirmed: " + expl) if ok else "Suboptimal choice."
        return ok, msg, (self.reward if ok else {})


class ReconstructPuzzle:
    def __init__(self, fid, spec):
        self.fid = fid
        self.order = spec.get('order', [])
        self.solution = spec.get('solution', '')
        self.reward = spec.get('reward', {})

    def prompt(self) -> str:
        return "Reconstruct the correct sequence (e.g., 1-2-3-4)."

    def check(self, answer: str):
        ok = answer.strip() == self.solution
        msg = "Sequence accepted." if ok else "Incorrect sequence."
        return ok, msg, (self.reward if ok else {})


class SubstitutionPuzzle:
    def __init__(self, fid, spec):
        self.fid = fid
        # spec['map'] maps plaintext uppercase letters to ciphertext uppercase letters
        self.map = spec.get('map', {})
        self.solution = spec.get('solution', '').strip().upper()
        self.reward = spec.get('reward', {})
        # Allow providing ciphertext directly to make puzzle harder (no legend)
        if 'ciphertext' in spec and spec['ciphertext']:
            self.cipher = spec['ciphertext']
        else:
            self.cipher = self._apply_map(self.solution, self.map)

    def _apply_map(self, text, mapping):
        out = []
        inv = {k.upper(): v.upper() for k, v in mapping.items()}
        for ch in text:
            if 'A' <= ch <= 'Z':
                out.append(inv.get(ch, ch))
            else:
                out.append(ch)
        return ''.join(out)

    def prompt(self) -> str:
        legend = ' '.join([f"{p}->{c}" for p, c in sorted(self.map.items())]) if self.map else "(legend unavailable)"
        return f"Monoalphabetic Substitution\nLegend: {legend}\nCiphertext: {self.cipher}\nSubmit plaintext."

    def check(self, answer: str):
        ok = answer.strip().upper() == self.solution
        msg = "Decryption accepted." if ok else "Incorrect."
        return ok, msg, (self.reward if ok else {})


class AcrosticPuzzle:
    def __init__(self, fid, spec):
        self.fid = fid
        # The expected acrostic result (e.g., first letters of provided lines)
        self.solution = spec.get('solution', '').strip().upper()
        self.reward = spec.get('reward', {})
        # Optional prompt lines can be provided to guide the player
        self.lines = spec.get('lines', [])

    def prompt(self) -> str:
        if self.lines:
            joined = "\n".join(self.lines)
            return f"Puzzle:\n{joined}\nSubmit your answer."
        return "Puzzle: Submit your answer."

    def check(self, answer: str):
        ok = answer.strip().upper() == self.solution
        msg = "Accepted." if ok else "Incorrect."
        return ok, msg, (self.reward if ok else {})
