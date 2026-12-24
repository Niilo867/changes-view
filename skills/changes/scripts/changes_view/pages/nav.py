"""The design switcher shown on every page."""

PAGES = {"v1": "index.html", "tree": "tree.html", "tour": "tour.html"}
NAMES = {"v1": "Original", "tree": "Tree", "tour": "Tour"}


def switcher(current):
    links = "".join(f'<a href="{PAGES[k]}"{" aria-current=" + chr(34) + "page" + chr(34) if k == current else ""}>{name}</a>'
                    for k, name in NAMES.items())
    return f'<nav aria-label="Design">{links}</nav>'
