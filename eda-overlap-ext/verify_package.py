"""Rebuild the package and verify the BYTES INSIDE THE ZIP (v9.16.0, read-only).

Verification reads js/index.js straight out of the zip, so "verified" and
"shipped" are the same bytes.  v9.16.0 is the read-only release: no write
APIs, no fix / suggestion fields in lint().
"""
import hashlib
import io
import json
import os
import re
import sys
import zipfile

W = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace\eda-overlap-ext"
ZIP = r"C:\Users\Administrator\Documents\deepseek-harness\default-workspace\eda-overlap-ext.zip"
VERSION = "9.16.0"

# --- rule engine still present (read-only checks) ---
REQUIRED_RULES = [
    ("SVG path parser handles relative commands", "function pathExtent("),
    ("drawn outline preferred over bodyBBox", "function buildBodies("),
    ("net symbols tested by segments", "netSyms[j].segs"),
    ("text width from AFM table", "function textWidth("),
    ("duplicate texts deduped", "seen[key]"),
    ("pin names identified by group", "inPinGroup"),
    ("pin positions from primitive API", "pins = primPins"),
    ("test points excluded from wire-through check", "body.pins && body.pins.length <= 1"),
    ("wire end on a pin stub counts as attached", "pointOnSegment(p, stubs[st][0], stubs[st][1], PIN_TOL)"),
    ("net label must not touch a body", 'kind: "LBL-SYM"'),
    ("net label must not touch pin text", 'kind: "LBL-PIN"'),
    ("net labels must not overlap", 'kind: "LBL-LBL"'),
    ("part attr must not cover pin text", 'kind: "ATTR-PIN"'),
    ("redundant GND label beside a ground symbol", 'kind: "LBL-GND"'),
    ("net label must not cover designator/value", 'kind: "LBL-ATTR"'),
    ("net label must not touch a net symbol name", 'kind: "LBL-NET"'),
    ("net label must not touch net symbol geometry", 'kind: "LBL-NETSYM"'),
    ("net symbol geometry must not cross a wire", 'kind: "FLAG-WIRE"'),
    ("orphan wire rule", "function checkOrphanWires("),
    ("overflow rule defined", "function checkNetNameOutOfFlag("),
    ("label near its own pins exempt", "SELF_LABEL_RADIUS"),
    ("empty page tolerated", "emptyPage: true"),
    ("ghosting judged by position", "nearlySamePos(la.box, lb.box)"),
    ("page snapshot implemented", "async function snapshot("),
    ("page describe implemented", "async function describePage("),
    ("structured lint implemented", "async function lintJSON("),
]

# --- v9.16.0 read-only guarantees: these must be GONE ---
FORBIDDEN = [
    ("applyFix", "applyFix"),
    ("autoFix", "autoFix"),
    ("safeFix", "safeFix"),
    ("resolveOverlap", "resolveOverlap"),
    ("planPortNames", "planPortNames"),
    ("triage", "triage"),
    ("suggestForText", "suggestForText"),
    ("TEXT_MOVABLE_KINDS", "TEXT_MOVABLE_KINDS"),
    ("FIX_FONT", "FIX_FONT"),
    ("sch_PrimitiveAttribute.modify", "sch_PrimitiveAttribute.modify"),
    ("sch_PrimitiveComponent.modify", "sch_PrimitiveComponent.modify"),
    ("sch_PrimitiveWire.delete", "sch_PrimitiveWire.delete"),
    ("sch_SourcePrimitiveAttribute", "sch_SourcePrimitiveAttribute"),
    (".delete(", ".delete("),
    (".create(", ".create("),
    ("save(", "save("),
    ("fix: (function", "fix: (function"),
    ("suggestion:", "suggestion:"),
]

REQUIRED_EXPORTS = ["runCheck", "snapshot", "clearMarkers", "lintJSON",
                    "describePage", "getRules", "getVersion"]
REQUIRED_CLI = ["cli-lint.js", "cli-describe.js"]
REQUIRED_FILES = ["extension.json", "js/index.js", "README.md", "AI-接口契约.md",
                  "AI-RULES.md", "AI-WORKFLOW.md", "cli-lint.js", "cli-describe.js",
                  "snippets/free_space_scan.js", "snippets/small_step_scan.js"]


