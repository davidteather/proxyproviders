# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

import json
import os
import re
import sys
from pathlib import Path

import toml
from docutils import nodes

sys.path.insert(0, os.path.abspath("../"))
pyproject = toml.load("../pyproject.toml")

project = "ProxyProviders"
copyright = "2025, David Teather"
author = "David Teather"
release = pyproject["project"]["version"]

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.viewcode",
    "sphinx.ext.todo",
    "sphinx.ext.githubpages",
    "sphinx.ext.napoleon",
    "myst_parser",
    "sphinx_copybutton",
    "sphinx_llm.txt",
    "sphinx_sitemap",
]

templates_path = ["_templates"]
exclude_patterns = ["docs", "Thumbs.db", ".DS_Store"]

napoleon_google_docstring = True

add_module_names = False
autodoc_member_order = "bysource"

myst_heading_anchors = 3
myst_enable_extensions = ["colon_fence", "deflist"]
smartquotes = False
markdown_anchor_signatures = True

llms_txt_full_build = True
_, llms_txt_description, llms_txt_details = (
    Path("llms.txt").read_text(encoding="utf-8").split("\n\n", 2)
)
llms_txt_description = llms_txt_description.removeprefix("> ")
llms_txt_nested_enabled = False
llms_txt_preserve_unknown_nodes = False
llms_txt_suppress_unknown_node_warnings = ["meta"]


# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = "shibuya"
html_title = "ProxyProviders"
html_baseurl = "https://davidteather.github.io/proxyproviders/"
markdown_http_base = html_baseurl
sitemap_url_scheme = "{link}"
sitemap_excludes = [
    "_modules/*",
    "genindex.html",
    "py-modindex.html",
    "search.html",
]
html_static_path = ["_static"]
html_css_files = ["custom.css"]
html_js_files = ["legacy-anchors.js", "a11y.js"]
html_context = {
    "copyright": '2025, <a href="https://dteather.com">David Teather</a>',
    "source_type": "github",
    "source_user": "davidteather",
    "source_repo": "proxyproviders",
    "source_docs_path": "/.sphinx/",
}
html_theme_options = {
    "accent_color": "blue",
    "github_url": "https://github.com/davidteather/proxyproviders",
    "discord_url": "https://go.dteather.com/discord?src=proxyproviders&placement=docs",
    "globaltoc_expand_depth": 1,
    "open_in_perplexity": False,
    "nav_links": [
        {"title": "Quick start", "url": "quickstart"},
        {"title": "HTTP clients", "url": "clients"},
        {"title": "API reference", "url": "api"},
        {"title": "Troubleshooting", "url": "troubleshooting"},
    ],
}

source_suffix = {".rst": "restructuredtext", ".md": "markdown"}


def use_docs_placement(app, relative_path, parent_docname, content):
    content[0] = content[0].replace("placement=readme", "placement=docs")


def mark_page_links_internal(app, doctree):
    for link in doctree.findall(nodes.reference):
        if "refid" in link:
            link["internal"] = True


def add_inline_icons(app):
    if app.builder.format != "html":
        return
    icons = json.loads(Path(app.confdir, "_templates", "icons.json").read_text())
    app.builder.templates.environment.filters["inline_icons"] = lambda html: re.sub(
        r'<iconify-icon icon="([^"]+)"></iconify-icon>',
        lambda match: icons.get(match[1], match[0]),
        html,
    )


def setup(app):
    app.connect("include-read", use_docs_placement)
    app.connect("doctree-read", mark_page_links_internal)
    app.connect("builder-inited", add_inline_icons)
