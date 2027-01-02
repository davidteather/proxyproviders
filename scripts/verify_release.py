# /// script
# requires-python = ">=3.11"
# ///
import argparse
import enum
import importlib.metadata
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

if sys.version_info >= (3, 11):
    import tomllib

ROOT = Path(__file__).resolve().parent.parent
PROGRAM = str(ROOT / "scripts" / "public_api_program.py")
PYPROJECT = (ROOT / "pyproject.toml").read_text()
PYTHONS = re.findall(r"Python :: (3\.\d+)", PYPROJECT)
OLDEST, NEWEST = PYTHONS[0], PYTHONS[-1]
TAG = os.environ.get("GITHUB_REF_TYPE") == "tag" and os.environ["GITHUB_REF_NAME"]


class Release(NamedTuple):
    version: str
    wheel: str
    sdist: str
    folder: Path


def probe_api():
    facts = {}

    def add_parameters(name, function):
        required = []
        parameters = inspect.signature(function).parameters.values()
        for index, p in enumerate(parameters):
            fact = p.kind.description
            if p.kind not in (p.KEYWORD_ONLY, p.VAR_KEYWORD):
                fact += f", number {index}"
            if p.default is not p.empty:
                fact += f", default {p.default!r}"
            elif p.kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
                required.append(p.name)
            facts[f"{name}({p.name})"] = fact
        facts[f"{name} required parameters"] = str(required)

    def add_class(name, cls):
        for base in cls.__mro__[1:]:
            if not base.__name__.startswith("_"):
                facts[f"{name} is a {base.__name__}"] = "yes"
        abstract = sorted(getattr(cls, "__abstractmethods__", ()))
        facts[f"{name} methods a subclass has to write"] = str(abstract)
        if issubclass(cls, enum.Enum):
            members = cls.__members__.items()
            facts.update({f"{name}.{key}": repr(m.value) for key, m in members})
            return
        ours = [b for b in cls.__mro__ if b.__module__.startswith("proxyproviders")]
        for init in [vars(b)["__init__"] for b in ours if "__init__" in vars(b)]:
            add_parameters(name, init)
            if not inspect.getfullargspec(init).varkw:
                break
        for key in sorted({k for b in ours for k in vars(b) if k[0] != "_"}):
            value = inspect.getattr_static(cls, key)
            function = getattr(value, "__func__", value)
            if inspect.isfunction(function):
                facts[f"{name}.{key}"] = type(value).__name__
                add_parameters(f"{name}.{key}", function)
            else:
                is_property = isinstance(value, property)
                facts[f"{name}.{key}"] = "property" if is_property else repr(value)

    for module in modules():
        imported = importlib.import_module(module)
        exported = getattr(imported, "__all__", ())
        facts.update({f"{module}.__all__ has {key}": "yes" for key in exported})
        for key, value in vars(imported).items():
            if key[0] == "_" or inspect.ismodule(value):
                continue
            is_class = inspect.isclass(value)
            if is_class or inspect.isfunction(value):
                if value.__module__.startswith("proxyproviders"):
                    facts[f"{module}.{key}"] = "can be imported"
                    path = f"{value.__module__}.{value.__name__}"
                    (add_class if is_class else add_parameters)(path, value)
            elif key in exported or isinstance(value, (str, tuple)):
                facts[f"{module}.{key}"] = repr(value)
    return facts


def probe_install():
    import proxyproviders

    facts = {}
    for module in modules():
        try:
            importlib.import_module(module)
            facts[f"import {module}"] = "works"
        except ImportError as error:
            facts[f"import {module}"] = f"{type(error).__name__}: {error}"
    metadata = importlib.metadata.metadata("proxyproviders")
    facts["Requires-Python"] = metadata["Requires-Python"]
    needs = {"dependencies": []}
    for requirement in metadata.get_all("Requires-Dist") or ():
        extra = re.search(r"extra == ['\"]([^'\"]+)", requirement)
        key = f"dependencies of [{extra[1]}]" if extra else "dependencies"
        needs.setdefault(key, []).append(requirement)
    facts.update({key: ", ".join(sorted(value)) for key, value in needs.items()})
    same = metadata["Version"] == proxyproviders.__version__
    facts["__version__"] = (
        "same as the metadata" if same else proxyproviders.__version__
    )
    return facts