def main():
    # 1) stamp version into source
    src_path = os.path.join(W, "js", "index.js")
    src = io.open(src_path, encoding="utf-8").read()
    src = re.sub(r'var EXT_VERSION = "[^"]*";', 'var EXT_VERSION = "%s";' % VERSION, src)
    io.open(src_path, "w", encoding="utf-8", newline="\n").write(src)

    # 2) manifest
    mp = os.path.join(W, "extension.json")
    man = json.load(io.open(mp, encoding="utf-8"))
    man["version"] = VERSION
    io.open(mp, "w", encoding="utf-8", newline="\n").write(
        json.dumps(man, ensure_ascii=False, indent=2))

    # 3) build
    if os.path.exists(ZIP):
        os.remove(ZIP)
    z = zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED)
    for rel in REQUIRED_FILES:
        z.write(os.path.join(W, rel.replace("/", os.sep)), rel)
    z.close()

    # 4) verify PACKED bytes
    z = zipfile.ZipFile(ZIP)
    names = z.namelist()
    packed = z.read("js/index.js").decode("utf-8")
    pman = json.loads(z.read("extension.json").decode("utf-8"))

    checks = [
        ("zip members use forward slashes", all("\\" not in n for n in names)),
        ("extension.json at zip root", "extension.json" in names),
        ("manifest entry exists in zip", pman.get("entry") in names),
        ("uuid matches the app rule",
         bool(re.fullmatch(r"[a-z0-9]{32}", pman.get("uuid", "")))
         and pman.get("uuid") != "0" * 32
         and not pman.get("uuid", "").startswith("builtin")),
        ("name/version/entry present",
         all(pman.get(k) for k in ("name", "version", "entry"))),
        ("manifest description says read-only", "只读" in pman.get("description", "")),
    ]
    for label, needle in REQUIRED_RULES:
        checks.append(("packed source: " + label, needle in packed))

    m = re.search(r'var EXT_VERSION = "([^"]+)";', packed)
    checks.append(("packed EXT_VERSION equals manifest", bool(m) and m.group(1) == pman.get("version")))

    for fn in REQUIRED_EXPORTS:
        direct = ("    %s: %s," % (fn, fn)) in packed
        inline = re.search(r'^    %s:\s*function\b' % re.escape(fn), packed, re.M) is not None
        checks.append(("exports " + fn, direct or inline))

    # 5) read-only gates
    for label, needle in FORBIDDEN:
        checks.append(("packed source has NO " + label, needle not in packed))

    # lintJSON findings object must not contain suggestion/fix keys
    i = packed.find("async function lintJSON()")
    j = packed.find("async function", i + 30)
    seg = packed[i:j if j > 0 else i + 4000]
    checks.append(("lintJSON has no suggestion field", "suggestion" not in seg))
    checks.append(("lintJSON has no fix field", " fix:" not in seg and "fix:" not in seg.replace("prefix", "")))

    # external registrations: only lint / snapshot / describe
    regs = re.findall(r'eda\.sys_ExternalApi\.register\(\s*"figureCheck",\s*"([^"]+)"', packed)
    checks.append(("external API exposes exactly lint/snapshot/describe",
                   sorted(regs) == ["describe", "lint", "snapshot"]))

    for f in REQUIRED_CLI:
        present = f in names
        checks.append(("ships " + f, present))
        if present:
            checks.append(("  " + f + " calls the external API",
                           "external.figureCheck" in z.read(f).decode("utf-8")))

    checks.append(("ships AI-RULES.md", "AI-RULES.md" in names))
    checks.append(("no cli-apply.js", "cli-apply.js" not in names))
    checks.append(("README mentions AI-RULES.md", "AI-RULES.md" in z.read("README.md").decode("utf-8")))
    checks.append(("contract says read-only / no write API",
                   "只读" in z.read("AI-接口契约.md").decode("utf-8")))

    # --- docs completeness (v9.16.0+) ---
    rules_doc = z.read("AI-RULES.md").decode("utf-8")
    wf_doc = z.read("AI-WORKFLOW.md").decode("utf-8")
    checks.append(("AI-RULES has M0 (user projects read-only)", "M0" in rules_doc and "其他工程只读" in rules_doc))
    checks.append(("AI-RULES has 缺料留空 rule", "缺料" in rules_doc and "空着" in rules_doc))
    checks.append(("AI-RULES has stop rule", "连续 2 轮" in rules_doc and "6 轮" in rules_doc))
    checks.append(("AI-WORKFLOW has invoke --session", "invoke --session" in wf_doc))
    checks.append(("AI-WORKFLOW has source-layer add", "sch_SourcePrimitiveComponent.add" in wf_doc))
    checks.append(("AI-WORKFLOW has close/open sync", "closeDocument" in wf_doc and "waitForDocumentReady" in wf_doc))
    checks.append(("AI-WORKFLOW has addNetLabel at pin", "addNetLabel" in wf_doc and "pin.x" in wf_doc))
    checks.append(("README references AI-WORKFLOW.md", "AI-WORKFLOW.md" in z.read("README.md").decode("utf-8")))
    checks.append(("ships snippets/free_space_scan.js", "snippets/free_space_scan.js" in names))
    checks.append(("ships snippets/small_step_scan.js", "snippets/small_step_scan.js" in names))

    print("=== %s v%s ===" % (pman.get("name"), pman.get("version")))
    bad = 0
    for label, ok in checks:
        print(("  PASS  " if ok else "  FAIL  ") + label)
        if not ok:
            bad += 1

    print("\nsha256(js/index.js in zip) =", hashlib.sha256(packed.encode("utf-8")).hexdigest()[:16])
    print("zip size =", os.path.getsize(ZIP), "bytes")
    print("\n" + ("PACKAGE OK - safe to deliver" if bad == 0
                  else "%d CHECK(S) FAILED - DO NOT DELIVER" % bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
