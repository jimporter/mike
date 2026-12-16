import json
import os
import re
import shutil
import subprocess
import unittest

import mike.themes


def _read_theme_js(theme):
    theme_dir = os.path.join(os.path.dirname(mike.themes.__file__), theme)
    path = os.path.join(theme_dir, 'js', 'version-select.js')
    with open(path, 'r', encoding='utf-8') as f:
        return path, f.read()


class TestVersionSelectJS(unittest.TestCase):
    THEMES = ('mkdocs', 'readthedocs')

    def test_fetch_disables_cache(self):
        pattern = re.compile(
            r'fetch\(\s*ABS_BASE_URL\s*\+\s*"\.\./versions\.json"\s*,'
            r'\s*\{\s*cache:\s*"no-cache"\s*\}\s*\)'
        )
        for theme in self.THEMES:
            with self.subTest(theme=theme):
                _, content = _read_theme_js(theme)
                self.assertRegex(content, pattern)

    @unittest.skipUnless(shutil.which('node'), 'node is not installed')
    def test_fetch_runtime_options(self):
        harness = r"""
const fs = require("fs");
const vm = require("vm");

const jsPath = process.argv[1];
const code = fs.readFileSync(jsPath, "utf8");

let listener = null;
let fetchCall = null;

function makeNode(tag) {
  return {
    tagName: tag,
    children: [],
    classList: {
      _set: new Set(),
      add(c) { this._set.add(c); },
      contains(c) { return this._set.has(c); }
    },
    style: {},
    parentNode: {
      classList: { contains() { return false; } },
      insertBefore() {}
    },
    nextSibling: null,
    add(opt) { this.children.push(opt); },
    addEventListener() {},
    appendChild(c) { this.children.push(c); },
    insertBefore() {},
    querySelector() { return makeNode("a"); }
  };
}

const context = {
  base_url: ".",
  Option: function(text, value, defSel, sel) {
    return {text, value, selected: sel};
  },
  window: {
    location: { pathname: "/1.0/index.html", href: "" },
    addEventListener(ev, fn) {
      if (ev === "DOMContentLoaded") listener = fn;
    },
    getComputedStyle() { return { getPropertyValue() { return "40px"; } }; }
  },
  document: {
    createElement(tag) { return makeNode(tag); },
    querySelector() { return makeNode("div"); }
  },
  fetch(url, options) {
    fetchCall = { url, options };
    return Promise.resolve({
      json() {
        return Promise.resolve([
          { version: "1.0", title: "1.0", aliases: ["latest"] }
        ]);
      }
    });
  }
};

vm.runInNewContext(code, context);
listener();
setImmediate(() => {
  console.log(JSON.stringify(fetchCall));
});
"""
        for theme in self.THEMES:
            with self.subTest(theme=theme):
                js_path, _ = _read_theme_js(theme)
                proc = subprocess.run(
                    ['node', '-e', harness, js_path],
                    check=True, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, universal_newlines=True
                )
                call = json.loads(proc.stdout)
                self.assertEqual(call['url'], '/1.0/../versions.json')
                self.assertEqual(call.get('options'), {'cache': 'no-cache'})
