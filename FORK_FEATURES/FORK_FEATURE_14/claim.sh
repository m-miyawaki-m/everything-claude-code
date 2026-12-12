#!/bin/sh
# 着手の宣言：リモートに issue-<番号> ブランチを作成する。既にあれば失敗する。
# 使い方: sh claim.sh <Issue 番号>
# 終了コード: 0 取得成功 / 1 他の担当が取得済み / 2 着手できない（閉じている・PR・依存先が未完了・同名 head の PR あり）/ 3 その他のエラー
set -u
R="${R:-m-miyawaki-m/everything-claude-code}"
N="${1:-}"
case "$N" in ''|*[!0-9]*) echo "使い方: sh claim.sh <Issue 番号>" >&2; exit 3 ;; esac

# 事前確認（原子的ではない。取りこぼしを減らすための確認で、排他は下の作成で保証する）
INFO=$(gh api "repos/$R/issues/$N" --jq '[.state, (.pull_request != null)] | @tsv') || exit 3
STATE=$(printf '%s' "$INFO" | cut -f1)
IS_PR=$(printf '%s' "$INFO" | cut -f2)
if [ "$IS_PR" = true ]; then echo "着手不可: #$N は PR" >&2; exit 2; fi
if [ "$STATE" != open ]; then echo "着手不可: #$N は $STATE" >&2; exit 2; fi
# 依存先（GitHub の blocked_by）は、すべて completed で閉じていること。not planned で閉じた依存先も未完了とみなす
PENDING=$(gh api "repos/$R/issues/$N/dependencies/blocked_by" --jq '[.[] | select(.state != "closed" or .state_reason != "completed") | "#\(.number)"] | join(" ")') || exit 3
if [ -n "$PENDING" ]; then echo "着手不可: #$N の依存先が未完了: $PENDING" >&2; exit 2; fi
# 同名の head を持つ PR（開閉を問わない）があれば、ブランチが消えていても着手済み・完了済みとみなす
PRS=$(gh api "repos/$R/pulls?head=${R%%/*}:issue-$N&state=all" --jq '[.[] | "#\(.number)(\(.state))"] | join(" ")') || exit 3
if [ -n "$PRS" ]; then echo "着手不可: issue-$N を head とする PR がある: $PRS" >&2; exit 2; fi

# 排他：ref の作成は、同名の ref が既にあると 422 で失敗する
SHA=$(gh api "repos/$R/git/ref/heads/fork" --jq .object.sha) || exit 3
if OUT=$(gh api -X POST "repos/$R/git/refs" -f ref="refs/heads/issue-$N" -f sha="$SHA" --jq .ref 2>&1); then
  echo "取得成功: issue-$N（基点 fork ${SHA%"${SHA#???????}"}）"
  exit 0
fi
case "$OUT" in
  *"Reference already exists"*) echo "取得失敗: issue-$N は既にある。着手しない" >&2; exit 1 ;;
  *) echo "エラー: $OUT" >&2; echo "ref の有無を確認する: gh api repos/$R/git/ref/heads/issue-$N（あっても自分が作ったとは限らない。着手コメントと割り当て記録で確かめる）" >&2; exit 3 ;;
esac
