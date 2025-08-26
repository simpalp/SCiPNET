import json
from typing import Any, Dict

DEFAULT_SAVE = {
    'clearance': 0,
    'keys': [],
    'solved': [],
}


def save_state(state, path: str):
    data = {
        'clearance': state.clearance,
        'keys': sorted(list(state.keys)),
        'solved': sorted(list(state.solved)),
    }
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def load_state(state, path: str):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data: Dict[str, Any] = json.load(f)
    except FileNotFoundError:
        return False
    state.clearance = int(data.get('clearance', 0))
    state.keys = set(data.get('keys', []))
    state.solved = set(data.get('solved', []))
    return True