def modules():
    for file in importlib.metadata.files("proxyproviders"):
        if file.suffix == ".py":
            yield ".".join(file.with_suffix("").parts).removesuffix(".__init__")


def run(python, packages, folder, *command):
    options = ["--isolated", "--no-project", "--no-config", f"--python={python}"]
    options += [f"--with={package}" for package in packages]
    no_https = ["env", "https_proxy=http://127.0.0.1:9"]
    keep = ("PATH", "HOME", "LANG", "TMPDIR", "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR")
    result = subprocess.run(
        ["uv", "run", "-q", *options, *no_https, *command],
        cwd=folder,
        env={key: os.environ[key] for key in keep if key in os.environ},
        capture_output=True,
        text=True,
        timeout=600,
    )
    print(" ".join(command), result.stdout[-3000:], result.stderr[-3000:], sep="\n")
    return result


def run_python(python, packages, folder, *command):
    result = run(python, packages, folder, "python", "-I", *command)
    if result.returncode:
        raise did_not_run(result)
    return json.loads(result.stdout)


def did_not_run(result):
    lines = (result.stderr or result.stdout or "no output").strip().splitlines()
    return RuntimeError(next((x for x in lines if x.startswith("error")), lines[-1]))


def run_tests(python, packages, folder, *arguments):
    report = folder / "report.xml"
    options = ["-q", "--tb=short", "-p", "no:cacheprovider", f"--junitxml={report}"]
    options.append("--continue-on-collection-errors")
    groups = tomllib.loads((folder / "pyproject.toml").read_text())["dependency-groups"]
    packages += [p for p in groups["dev"] if not p.startswith("types-")]
    result = run(python, packages, folder, "pytest", *options, *arguments)
    if result.returncode not in (0, 1):
        raise did_not_run(result)
    facts = {}
    for case in ElementTree.parse(report).iter("testcase"):
        name = f"{case.get('classname')}::{case.get('name')}"
        outcome = {child.tag: child.get("message", "") for child in case}
        bad = outcome.get("failure", outcome.get("error"))
        if bad is not None:
            facts[name] = "failed: " + bad[:200].partition("\n")[0]
        elif name not in facts:
            facts[name] = "skipped" if "skipped" in outcome else "passed"
    return facts


def clone(url, tag, folder, package):
    command = ["git", "clone", "-q", "--depth=1", "-b", tag, url, folder]
    subprocess.run(command, check=True)
    shutil.rmtree(folder / package)
    return folder


def pypi(project):
    with urllib.request.urlopen(f"https://pypi.org/pypi/{project}/json") as response:
        return json.load(response)


def find_releases(dist, folder):
    for name in ("old", "new"):
        (folder / name).mkdir()
    wheel, sdist = sorted(dist.resolve().glob("proxyproviders-*"))
    new = wheel.name.split("-")[1]
    files = pypi("proxyproviders")["releases"]
    published = {
        tuple(map(int, version.split("."))): version
        for version, uploaded in files.items()
        if re.fullmatch(r"[\d.]+", version)
        and not (TAG and version == new)
        and uploaded
        and not any(file["yanked"] for file in uploaded)
    }
    last = published[max(v for v in published if v <= tuple(map(int, new.split("."))))]
    urls = {f["packagetype"]: f["url"] for f in files[last]}
    return [
        Release(last, urls["bdist_wheel"], urls["sdist"], folder / "old"),
        Release(new, wheel.as_uri(), sdist.as_uri(), folder / "new"),
    ]


def api(release, last):
    extras = tomllib.loads(PYPROJECT)["project"]["optional-dependencies"]
    package = f"proxyproviders[{','.join(extras)}] @ {release.wheel}"
    return run_python(NEWEST, [package], release.folder, __file__, "--probe=api")


