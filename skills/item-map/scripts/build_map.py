#!/usr/bin/env python3
"""項目マップ (map.html) を nodes/*.md から生成する汎用ツール。標準ライブラリだけで動く。

使い方:
  python3 build_map.py <マップのフォルダ>            # <フォルダ>/map.html を生成
  python3 build_map.py <フォルダ> -o out.html        # 出力先を指定
  python3 build_map.py --init <フォルダ> --title 名前  # 雛形 (map.json, nodes/) を作る

フォルダの中身:
  map.json        設定 (題名・状態の種類と色・関係の種類・表示する項目)。省略すると既定値
  nodes/**/*.md   1項目1ファイル。先頭の --- ヘッダに id/title/parent/status など
  map.html        生成物 (直接は直さない)
  flow.html       map.json に "flow" を書いたときだけ生成する流れ図 (列＝段階、行＝分野、線＝関係)
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

DEFAULT_CONFIG = {
    "title": "項目マップ",
    "description": "項目をクリックすると右に詳細が出ます。▸ で開閉。",
    "root_title": None,
    "statuses": [
        {"id": "done", "label": "完了", "color": "green"},
        {"id": "doing", "label": "進行中", "color": "blue"},
        {"id": "todo", "label": "未着手", "color": "gray"},
    ],
    "relations": [
        {"key": "uses", "label": "使うもの", "reverse": "これを使う項目"},
    ],
    "related_label": "関連",
    "children_label": "配下の項目",
    "fields": [
        {"key": "source", "label": "出典"},
    ],
    "open": [],
    "flow": None,
}
COLORS = ["green", "blue", "yellow", "gray", "red", "purple", "orange", "teal"]
RESERVED = {"id", "title", "parent", "status", "related"}


def die(msg: str) -> None:
    sys.exit(f"エラー: {msg}")


def load_config(mapdir: Path) -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    p = mapdir / "map.json"
    if p.exists():
        try:
            cfg.update(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            die(f"{p}: JSON として読めない ({e})")
    for s in cfg["statuses"]:
        if not re.fullmatch(r"[a-z0-9_-]+", s["id"]):
            die(f"map.json: status の id は英小文字・数字・_- だけ (今: {s['id']})")
        if s.get("color", "gray") not in COLORS:
            die(f"map.json: color は {COLORS} のどれか (今: {s.get('color')})")
        s.setdefault("color", "gray")
    for r in cfg["relations"]:
        if r["key"] in RESERVED:
            die(f"map.json: relations の key に {r['key']} は使えない")
        r.setdefault("label", r["key"])
        r.setdefault("reverse", r["label"] + "（逆）")
    fl = cfg.get("flow")
    if fl:
        keys = [r["key"] for r in cfg["relations"]]
        fl.setdefault("relation", keys[0] if keys else None)
        if fl["relation"] not in keys:
            die(f"map.json: flow.relation は relations の key のどれか (今: {fl['relation']})")
        cols = fl.get("columns") or []
        if len(cols) < 2:
            die("map.json: flow.columns に列を2つ以上書く")
        for c in cols:
            if "label" not in c or not ("match" in c or "value" in c):
                die(f"map.json: flow.columns の各列に label と match (ID の正規表現) か value が要る: {c}")
            if "value" in c and not fl.get("column_field"):
                die("map.json: 列を value で決めるときは flow.column_field (項目の欄の名前) を書く")
            if "match" in c:
                try:
                    re.compile(c["match"])
                except re.error as e:
                    die(f"map.json: flow.columns の match が正規表現として読めない ({c['match']}: {e})")
    return cfg


def parse_front(text: str, path: Path) -> tuple[dict, str]:
    text = text.replace("\r\n", "\n")
    if not text.startswith("---\n"):
        die(f"{path}: 先頭に --- のヘッダがない")
    end = text.find("\n---", 3)
    if end < 0:
        die(f"{path}: ヘッダの終わりの --- がない")
    meta: dict = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, val = line.partition(":")
        if not sep:
            die(f"{path}: ヘッダの行が「キー: 値」の形でない: {line}")
        val = re.sub(r"\s+#\s.*$", "", val).strip()
        if val.startswith("[") and val.endswith("]"):
            meta[key.strip()] = [v.strip().strip("'\"") for v in val[1:-1].split(",") if v.strip()]
        else:
            if len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
                val = val[1:-1]
            meta[key.strip()] = val
    body = text[end + 4:]
    return meta, body.split("\n", 1)[1] if "\n" in body else ""


def inline(s: str) -> str:
    """インラインの Markdown (code, bold, [[ID]], [text](url)) を HTML にする。"""
    out = []
    for p in re.split(r"(`[^`]+`)", s):
        if p.startswith("`") and p.endswith("`") and len(p) > 1:
            out.append(f"<code>{html.escape(p[1:-1])}</code>")
            continue
        t = html.escape(p)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"\[\[([A-Za-z0-9_\-.]+)\]\]", r'<a href="#\1" class="nl" data-id="\1">\1</a>', t)
        t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
                   r'<a href="\2" target="_blank" rel="noopener">\1</a>', t)
        out.append(t)
    return "".join(out)


BLOCK_START = re.compile(r"^(```|#{2,4} |\||\s*(-|\*|\d+\.) |> )")


def md_to_html(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            j, buf = i + 1, []
            while j < len(lines) and not lines[j].startswith("```"):
                buf.append(lines[j])
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(buf)) + "</code></pre>")
            i = j + 1
            continue
        m = re.match(r"^(#{2,4}) (.*)", line)
        if m:
            out.append(f"<h3>{inline(m.group(2))}</h3>")
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            t = ["<table>"]
            for k, r in enumerate(rows):
                tag = "th" if k == 0 else "td"
                t.append("<tr>" + "".join(f"<{tag}>{inline(c)}</{tag}>" for c in r) + "</tr>")
            out.append("".join(t) + "</table>")
            continue
        if line.startswith("> "):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i][1:].strip())
                i += 1
            out.append("<blockquote>" + inline(" ".join(buf)) + "</blockquote>")
            continue
        if re.match(r"^\s*(-|\*|\d+\.) ", line):
            ordered = bool(re.match(r"^\s*\d+\. ", line))
            items = []
            while i < len(lines) and re.match(r"^\s*(-|\*|\d+\.) ", lines[i]):
                items.append(re.sub(r"^\s*(-|\*|\d+\.) ", "", lines[i]))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
            continue
        if not line.strip():
            i += 1
            continue
        buf = []
        while i < len(lines) and lines[i].strip() and not BLOCK_START.match(lines[i]):
            buf.append(lines[i])
            i += 1
        out.append("<p>" + inline(" ".join(buf)) + "</p>")
    return "\n".join(out)


def natkey(s: str):
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.split(r"(\d+)", s)]


def build(mapdir: Path, out: Path) -> None:
    cfg = load_config(mapdir)
    nodes_dir = mapdir / "nodes"
    if not nodes_dir.is_dir():
        die(f"{nodes_dir} がない (--init で雛形を作れる)")
    status_ids = [s["id"] for s in cfg["statuses"]]
    rel_keys = [r["key"] for r in cfg["relations"]]
    nodes: dict = {}
    for path in sorted(nodes_dir.rglob("*.md")):
        meta, body = parse_front(path.read_text(encoding="utf-8"), path)
        nid = meta.get("id") or path.stem
        if not re.fullmatch(r"[A-Za-z0-9_\-.]+", nid):
            die(f"{path}: id は英数字と _ - . だけ (今: {nid})")
        if nid in nodes:
            die(f"{path}: id {nid} が重複 ({nodes[nid]['file']} と)")
        status = meta.get("status", "")
        if status and status not in status_ids:
            die(f"{path}: status は {status_ids} のどれか (今: {status})")
        extra = {k: v for k, v in meta.items() if k not in RESERVED and k not in rel_keys}
        for k, v in extra.items():
            if isinstance(v, list):
                die(f"{path}: {k} はリスト。関係なら map.json の relations に足す")
        n = {
            "id": nid,
            "title": meta.get("title", nid),
            "parent": meta.get("parent", "ROOT" if nid != "ROOT" else None) or None,
            "status": status,
            "related": meta.get("related", []),
            "rel": {k: (meta.get(k) if isinstance(meta.get(k), list) else ([meta[k]] if meta.get(k) else []))
                    for k in rel_keys},
            "fields": extra,
            "file": path.relative_to(mapdir).as_posix(),
            "html": md_to_html(body),
        }
        n["text"] = (nid + " " + n["title"] + " " + re.sub(r"<[^>]+>", " ", n["html"])).lower()
        nodes[nid] = n
    if "ROOT" not in nodes:
        nodes["ROOT"] = {"id": "ROOT", "title": cfg.get("root_title") or cfg["title"], "parent": None,
                         "status": "", "related": [], "rel": {k: [] for k in rel_keys}, "fields": {},
                         "file": "", "html": "", "text": ""}
    errors = []
    for n in nodes.values():
        refs = [("related", r) for r in n["related"]] + [(k, r) for k in rel_keys for r in n["rel"][k]]
        refs += [("本文の [[ ]]", r) for r in re.findall(r'data-id="([^"]+)"', n["html"])]
        if n["parent"]:
            refs.append(("parent", n["parent"]))
        for key, ref in refs:
            if ref not in nodes:
                errors.append(f"{n['file']}: {key} の {ref} が存在しない")
    # 親をたどって輪にならないか
    for n in nodes.values():
        seen, p = set(), n["id"]
        while p:
            if p in seen:
                errors.append(f"{n['file']}: parent が輪になっている ({p})")
                break
            seen.add(p)
            p = nodes.get(p, {}).get("parent")
    if errors:
        die("\n  " + "\n  ".join(errors))
    for n in nodes.values():
        n["children"] = sorted((c["id"] for c in nodes.values() if c["parent"] == n["id"]), key=natkey)
        n["rev"] = {k: sorted((c["id"] for c in nodes.values() if n["id"] in c["rel"][k]), key=natkey)
                    for k in rel_keys}
    unreached = [i for i in nodes if i != "ROOT" and not _reaches_root(nodes, i)]
    if unreached:
        die(f"ROOT にたどり着かない項目: {unreached}")
    flow_ids = build_flow(cfg, nodes, out.parent) if cfg.get("flow") else set()
    for n in nodes.values():
        n["inflow"] = n["id"] in flow_ids

    css = "".join(
        f".nd.s-{s['id']}{{background:var(--{s['color']});border-color:var(--{s['color']}b)}}"
        f".d-{s['id']}{{background:var(--{s['color']}b)}}" for s in cfg["statuses"])
    public_cfg = {k: cfg[k] for k in ("title", "description", "statuses", "relations", "related_label",
                                      "children_label", "fields", "open")}
    safe = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
    page = (TEMPLATE
            .replace("__TITLE__", html.escape(cfg["title"]))
            .replace("__DESC__", html.escape(cfg["description"]))
            .replace("<!--__FLOWLINK__-->", ' <a href="flow.html" class="flowlink">線で結んだ流れ図を開く →</a>'
                     if flow_ids else "")
            .replace("/*__STATUS_CSS__*/", css)
            .replace("/*__CONFIG__*/null", safe(public_cfg))
            .replace("/*__DATA__*/null", safe(nodes)))
    out.write_text(page, encoding="utf-8")
    counts = {s: sum(1 for n in nodes.values() if n["status"] == s) for s in status_ids}
    print(f"{out}: {len(nodes)} 項目 {counts}")


def build_flow(cfg: dict, nodes: dict, mapdir: Path) -> set:
    """map.json の "flow" から流れ図 flow.html を作り、図に載せた項目の ID を返す。

    列 (columns)：項目の ID が match (正規表現) に合う列、または column_field の値が value と同じ列。
    行：flow.rows (ID の正規表現) に合う項目。省略すると ROOT 直下の項目。各項目は親をたどって最初の行に入る。
    線：flow.relation の関係。既定では「書かれた相手 → 書いた項目」(前提を左に置く)。edge: "self" で逆向き。
    """
    fl = cfg["flow"]
    cols = fl["columns"]
    if fl.get("rows"):
        row_ids = [i for i in nodes if re.search(fl["rows"], i)]
    else:
        row_ids = [i for i in nodes["ROOT"]["children"]]
    row_ids.sort(key=natkey)
    rows = set(row_ids)

    def col_of(n: dict):
        for ci, c in enumerate(cols):
            if "match" in c and re.search(c["match"], n["id"]):
                return ci
            if "value" in c and n["fields"].get(fl.get("column_field", "")) == c["value"]:
                return ci
        return None

    def row_of(nid: str):
        p = nodes[nid]["parent"]
        while p:
            if p in rows:
                return p
            p = nodes[p]["parent"]
        return None

    items = {}
    for n in nodes.values():
        if n["id"] == "ROOT" or n["id"] in rows:
            continue
        ci = col_of(n)
        if ci is None:
            continue
        r = row_of(n["id"])
        if r is None:
            die(f"{n['file']}: 流れ図の行 (flow.rows) のどれの下にも入っていない")
        items[n["id"]] = {"id": n["id"], "title": n["title"], "status": n["status"], "fields": n["fields"],
                          "html": n["html"], "col": ci, "row": r}
    rel = next(r for r in cfg["relations"] if r["key"] == fl["relation"])
    edges, skipped = [], 0
    for nid, it in items.items():
        for ref in nodes[nid]["rel"][rel["key"]]:
            if ref not in items:  # 列に載らない項目 (分類など) への線は省く
                skipped += 1
                continue
            edges.append([nid, ref] if fl.get("edge") == "self" else [ref, nid])
    if not items:
        die("流れ図に載る項目がない (flow.columns の match / value を確かめる)")
    desc = fl.get("description") or (
        "列ごとに項目を並べ、" + rel["label"] + "の関係を線で結んだ図。同じ項目は1か所にまとめ、線が合流する。"
        "項目を選ぶと、そこにつながる流れだけが光る。")
    data = {
        "statuses": cfg["statuses"],
        "fields": cfg["fields"],
        "up": fl.get("up_label") or rel["label"] + "（左から来る線）",
        "down": fl.get("down_label") or rel["reverse"] + "（右へ出る線）",
        "cols": [{"label": c["label"], "sub": c.get("sub", "")} for c in cols],
        "rows": [{"id": r, "title": nodes[r]["title"]} for r in row_ids
                 if any(it["row"] == r for it in items.values())],
        "items": sorted(items.values(), key=lambda it: natkey(it["id"])),
        "edges": edges,
    }
    title = fl.get("title") or cfg["title"] + " 流れ図"
    out = mapdir / "flow.html"
    out.write_text(FLOW_TEMPLATE.replace("__TITLE__", html.escape(title)).replace("__DESC__", html.escape(desc))
                   .replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")),
                   encoding="utf-8")
    print(f"{out}: {len(items)} 項目, {len(edges)} 本の線" + (f" (列にない相手への {skipped} 本は省いた)" if skipped else ""))
    return set(items)


def _reaches_root(nodes: dict, nid: str) -> bool:
    p = nid
    for _ in range(len(nodes) + 1):
        p = nodes[p]["parent"]
        if p is None:
            return False
        if p == "ROOT":
            return True
    return False


def init(mapdir: Path, title: str) -> None:
    nodes_dir = mapdir / "nodes"
    if (mapdir / "map.json").exists() or (nodes_dir.exists() and any(nodes_dir.iterdir())):
        die(f"{mapdir} には既に map.json か nodes/ がある")
    nodes_dir.mkdir(parents=True, exist_ok=True)
    cfg = {k: DEFAULT_CONFIG[k] for k in ("title", "description", "statuses", "relations", "fields", "open")}
    cfg["title"] = title
    (mapdir / "map.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    samples = {
        "A.md": f"---\nid: A\ntitle: 分類A\n---\n## 一言で\nこの分類に何が入るか。\n",
        "A1.md": "---\nid: A1\ntitle: 項目A1\nparent: A\nstatus: todo\nuses: [A2]\nsource: どこに書いてあるか\n---\n"
                 "## 一言で\n1〜2行の要約。\n\n## 詳しく\n- 箇条書き\n- [[A2]] と書くと項目へのリンク\n",
        "A2.md": "---\nid: A2\ntitle: 項目A2\nparent: A\nstatus: done\n---\n## 一言で\nA1 から使われる項目。\n",
    }
    for name, text in samples.items():
        (nodes_dir / name).write_text(text, encoding="utf-8")
    print(f"{mapdir} に雛形を作った。nodes/*.md を書き換えて python3 build_map.py {mapdir} で生成。")


def main() -> None:
    ap = argparse.ArgumentParser(description="nodes/*.md から項目マップ map.html を生成する")
    ap.add_argument("mapdir", type=Path, help="map.json と nodes/ のあるフォルダ")
    ap.add_argument("-o", "--out", type=Path, help="出力先 (既定: <mapdir>/map.html)")
    ap.add_argument("--init", action="store_true", help="雛形を作る")
    ap.add_argument("--title", default="項目マップ", help="--init のときの題名")
    a = ap.parse_args()
    if a.init:
        init(a.mapdir, a.title)
    else:
        build(a.mapdir, a.out or a.mapdir / "map.html")


TEMPLATE = r'''<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<meta name="description" content="__DESC__">
<style>
:root{color-scheme:light dark;
--bg:light-dark(#ffffff,#121417);--ink:light-dark(#1b1d21,#e8e9ec);--sub:light-dark(#5d636d,#a3a9b3);
--line:light-dark(#c9cdd3,#3b4048);--card:light-dark(#ffffff,#1b1e23);--panel:light-dark(#f6f7f8,#171a1e);
--acc:light-dark(#1d4ed8,#8fb0ff);
--green:light-dark(#dcf5e3,#183b25);--greenb:light-dark(#2e9e57,#5fcf88);
--blue:light-dark(#dfeafe,#1a2c4a);--blueb:light-dark(#3a6fd8,#7ea6f5);
--yellow:light-dark(#fff2cc,#3d3415);--yellowb:light-dark(#c99a16,#e6c25a);
--gray:light-dark(#eef0f2,#24282e);--grayb:light-dark(#a4abb5,#6c737e);
--red:light-dark(#fde2e1,#4a1d1c);--redb:light-dark(#d64541,#f0817d);
--purple:light-dark(#ede4fb,#33264a);--purpleb:light-dark(#8152d6,#b996f2);
--orange:light-dark(#fde9d7,#4a2e15);--orangeb:light-dark(#d9792b,#f0a868);
--teal:light-dark(#d9f3f1,#17383a);--tealb:light-dark(#22938c,#5ccbc3)}
*{box-sizing:border-box;min-width:0}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 "Hiragino Sans","Yu Gothic UI","Yu Gothic","Noto Sans JP",system-ui,sans-serif;display:flex;flex-direction:column;overflow:hidden}
header{padding:14px max(16px,2vw) 10px;border-bottom:1px solid var(--line)}
h1{font-size:clamp(22px,3vw,30px);line-height:1.1;margin:0 0 4px}
header p{margin:0 0 10px;color:var(--sub);font-size:13px}
.bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.bar button{font:inherit;font-size:13px;min-height:34px;padding:4px 12px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:var(--ink);cursor:pointer;display:inline-flex;align-items:center;gap:6px}
.bar button[aria-pressed=true]{border-color:var(--acc);box-shadow:inset 0 0 0 1px var(--acc)}
#q{font:inherit;font-size:13px;min-height:34px;padding:4px 12px;border-radius:999px;border:1px solid var(--line);background:var(--card);color:var(--ink);width:min(220px,100%)}
.bar button:focus-visible,#q:focus-visible,.nd:focus-visible,.tg:focus-visible,a:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.dot{width:10px;height:10px;border-radius:50%;display:inline-block;flex:none}
main{flex:1;display:grid;grid-template-columns:minmax(0,1fr) minmax(300px,400px);min-height:0}
#wrap{overflow:auto;position:relative}
#canvas{position:relative}
#edges{position:absolute;left:0;top:0;pointer-events:none}
#edges path{fill:none;stroke:var(--line);stroke-width:1.5}
.nd{position:absolute;height:36px;display:flex;align-items:center;gap:7px;padding:0 8px 0 10px;border-radius:7px;border:1.5px solid var(--line);background:var(--card);color:var(--ink);font:inherit;font-size:13px;text-align:left;cursor:pointer;white-space:nowrap;overflow:hidden}
.nd span.t{overflow:hidden;text-overflow:ellipsis;flex:1}
.nd.cat{font-weight:700}
/*__STATUS_CSS__*/
.nd.sel{box-shadow:0 0 0 3px var(--acc)}
.nd.hit{outline:2px dashed var(--acc);outline-offset:2px}
.tg{position:absolute;width:26px;height:26px;border-radius:50%;border:1px solid var(--line);background:var(--card);color:var(--sub);font-size:12px;cursor:pointer;display:flex;align-items:center;justify-content:center;padding:0}
aside{border-left:1px solid var(--line);background:var(--panel);overflow:auto;padding:16px 18px 40px}
.crumb{font-size:12px;color:var(--sub)}
aside h2{font-size:20px;line-height:1.3;margin:4px 0 8px}
.meta{display:flex;flex-wrap:wrap;gap:6px 12px;font-size:12px;color:var(--sub);margin-bottom:8px}
.badge{display:inline-flex;align-items:center;gap:5px;padding:1px 8px;border-radius:5px;border:1px solid var(--line);color:var(--ink);background:var(--card)}
aside h3{font-size:12px;color:var(--sub);font-weight:700;margin:16px 0 4px}
aside p,aside li{font-size:14px}
aside ul,aside ol{padding-left:1.3em;margin:4px 0}
aside table{border-collapse:collapse;font-size:13px;margin:4px 0;display:block;overflow-x:auto}
aside th,aside td{border:1px solid var(--line);padding:3px 7px;text-align:left;vertical-align:top}
blockquote{margin:6px 0;padding:2px 10px;border-left:3px solid var(--line);color:var(--sub)}
pre{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:6px;padding:8px 10px;font-size:12.5px;line-height:1.5}
code{font-family:ui-monospace,"SFMono-Regular",Menlo,Consolas,monospace;font-size:.92em;overflow-wrap:anywhere}
a{color:var(--acc)}
.links a{display:inline-block;margin:2px 10px 2px 0}
.file{margin-top:22px;padding-top:10px;border-top:1px dashed var(--line);font-size:12px;color:var(--sub)}
.flowlink{font-weight:700}
.empty{color:var(--sub);font-size:13px;padding:16px}
@media(max-width:860px){body{overflow:auto;height:auto}main{grid-template-columns:1fr}#wrap{height:62vh;border-bottom:1px solid var(--line)}aside{border-left:0}}
@media(prefers-reduced-motion:no-preference){.nd{transition:box-shadow .15s}}
</style>
</head>
<body>
<header>
<h1>__TITLE__</h1>
<p>__DESC__<!--__FLOWLINK__--></p>
<div class="bar" id="bar"></div>
</header>
<main>
<div id="wrap"><div id="canvas"><svg id="edges"></svg></div></div>
<aside id="panel"></aside>
</main>
<script>
{
const C = /*__CONFIG__*/null;
const N = /*__DATA__*/null;
const LABEL = Object.fromEntries(C.statuses.map(s => [s.id, s.label]));
const W = innerWidth < 600 ? 180 : 232, H = 36, GX = 54, GY = 8, PAD = 16;
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const open = new Set(["ROOT"]);
const filt = new Set();
let q = "", sel = "ROOT";
const canvas = document.getElementById("canvas"), svg = document.getElementById("edges"), panel = document.getElementById("panel"), bar = document.getElementById("bar");

bar.innerHTML = C.statuses.map(s => `<button data-s="${esc(s.id)}" aria-pressed="false"><span class="dot d-${esc(s.id)}"></span>${esc(s.label)} <b>${Object.values(N).filter(n => n.status === s.id).length}</b></button>`).join("")
  + `<button id="b-open">すべて開く</button><button id="b-cat">分類だけ表示</button><input id="q" type="search" placeholder="検索（ID・題名・本文）" aria-label="検索">`;

const active = () => filt.size || q;
const self = n => (!filt.size || filt.has(n.status)) && (!q || n.text.includes(q)) && n.id !== "ROOT";
const memo = new Map();
const hasMatch = id => { if (!memo.has(id)) memo.set(id, self(N[id]) || N[id].children.some(hasMatch)); return memo.get(id); };
const kids = id => active() ? N[id].children.filter(hasMatch) : N[id].children;
const isOpen = id => active() ? true : open.has(id);

function layout() {
  const pos = {}; let row = 0, maxD = 0;
  const walk = (id, d) => {
    maxD = Math.max(maxD, d);
    const ch = isOpen(id) ? kids(id) : [];
    if (!ch.length) { pos[id] = {d, y: row++}; return; }
    ch.forEach(c => walk(c, d + 1));
    pos[id] = {d, y: (pos[ch[0]].y + pos[ch[ch.length - 1]].y) / 2};
  };
  walk("ROOT", 0);
  return {pos, rows: row, maxD};
}

function draw() {
  memo.clear();
  const {pos, rows, maxD} = layout();
  const X = d => PAD + d * (W + GX), Y = y => PAD + y * (H + GY);
  const w = X(maxD) + W + PAD + 30, h = Y(rows) + PAD;
  canvas.style.width = w + "px"; canvas.style.height = h + "px";
  svg.setAttribute("width", w); svg.setAttribute("height", h);
  let paths = "", out = "";
  for (const id in pos) {
    const n = N[id], p = pos[id], x = X(p.d), y = Y(p.y);
    for (const c of (isOpen(id) ? kids(id) : [])) {
      const r = pos[c], x1 = x + W, y1 = y + H / 2, x2 = X(r.d), y2 = Y(r.y) + H / 2, m = (x1 + x2) / 2;
      paths += `<path d="M${x1} ${y1}C${m} ${y1} ${m} ${y2} ${x2} ${y2}"/>`;
    }
    const cls = ["nd", n.status ? "s-" + n.status : "cat", id === sel ? "sel" : "", q && self(n) ? "hit" : ""].join(" ");
    const label = id === "ROOT" ? "★ " + n.title : (id + " " + n.title);
    out += `<button class="${cls}" data-id="${esc(id)}" style="left:${x}px;top:${y}px;width:${W}px" title="${esc(label)}">${n.status ? `<span class="dot d-${esc(n.status)}"></span>` : ""}<span class="t">${esc(label)}</span></button>`;
    if (n.children.length && !active())
      out += `<button class="tg" data-tg="${esc(id)}" aria-label="${open.has(id) ? "閉じる" : "開く"}" style="left:${x + W + 3}px;top:${y + 5}px">${open.has(id) ? "◂" : "▸"}</button>`;
  }
  svg.innerHTML = paths;
  for (const el of canvas.querySelectorAll(".nd,.tg")) el.remove();
  canvas.insertAdjacentHTML("beforeend", out);
}

const link = id => `<a href="#${esc(id)}" class="nl" data-id="${esc(id)}">${esc(id)}</a> ${esc(N[id].title)}`;
function showPanel() {
  const n = N[sel];
  const chain = []; for (let p = n.parent; p; p = N[p].parent) chain.unshift(p);
  let h = `<div class="crumb">${chain.map(p => `<a href="#${esc(p)}" class="nl" data-id="${esc(p)}">${p === "ROOT" ? "★" : esc(p)}</a>`).join(" › ")}</div>`;
  h += `<h2>${sel === "ROOT" ? "" : esc(sel) + " "}${esc(n.title)}</h2><div class="meta">`;
  if (n.status) h += `<span class="badge"><span class="dot d-${esc(n.status)}"></span>${esc(LABEL[n.status])}</span>`;
  const known = new Set(C.fields.map(f => f.key));
  for (const f of C.fields) if (n.fields[f.key]) h += `<span>${esc(f.label)}：${f.code ? `<code>${esc(n.fields[f.key])}</code>` : esc(n.fields[f.key])}</span>`;
  for (const k in n.fields) if (!known.has(k)) h += `<span>${esc(k)}：${esc(n.fields[k])}</span>`;
  h += `</div>` + n.html;
  const sec = (t, ids) => ids.length ? `<h3>${esc(t)}</h3><div class="links">${ids.map(link).join("<br>")}</div>` : "";
  for (const r of C.relations) h += sec(r.label, n.rel[r.key]) + sec(r.reverse, n.rev[r.key]);
  h += sec(C.related_label, n.related) + sec(C.children_label, n.children);
  if (n.inflow) h += `<p><a href="flow.html#${esc(n.id)}">流れ図でこの項目を開く →</a></p>`;
  if (n.file) h += `<div class="file">ファイル：<code>${esc(n.file)}</code><br>状態を変えるときは <code>status:</code> を ${C.statuses.map(s => `<code>${esc(s.id)}</code>`).join(" / ")} に書き換えて生成し直す。</div>`;
  panel.innerHTML = h;
  panel.scrollTop = 0;
}

function select(id, scroll) {
  if (!N[id]) return;
  sel = id;
  for (let p = N[id].parent; p; p = N[p].parent) open.add(p);
  memo.clear();
  if (active() && !hasMatch(id) && id !== "ROOT") { filt.clear(); q = ""; document.getElementById("q").value = ""; syncChips(); }
  draw(); showPanel();
  if (scroll) canvas.querySelector(`.nd[data-id="${CSS.escape(id)}"]`)?.scrollIntoView({block: "nearest", inline: "nearest"});
}
const syncChips = () => { for (const b of bar.querySelectorAll("[data-s]")) b.setAttribute("aria-pressed", filt.has(b.dataset.s)); };

canvas.addEventListener("click", e => {
  const t = e.target.closest(".tg");
  if (t) { const id = t.dataset.tg; open.has(id) ? open.delete(id) : open.add(id); draw(); return; }
  const b = e.target.closest(".nd"); if (!b) return;
  const id = b.dataset.id;
  if (N[id].children.length && !open.has(id)) open.add(id);
  history.replaceState(null, "", "#" + id);
  select(id, false);
  if (innerWidth <= 860) panel.scrollIntoView({block: "start"});
});
panel.addEventListener("click", e => {
  const a = e.target.closest("a.nl"); if (!a) return;
  e.preventDefault(); history.replaceState(null, "", "#" + a.dataset.id); select(a.dataset.id, true);
});
bar.addEventListener("click", e => {
  const b = e.target.closest("button"); if (!b) return;
  if (b.dataset.s) { filt.has(b.dataset.s) ? filt.delete(b.dataset.s) : filt.add(b.dataset.s); syncChips(); }
  else if (b.id === "b-open") { filt.clear(); syncChips(); Object.keys(N).forEach(k => open.add(k)); }
  else if (b.id === "b-cat") { filt.clear(); syncChips(); open.clear(); open.add("ROOT"); }
  draw();
});
document.getElementById("q").addEventListener("input", e => { q = e.target.value.trim().toLowerCase(); draw(); });
addEventListener("hashchange", () => select(decodeURIComponent(location.hash.slice(1)), true));
addEventListener("claude:export", e => e.detail.setRows("#canvas", Object.values(N).filter(n => n.id !== "ROOT").map(n => {
  const row = {"ID": n.id, "項目": n.title, "親": n.parent || "", "状態": LABEL[n.status] || ""};
  for (const f of C.fields) row[f.label] = n.fields[f.key] || "";
  for (const r of C.relations) row[r.label] = n.rel[r.key].join(" ");
  row[C.related_label] = n.related.join(" ");
  return row;
})));

const start = decodeURIComponent(location.hash.slice(1));
if (!N[start]) for (const id of C.open) if (N[id]) open.add(id);
select(N[start] ? start : "ROOT", true);
}
</script>
</body>
</html>
'''


FLOW_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{color-scheme:light dark;
--bg:light-dark(#ffffff,#16181c);--ink:light-dark(#1d2024,#e6e8eb);--sub:light-dark(#5b626b,#a2a9b3);
--line:light-dark(#d5d9de,#353a42);--panel:light-dark(#f5f6f8,#1d2025);--band:light-dark(#fafbfc,#1a1c20);
--hi:light-dark(#1f5fd6,#6ea2ff);
--green:light-dark(#e3f4e6,#173322);--greenb:light-dark(#2f9a4c,#58c27a);
--blue:light-dark(#e2ecfb,#18263d);--blueb:light-dark(#2f6fd6,#6ea2ff);
--yellow:light-dark(#fff2cc,#3d3415);--yellowb:light-dark(#c99a16,#e6c25a);
--gray:light-dark(#eef0f2,#24282e);--grayb:light-dark(#a4abb5,#6c737e);
--red:light-dark(#fde4e4,#3d1a1a);--redb:light-dark(#d23c3c,#ef7a7a);
--purple:light-dark(#efe6fb,#2a1f3d);--purpleb:light-dark(#7b4fd0,#b08cf0);
--orange:light-dark(#fde9d7,#3d2a17);--orangeb:light-dark(#d9782a,#f0a565);
--teal:light-dark(#dcf3f1,#163331);--tealb:light-dark(#22958a,#5cc8bd)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Hiragino Sans","Noto Sans JP","Yu Gothic UI",sans-serif}
header{padding:18px 24px 12px;border-bottom:1px solid var(--line)}
h1{font-size:26px;line-height:1.15;margin:0 0 4px}
header p{margin:0;color:var(--sub);font-size:13px}
header a{color:var(--hi)}
.bar{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px;align-items:center}
.bar button{font:inherit;font-size:13px;border:1px solid var(--line);background:var(--bg);color:var(--ink);border-radius:999px;padding:6px 12px;cursor:pointer;min-height:36px}
.bar button:focus-visible,.nd:focus-visible{outline:2px solid var(--hi);outline-offset:2px}
.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;color:var(--sub)}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:4px;vertical-align:1px}
main{display:grid;grid-template-columns:minmax(0,1fr) 380px;height:calc(100vh - 118px)}
.scroll{overflow:auto;position:relative}
#flow{position:relative;padding:0 16px 40px}
#svg{position:absolute;left:0;top:0;pointer-events:none;overflow:visible}
.head,.row{display:grid;column-gap:64px}
.head{position:sticky;top:0;z-index:2;background:var(--bg);padding:12px 0 8px;border-bottom:1px solid var(--line)}
.head div{font-weight:700;font-size:15px}.head small{display:block;font-weight:400;font-size:12px;color:var(--sub)}
.row{padding:14px 0;border-bottom:1px solid var(--line)}
.row:nth-child(odd){background:var(--band)}
.rl{font-weight:700;font-size:14px;padding-top:6px;cursor:pointer}
.rl:hover{color:var(--hi)}
.cell{display:flex;flex-direction:column;gap:8px;position:relative;z-index:1}
.nd{border:1px solid var(--grayb);background:var(--gray);border-radius:8px;padding:6px 9px;font-size:13px;line-height:1.35;cursor:pointer;text-align:left;color:var(--ink);font-family:inherit;width:100%}
.nd b{font-weight:600;color:var(--sub);margin-right:4px;font-size:12px}
.nd.on{outline:2px solid var(--hi);outline-offset:1px}
.dim .nd:not(.lit){opacity:.28}
.dim .rl{opacity:.5}
path{fill:none;stroke:var(--grayb);stroke-width:1.3;opacity:.55}
path.lit{stroke:var(--hi);stroke-width:2.2;opacity:1}
.dim path:not(.lit){opacity:.12}
aside{border-left:1px solid var(--line);background:var(--panel);overflow:auto;padding:18px 20px 40px}
aside h2{font-size:19px;line-height:1.3;margin:4px 0 8px}
aside h2 b{color:var(--sub);font-weight:600;margin-right:6px}
aside h3,aside h4{font-size:13px;margin:16px 0 6px;color:var(--sub)}
aside p{margin:6px 0}aside ul,aside ol{margin:6px 0;padding-left:20px}
aside table{border-collapse:collapse;font-size:13px}aside td,aside th{border:1px solid var(--line);padding:3px 6px}
aside code{font-size:12px;background:var(--bg);padding:1px 4px;border-radius:4px;overflow-wrap:anywhere}
aside a{color:var(--hi)}
.badge{display:inline-block;font-size:12px;border:1px solid var(--line);border-radius:999px;padding:1px 8px;margin-right:6px;background:var(--bg)}
.meta{font-size:12px;color:var(--sub);margin:3px 0}
.links{margin:10px 0}.links div{font-size:13px;margin:3px 0}
.hint{color:var(--sub);font-size:13px}
@media(max-width:900px){main{grid-template-columns:1fr;height:auto}aside{border-left:0;border-top:1px solid var(--line)}.scroll{max-height:70vh}}
</style>
</head>
<body>
<header>
<h1>__TITLE__</h1>
<p>__DESC__ <a href="map.html">木のマップへ</a></p>
<div class="bar"><button id="clear" type="button">選択を外す</button><span class="legend" id="legend"></span></div>
</header>
<main>
<div class="scroll" id="sc"><div id="flow"><svg id="svg"></svg><div class="head" id="head"></div><div id="rows"></div></div></div>
<aside id="side"><p class="hint">左の項目を選ぶと、ここに詳細が出ます。分野名を選ぶと、その分野の項目と線が光ります。</p></aside>
</main>
<script>
{
const D = /*__DATA__*/null;
document.documentElement.style.setProperty("--cols", D.cols.length);
document.head.insertAdjacentHTML("beforeend", `<style>.head,.row{grid-template-columns:118px repeat(${D.cols.length},minmax(0,1fr))}#flow{min-width:${150 + D.cols.length * 240}px}</style>`);
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const N = Object.fromEntries(D.items.map(n => [n.id, n]));
const st = Object.fromEntries(D.statuses.map(s => [s.id, s]));
const up = {}, down = {};
D.items.forEach(n => { up[n.id] = []; down[n.id] = []; });
D.edges.forEach(([a, b]) => { down[a].push(b); up[b].push(a); });

$("legend").innerHTML = D.statuses.map(s => `<span><span class="dot" style="background:var(--${s.color}b)"></span>${esc(s.label)}</span>`).join("");
$("head").innerHTML = "<div></div>" + D.cols.map(c => `<div>${esc(c.label)}<small>${esc(c.sub)}</small></div>`).join("");
$("rows").innerHTML = D.rows.map(r => `<div class="row"><div class="rl" data-row="${esc(r.id)}">${esc(r.title)}</div>` +
  D.cols.map((_, ci) => `<div class="cell">` + D.items.filter(n => n.row === r.id && n.col === ci).map(n => {
    const s = st[n.status];
    const sty = s ? `background:var(--${s.color});border-color:var(--${s.color}b)` : "";
    return `<button type="button" class="nd" id="n-${esc(n.id)}" data-id="${esc(n.id)}" style="${sty}"><b>${esc(n.id)}</b>${esc(n.title)}</button>`;
  }).join("") + `</div>`).join("") + `</div>`).join("");

const svg = $("svg"), flow = $("flow");
let paths = [];
function draw() {
  const fr = flow.getBoundingClientRect();
  svg.setAttribute("width", flow.scrollWidth); svg.setAttribute("height", flow.scrollHeight);
  svg.innerHTML = D.edges.map(([a, b]) => {
    const ra = $("n-" + a).getBoundingClientRect(), rb = $("n-" + b).getBoundingClientRect();
    const x1 = ra.right - fr.left, y1 = ra.top + ra.height / 2 - fr.top;
    const x2 = rb.left - fr.left, y2 = rb.top + rb.height / 2 - fr.top;
    const dx = Math.max(30, (x2 - x1) / 2);
    return `<path data-a="${esc(a)}" data-b="${esc(b)}" d="M${x1},${y1} C${x1 + dx},${y1} ${x2 - dx},${y2} ${x2},${y2}"/>`;
  }).join("");
  paths = [...svg.querySelectorAll("path")];
  mark();
}
let lit = null, sel = null;
function reach(start, g) {
  const seen = new Set(), st = [...start];
  while (st.length) { const x = st.pop(); if (seen.has(x)) continue; seen.add(x); g[x].forEach(y => st.push(y)); }
  return seen;
}
function mark() {
  flow.classList.toggle("dim", !!lit);
  document.querySelectorAll(".nd").forEach(e => { e.classList.toggle("lit", !!lit && lit.has(e.dataset.id)); e.classList.toggle("on", e.dataset.id === sel); });
  paths.forEach(p => p.classList.toggle("lit", !!lit && lit.has(p.dataset.a) && lit.has(p.dataset.b)));
}
function fieldRows(n) {
  return D.fields.filter(f => n.fields[f.key]).map(f => `<div class="meta">${esc(f.label)}：${esc(n.fields[f.key])}</div>`).join("");
}
const li = id => `<div><a href="#${esc(id)}" data-id="${esc(id)}">${esc(id)}</a> ${esc(N[id].title)}</div>`;
function select(id) {
  const n = N[id]; if (!n) return;
  sel = id;
  lit = new Set([...reach([id], up), ...reach([id], down)]);
  const s = st[n.status];
  $("side").innerHTML = `<h2><b>${esc(n.id)}</b>${esc(n.title)}</h2>` +
    (s ? `<span class="badge"><span class="dot" style="background:var(--${s.color}b)"></span>${esc(s.label)}</span>` : "") +
    fieldRows(n) +
    (up[id].length ? `<h3>${esc(D.up)}</h3><div class="links">${up[id].map(li).join("")}</div>` : "") +
    (down[id].length ? `<h3>${esc(D.down)}</h3><div class="links">${down[id].map(li).join("")}</div>` : "") +
    n.html + `<p><a href="map.html#${esc(id)}">木のマップでこの項目を開く</a></p>`;
  mark();
  const e = $("n-" + id); if (e && !inView(e)) e.scrollIntoView({block: "center", inline: "nearest"});
}
function inView(e) { const r = e.getBoundingClientRect(), s = $("sc").getBoundingClientRect(); return r.top >= s.top && r.bottom <= s.bottom; }
function selectRow(rid) {
  sel = null;
  const ids = D.items.filter(n => n.row === rid).map(n => n.id);
  lit = new Set(ids);
  const r = D.rows.find(r => r.id === rid);
  $("side").innerHTML = `<h2>${esc(r.title)}</h2>` + D.cols.map((c, ci) => {
    const xs = D.items.filter(n => n.row === rid && n.col === ci);
    return `<h3>${esc(c.label)}</h3><div class="links">${xs.length ? xs.map(n => li(n.id)).join("") : "<div>なし</div>"}</div>`;
  }).join("");
  mark();
}
document.addEventListener("click", e => {
  const a = e.target.closest("[data-id]");
  if (a && N[a.dataset.id]) { e.preventDefault(); history.replaceState(null, "", "#" + a.dataset.id); select(a.dataset.id); return; }
  const r = e.target.closest("[data-row]");
  if (r) { selectRow(r.dataset.row); }
});
$("clear").addEventListener("click", () => { sel = null; lit = null; history.replaceState(null, "", location.pathname); $("side").innerHTML = '<p class="hint">左の項目を選ぶと、ここに詳細が出ます。</p>'; mark(); });
addEventListener("hashchange", () => select(decodeURIComponent(location.hash.slice(1))));
const ro = new ResizeObserver(draw); ro.observe(flow);
draw();
if (location.hash) select(decodeURIComponent(location.hash.slice(1)));
}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
