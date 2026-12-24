import sys

if sys.version_info < (3, 11):  # noqa: UP036
    sys.exit("changes-view needs Python 3.11 or newer.")

from changes_view.cli import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
