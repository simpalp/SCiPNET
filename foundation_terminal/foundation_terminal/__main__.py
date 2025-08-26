import sys
import os

try:
    from .terminal import FoundationTerminal
except ImportError:
    # Allow running as a script: python path/to/__main__.py
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    from foundation_terminal.terminal import FoundationTerminal


def main():
    # Default: launch GUI, unless --cli is provided
    if any(a in ("--cli", "cli") for a in sys.argv[1:]):
        return FoundationTerminal().run()

    # Try GUI first
    try:
        try:
            from .gui_app import main as gui_main
        except ImportError:
            # Fallback to absolute import if running as a plain script
            import os as _os, sys as _sys
            _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
            from foundation_terminal.gui_app import main as gui_main
        return gui_main()
    except Exception as e:
        # Provide a short diagnostic and fall back
        print(f"[GUI failed/unavailable] {e}. Falling back to CLI.")
        if not (os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')):
            print("[Hint] No DISPLAY/WAYLAND_DISPLAY detected.")
        return FoundationTerminal().run()


if __name__ == "__main__":
    main()