def results(release, last):
    packages = [release.wheel, "httpx", "responses"]
    return run_python(OLDEST, packages, release.folder, PROGRAM)


def types(release, last):
    packages = [release.wheel, "httpx", "responses", "types-requests", "mypy"]
    file = Path(shutil.copy(PROGRAM, release.folder))
    command = ["mypy", "--strict", f"--cache-dir={os.devnull}", file.name]
    result = run(NEWEST, packages, release.folder, *command)
    if result.stdout.startswith("Success"):
        return {"mypy": "passed"}
    return {"mypy": " ".join(["failed:", *(result.stdout + result.stderr).split()])}


def tests(release, last):
    tree = clone(ROOT.as_uri(), f"v{last}", release.folder / "tests", "proxyproviders")
    arguments = ["tests", "--ignore=tests/integration"]
    return run_tests(NEWEST, [release.wheel], tree, *arguments)


def oldest(release, last):
    tree = release.folder / "branch"
    shutil.copytree(ROOT / "tests", tree / "tests")
    shutil.copy(ROOT / "pyproject.toml", tree)
    httpx = re.search(r"httpx>=([\d.]+)", PYPROJECT)[1]
    packages = [release.wheel, f"httpx=={httpx}", "requests==2.31", "urllib3<2"]
    names = ["client_compat", "httpx_transport", "session", "socks_end_to_end"]
    return run_tests(OLDEST, packages, tree, *(f"tests/test_{n}.py" for n in names))


def install(release, last):
    facts, metadata = {}, []
    for python in (OLDEST, NEWEST):
        for kind in ("sdist", "wheel"):
            packages = [getattr(release, kind)]
            command = [__file__, "--probe=install"]
            found = run_python(python, packages, release.folder, *command)
            for item in [item for item in found if item.startswith("import ")]:
                facts[f"{kind}, {python}: {item}"] = found.pop(item)
            metadata.append(found)
    facts |= metadata[-1]
    same = all(found == metadata[0] for found in metadata)
    facts["metadata"] = "same in wheel and sdist" if same else f"differs: {metadata}"
    if TAG:
        same = TAG == f"v{release.version}" or release.version == last
        facts["tag"] = "same as the version" if same else TAG
    return facts


def tiktokapi(release, last):
    version = pypi("TikTokApi")["info"]["version"]
    url = "https://github.com/davidteather/TikTok-Api"
    tree = clone(url, f"v{version}", release.folder / "tiktokapi", "TikTokApi")
    return run_tests(OLDEST, [release.wheel, f"TikTokApi=={version}"], tree)


CHECKS = {
    "api": (api, "Public names, parameters, defaults and enum values"),
    "results": (results, "What public calls return"),
    "types": (types, "A typed program passes mypy --strict"),
    "tests": (tests, "Unit tests of the last release"),
    "oldest": (oldest, "Client tests with the oldest httpx and requests"),
    "install": (
        install,
        "Wheel and sdist import without extras, dependencies, Python versions",
    ),
    "tiktokapi": (tiktokapi, "Offline tests of the latest TikTokApi"),
}


def verify(name, releases):
    last = releases[0].version
    versions = [release.version for release in releases]
    try:
        with ThreadPoolExecutor() as pool:
            old, new = (
                {k: re.sub(r" at 0x[0-9a-f]+", "", v) for k, v in facts.items()}
                for facts in pool.map(lambda r: CHECKS[name][0](r, last), releases)
            )
    except Exception as error:
        text = f"did not run, see the log: {error}"
        return {"versions": versions, "broken": [text[:500]]}
    listed = tomllib.loads((ROOT / "scripts" / "changed-on-purpose.toml").read_text())
    entries = [
        entry
        for entry in listed.get("change", ())
        if listed["last_release"] == last
        and (entry["check"] == name or entry["check"] not in CHECKS)
    ]
    broken, on_purpose, unknown = [], [], []
    for item in sorted(old.keys() | new.keys()):
        before, now = old.get(item, "missing"), new.get(item, "missing")
        text = f"`{item}`: `{before}` -> `{now}`"
        entry = {"item": item, "now": now}
        known = [e for e in entries if entry.items() <= e.items()]
        proved = not before.startswith(("failed", "skipped"))
        if now == "passed" or (now == "missing" and not proved):
            continue
        elif before.startswith("failed") or (now == "skipped" and before != "passed"):
            unknown.append(text)
        elif now == before or (before == "missing" and not now.startswith("failed")):
            continue
        elif known:
            entries.remove(known[0])
            on_purpose.append(f"{known[0]['reason']} {text}")
        else:
            broken.append(text)
    broken += [f"`{e['item']}` is listed but did not change like that" for e in entries]
    useless = all(value.startswith(("failed", "skipped")) for value in new.values())
    if useless and len(on_purpose) < max(len(new), 1):
        broken.append("nothing passed, so this check says nothing")
    found = {"broken": broken, "cannot tell": unknown, "changed on purpose": on_purpose}
    return {
        "versions": versions,
        "columns": [count(old), count(new)],
        **{k: v for k, v in found.items() if v},
    }


