#!/bin/sh
# 推奨方式（claude -p・dontAsk・読み取り専用）でレビュー担当を起動する。README.md の「推奨：非対話で起動する」を参照。
# 使い方: sh run-review.sh <埋めた依頼文> <結果ファイル> [再開するセッション ID]
#   レビュー用のチェックアウトで実行する（そこが作業ディレクトリになる）。結果ファイルは完了時に置くため、空でないことで待てる。
# 終了コード: 0 完了・作業ツリーに変更なし / 1 作業ツリーに変更あり（結果を使う前に調べる）
#             2 引数・依頼文の誤り、.git の中での実行など（起動しない）
#             3 起動・実行の失敗、結果がエラー、または git status の失敗（起動前・終了後）
set -u
P="${1:-}"; O="${2:-}"; SID="${3:-}"
if [ -z "$P" ] || [ -z "$O" ]; then echo "使い方: sh run-review.sh <埋めた依頼文> <結果ファイル> [再開するセッション ID]" >&2; exit 2; fi
if [ ! -s "$P" ]; then echo "依頼文がないか空: $P" >&2; exit 2; fi
if grep -n '〈' "$P" >&2; then echo "依頼文に未記入の〈〉がある（上の行）" >&2; exit 2; fi
if [ -e "$O" ]; then echo "結果ファイルが既にある: $O（上書きしない。別の名前を指定する）" >&2; exit 2; fi
# .git の中では終了コード0で false を出すため、出力が true であることを確かめる
if [ "$(git rev-parse --is-inside-work-tree 2>/dev/null)" != true ]; then echo "git のチェックアウト内（.git の中は不可）で実行する" >&2; exit 2; fi
# 結果ファイルはチェックアウトの外に置く（中に置くと、それ自体が終了後の確認で変更として出る）
TOP=$(cd "$(git rev-parse --show-toplevel)" && pwd -P)
OD=$(cd "$(dirname "$O")" 2>/dev/null && pwd -P) || { echo "結果ファイルの置き場所がない: $(dirname "$O")" >&2; exit 2; }
case "$OD/" in "$TOP"/*) echo "結果ファイルがレビュー用のチェックアウト内にある: $O（外に置く）" >&2; exit 2 ;; esac
# --untracked-files=all は、設定 status.showUntrackedFiles に関係なく未追跡ファイルを出すため
# git status の失敗は「変更なし」と区別して終了コード3にする（出力が空でも変更なしとは限らない）
ST='git status --short --untracked-files=all'
CHG=$($ST) || { echo "git status が失敗した（起動前）" >&2; exit 3; }
if [ -n "$CHG" ]; then echo "作業ツリーに変更がある。終了後の確認ができないため起動しない" >&2; printf '%s\n' "$CHG" >&2; exit 2; fi

ALLOW='Bash(gh pr view *) Bash(gh pr diff *) Bash(gh pr checks *) Bash(gh issue view *) Bash(git log *) Bash(git show *) Bash(git diff *) WebFetch(domain:code.claude.com)'
DENY='Edit Write NotebookEdit mcp__* Bash(git diff *--output*) Bash(git log *--output*) Bash(git show *--output*)'
EXTRA="${REVIEW_ALLOW_EXTRA:-}"   # その回だけ許可を足す（README 参照）。空白区切り
[ -n "$EXTRA" ] && ALLOW="$ALLOW $EXTRA"

# 結果は一時ファイルに書き、完了後に移す。途中で結果ファイルが空のまま存在することはない
# 標準入力は閉じる（端末から実行すると claude -p が入力を3秒待つ警告を出すため）
T="$O.part.$$"
trap 'rm -f "$T"' EXIT
if [ -n "$SID" ]; then set -- --resume "$SID"; else set --; fi
CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 claude -p --setting-sources "" --permission-mode dontAsk "$@" \
  --allowedTools "$ALLOW" --disallowedTools "$DENY" \
  --output-format json "$(cat "$P")" < /dev/null > "$T"
RC=$?
if [ ! -s "$T" ]; then echo "claude が結果を返さなかった（終了コード $RC）" >&2; exit 3; fi
mv "$T" "$O"

# 1行目にセッション ID、以降にレビュー結果を出す
node -e '
const j = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"));
console.log("session_id: " + j.session_id);
console.log(j.result || "");
if (j.is_error || j.subtype !== "success") { console.error("結果がエラー: " + j.subtype); process.exit(3); }
' "$O" || exit 3

# レビュー終了後の確認
CHG=$($ST) || { echo "git status が失敗した（終了後）。作業ツリーを確認できないため、結果を使う前に調べる" >&2; exit 3; }
if [ -n "$CHG" ]; then echo "作業ツリーに変更がある。結果を使う前に調べる:" >&2; printf '%s\n' "$CHG" >&2; exit 1; fi
echo "git status --short --untracked-files=all: 変更なし"
