import sys
from pathlib import Path


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--verify-installation':
        from .installation_check import verify
        return verify(Path(sys.argv[2]))
    if len(sys.argv) == 3 and sys.argv[1] == '--apply-update':
        from .updates import apply_plan
        return apply_plan(Path(sys.argv[2]))
    from .app import main as gui_main
    return gui_main()


if __name__ == '__main__':
    raise SystemExit(main())
