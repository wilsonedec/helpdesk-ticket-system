"""The browser scripts are plain files that share one global space, so two checks keep them safe:

  1. no two scripts that load on the same page may define the same global name (the second one would silently replace the first)
  2. every button with data-action="name" must have a handler in the ACTIONS table of js/app/core/actions.js
"""
import os
import re
import unittest

from backend.settings import frontend_dir

PAGES = os.path.join(frontend_dir(), "pages")
SCRIPT = re.compile(r"filename='(js/[^']+\.js)'")
GLOBAL_NAME = re.compile(r"^(?:async )?function (\w+)\(|^(?:const|let|var) (\w+)\b", re.M)


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def scripts_of(*pages):
    """The script files a page loads, in order, from the page and the pages it is built from."""
    found = []
    for page in pages:
        found += SCRIPT.findall(read(os.path.join(PAGES, page)))
    return found


class FrontendWiringTests(unittest.TestCase):
    def test_scripts_of_one_page_do_not_define_the_same_global_name(self):
        pages = {"app": scripts_of("app.html")}
        for page in ("login.html", "create-account.html", "forgot-password.html", "first-time-setup.html"):
            pages[page] = scripts_of("auth-base.html", page)
        for page, files in pages.items():
            self.assertTrue(files, page)
            owners = {}
            for file in files:
                for match in GLOBAL_NAME.finditer(read(os.path.join(frontend_dir(), file))):
                    name = match.group(1) or match.group(2)
                    if name in owners:
                        self.fail(f"{page}: '{name}' is defined in both {owners[name]} and {file}")
                    owners[name] = file

    def test_every_button_action_has_a_handler(self):
        actions_js = read(os.path.join(frontend_dir(), "js/app/core/actions.js"))
        table = actions_js[actions_js.index("const ACTIONS = {"):actions_js.index("function handleAction")]
        handled = set(re.findall(r'^\s*"([\w-]+)":', table, re.M))
        used = set()
        for root, _, files in os.walk(frontend_dir()):
            for name in files:
                if name.endswith((".js", ".html")):
                    used |= set(re.findall(r'data-action="([\w-]+)"', read(os.path.join(root, name))))
        self.assertTrue(used)
        self.assertEqual(sorted(used - handled), [], "buttons without a handler")
        self.assertEqual(sorted(handled - used), [], "handlers that no button uses")


if __name__ == "__main__":
    unittest.main()