def count(facts):
    passed = list(facts.values()).count("passed")
    return f"{passed} of {len(facts)} pass" if passed else f"{len(facts)} facts"


def report(results):
    versions = {tuple(r.pop("versions")) for r in results.values() if "versions" in r}
    last, new = max(versions, default=("the last release", "unknown"))
    rows, details = [], []
    if len(versions) > 1:
        rows.append("| All | | | ❌ compared different versions, run all jobs again |")
    for name, (_, label) in CHECKS.items():
        if name not in results:
            continue
        columns = results[name].pop("columns", ["", ""])
        verdict = ", ".join(f"{len(v)} {k}" for k, v in results[name].items()) or "ok"
        sign = "❌" if "broken" in verdict else "⚠️" if "cannot" in verdict else "✅"
        rows.append(f"| {label} | {' | '.join(columns)} | {sign} {verdict} |")
        for kind, lines in results[name].items():
            details += [f"\n**{label}: {kind}**\n", *(f"- {x}" for x in lines[:50])]
            details += [f"- and {len(lines) - 50} more"] if len(lines) > 50 else []
    table = "\n".join([*rows, *details])
    if "❌" in table:
        answer = f"❌ Code that works with {last} may not work with this build. "
        answer += "CONTRIBUTING.md says what to do."
    else:
        answer = (
            f"✅ These checks found nothing that works with {last} and breaks with "
        )
        answer += "this build, and nothing in both that behaves differently"
        answer += ", except what changed on purpose." if "purpose" in table else "."
        answer += " Some tests cannot tell, see below." if "⚠️" in table else ""
    head = f"| Check | {last} on PyPI | {new}, this build | Result |\n|---|---|---|---|"
    return f"{answer}\n\n{head}\n{table}\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Compare this version with the last release on PyPI."
    )
    parser.add_argument("checks", nargs="*", help=f"default: {' '.join(CHECKS)}")
    parser.add_argument("--dist", type=Path, help="folder with the wheel and sdist")
    parser.add_argument("--save", type=Path, help="write the outcome to this file")
    parser.add_argument("--table", type=Path, help="only read the files in this folder")
    parser.add_argument("--probe", choices=["api", "install"], help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.probe:
        print(json.dumps(probe_api() if args.probe == "api" else probe_install()))
        sys.exit()

    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary).resolve()
        dist = args.dist or folder / "dist"
        if args.table:
            outcome = {name: {"broken": ["did not run"]} for name in CHECKS}
            for file in args.table.glob("*.json"):
                outcome |= json.loads(file.read_text())
        else:
            if not args.dist:
                command = ["uv", "build", "-q", "--no-sources", "--out-dir", dist]
                subprocess.run(command, cwd=ROOT, check=True)
            releases = find_releases(dist, folder)
            outcome = {n: verify(n, releases) for n in args.checks or CHECKS}
    if args.save:
        args.save.write_text(json.dumps(outcome))
    text = report(outcome)
    print(text)
    if args.table and "GITHUB_STEP_SUMMARY" in os.environ:
        Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text(text)
    sys.exit("❌" in text)
