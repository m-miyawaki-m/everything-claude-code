# 作業の割り当てと重複着手防止、並行実行の手順

Issue #14 ｜ 2026-12-12 ｜ 対象ブランチ `fork` ｜ 確認した Herdr 0.9.5・gh 2.45.0 ｜ 調査した公式版 [4adeee6](https://github.com/affaan-m/ECC/tree/4adeee6732a12d1540f49a4d50a38ce8c97f9a53)

進行役が Issue を作業担当に割り当て、同じ Issue に二重に着手しないための手順と、Herdr で最大3件を並行する手順を定める。**着手の宣言は、リモートにブランチ `issue-<番号>` を作ることとする。** 同名のブランチが既にあれば GitHub が作成を拒否する（422）。同時に宣言した場合も一方だけが成功することを、3並列×5回の試行で確かめた。人が読む記録として、成功した側が [#16 の着手コメント](../FORK_FEATURE_16/comment-start.md)を残す。

## ファイル

| ファイル | 使う場面 |
|---|---|
| [claim.sh](claim.sh) | 着手を宣言する。Issue の状態と依存先を確かめてから、`issue-<番号>` を作る |

## 着手の宣言

### 比較

同じ GitHub アカウントで複数の Claude Code セッションが動く前提で比べた。

| 方法 | 同時に宣言したとき | 採否 |
|---|---|---|
| 担当者（assignee） | 両方成功する。全セッションが同じアカウントのため、誰が取ったかも区別できない | 不採用 |
| ラベル | 両方成功する。付与は何度でも成功し、先に付いていても失敗しない | 不採用 |
| 着手コメント | 両方投稿できる。「最も古いコメントが勝ち」と決めれば判定できるが、投稿後に読み直して負けた側が取り下げる2段階が要る | 記録として併用 |
| 公式の [epic-claim](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/commands/epic-claim.md#L9-L20) | Issue を読み、未取得なら本文とラベルを書き換える（[actions.js L46-L81](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/scripts/lib/github-coordination/actions.js#L46-L81)）。読んでから書くまでの間に他方も読めば、両方成功する（確認は [state.js L209-L217](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/scripts/lib/github-coordination/state.js#L209-L217) のみ）。公式自身もこの競合をコメントで認めている（[actions.js L37-L45](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/scripts/lib/github-coordination/actions.js#L37-L45)）。`coordination:*` ラベルの作成（[設定](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/config/github-native-coordination.json#L4-L16)）も要る | 不採用 |
| **リモートブランチの作成** | **一方だけ成功した（試行）。** 2件目以降は `Reference already exists`（422）で失敗する | **採用** |

担当者とラベルは試行で両方成功することを確かめた（後述の検証）。ブランチの作成には REST API の [Create a reference](https://docs.github.com/en/rest/git/refs#create-a-reference) を使う。既存の ref への作成が 422 で失敗することは実行して確かめた。同時に作成したときの排他は、git の ref 更新が原子的であることに基づき、試行で確認した。ドキュメントが同時実行時の振る舞いまで保証しているかは確かめていない。`git push origin <SHA>:refs/heads/issue-<番号>` は使わない。同じ SHA を後から push すると `Everything up-to-date` で成功し、取得済みかを判別できない（試行で確認）。

採用した方法の利点は、作業に必要なブランチがそのまま宣言になることと、リポジトリ設定（ラベルの作成など）を変えずに済むこと。ブランチの push では fork 宛ての必須チェック（[#13](../FORK_FEATURE_13/README.md)）は動かない（`pull_request` でだけ起動する）。

### 手順

1. 着手する側（通常は進行役）が宣言する。終了コードで分岐する。

   ```sh
   sh FORK_FEATURES/FORK_FEATURE_14/claim.sh 〈番号〉
   ```

   | 終了コード | 意味 | 次の操作 |
   |---|---|---|
   | 0 | 取得成功。`issue-<番号>` を最新の `fork` から作った | 手順2へ |
   | 1 | 他の担当が取得済み | 着手しない。別の Issue を選ぶ |
   | 2 | 着手できない（閉じている、PR である、依存先が未完了、`issue-<番号>` を head とする PR が既にある） | 着手しない。依存先の完了を待つ。PR があるなら進行役が状況を確かめる |
   | 3 | その他のエラー | 表示された確認コマンドでブランチの有無を確かめる。ブランチがあっても自分が作ったとは限らない（通信エラーの間に他者が作った可能性がある。同じ SHA から作るため中身では区別できない）。取得済み（他者の可能性あり）として扱い、Issue の着手コメントと進行役の割り当て記録で確かめてから着手する。やみくもに再実行しない |

2. 宣言したブランチから作業用の worktree を作る。

   ```sh
   git fetch origin
   git worktree add -b issue-〈番号〉 〈worktree の場所〉 origin/issue-〈番号〉
   ```

3. 作業担当を起動し（下の「Herdr で並行する」）、作業担当が最初に [comment-start.md](../FORK_FEATURE_16/comment-start.md) で着手コメントを残す。

- **取り下げ**　PR を作る前に着手をやめる場合は、進行役が理由を Issue に書いてから `gh api -X DELETE repos/m-miyawaki-m/everything-claude-code/git/refs/heads/issue-〈番号〉` で削除する。PR を作った後は削除しない（PR があれば `claim.sh` は宣言しないため、PR を閉じて作業し直すかは進行役が判断する）。
- **マージ後もブランチを残す**　排他と復元は `issue-<番号>` が残ることを前提にする。マージ後に `issue-*` を削除しない。リポジトリの「マージ時に head ブランチを自動削除」（`delete_branch_on_merge`、2026-12-12 時点で無効）も有効にしない。万一ブランチが消えても、`claim.sh` は同名の head を持つ PR（開閉を問わない）があれば終了コード2で止まる。
- **マージ後の追加作業**　同じ Issue で追加の修正が要るときは、進行役が判断して別名のブランチ（例 `issue-13-update-branch`）を使う。宣言の対象は最初のブランチだけ。
- **宣言後に `fork` が進んだとき**　`fork` は最新の base を必須にしている（strict、[FORK_FEATURE_13](../FORK_FEATURE_13/README.md)）。PR を作った後に `fork` が進んだら、PR を最新の `fork` に追従させ、チェックの再実行を待つ。gh 2.45 には `gh pr update-branch` がないため REST API を使う（[試行記録 2](https://github.com/m-miyawaki-m/everything-claude-code/issues/14#issuecomment-7651390012)）。

  ```sh
  gh api -X PUT repos/m-miyawaki-m/everything-claude-code/pulls/〈PR 番号〉/update-branch
  gh pr checks 〈PR 番号〉 --repo m-miyawaki-m/everything-claude-code --watch
  ```

- #12〜#16 はこの手順を決める前に着手し、ブランチを `git push` で作った。どれもブランチと PR があるため、`claim.sh` は着手不可（終了コード2）と判定する。

## 依存の書き方

依存先 A のマージ後にだけ C に着手できるよう、二つの場所に書く。

1. **Issue 本文**（人が読む）　[issue.md](../FORK_FEATURE_16/issue.md) の本文に「依存」の節を設け、`- #A（fork へのマージ後に着手）` と書く。
2. **GitHub の依存関係**（`claim.sh` が読む）　C を「A に blocked by」として登録する（[公式: Issue dependencies](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/creating-issue-dependencies)）。番号ではなく内部の ID を渡す。

   ```sh
   R=m-miyawaki-m/everything-claude-code
   gh api -X POST repos/$R/issues/〈C〉/dependencies/blocked_by -F issue_id=$(gh api repos/$R/issues/〈A〉 --jq .id)
   ```

`claim.sh` は依存先が**すべて `completed` で閉じている**ときだけ宣言する（[API: List dependencies an issue is blocked by](https://docs.github.com/en/rest/issues/issue-dependencies#list-dependencies-an-issue-is-blocked-by)）。GitHub 自体は依存先が not planned で閉じても依存を解除済みとみなす（試行で確認）。そこで次を約束にする。

- 進行役は、依存先の PR を `fork` にマージしてから、その Issue を completed で閉じる。中止した Issue は not planned で閉じる。依存元はそのまま着手不可になるため、進行役が依存を付け替えるか判断待ちにする。
- 宣言したブランチは、その時点の最新の `fork` から作るため、依存先のマージを含む。念のため確かめるなら `git merge-base --is-ancestor 〈A のマージ SHA〉 origin/issue-〈C〉`。

公式の github-coordination も依存先が閉じているかで判定するが、本文中の `#数字` をすべて依存先とみなす（[parsing.js L30-L39](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/scripts/lib/github-coordination/parsing.js#L30-L39)）。このフォークの Issue は末尾に「運営方針 #1 ｜ 採用方針 #10」を書くため、そのままでは使えない。

## Herdr で並行する

作業中の担当は3件以内にする。`herdr agent list` の `agent_status` が `working` か `blocked` の担当を数え、`idle`・`done` で待機中の担当は数えない（[#14 の試行記録 2](https://github.com/m-miyawaki-m/everything-claude-code/issues/14#issuecomment-7651390012)）。以下の Herdr のコマンドは、Herdr のペイン内（`HERDR_ENV=1`）で実行する。この環境には `jq` がないため、JSON は `node` で読む。

### 起動

1. 作業担当ごとに、フォーカスを移さずにタブを作る。返された `.result.root_pane.pane_id` を控える。

   ```sh
   herdr tab create --workspace "$HERDR_WORKSPACE_ID" --cwd 〈worktree の場所〉 --label ecc-〈番号〉 --no-focus
   ```

2. ペイン一覧で、控えたペイン ID の作業ディレクトリが worktree と一致し、まだ担当がいないことを確かめる。

   ```sh
   herdr pane list --workspace "$HERDR_WORKSPACE_ID" | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{for(const p of JSON.parse(s).result.panes)console.log(p.pane_id,p.tab_id,p.cwd,p.agent||"-")})'
   ```

3. 名前を付けて起動する。名前は `ecc-w〈番号〉` のように一意にする。

   ```sh
   herdr agent start ecc-w〈番号〉 --kind claude --pane 〈ペイン ID〉 -- --permission-mode auto -n ecc-w〈番号〉
   ```

   初回の起動では、フォルダの信頼と、リポジトリの `.mcp.json` の利用の確認で止まることがある（[試行記録 1](https://github.com/m-miyawaki-m/everything-claude-code/issues/14#issuecomment-7651027884)）。このとき `agent start` は `agent_not_ready` で戻る。`herdr agent read ecc-w〈番号〉 --source visible` で画面を読み、所有者に判断を求める。進行役が代わりに承認しない。

4. 依頼する。待機は `--wait` で同じコマンドにまとめる。`prompt` の直後に別コマンドで `agent wait` を呼ぶと、作業開始前の `done` を拾ってすぐ戻ることがある（試行記録 2）。

   ```sh
   herdr agent prompt ecc-w〈番号〉 "$(cat 〈依頼文のファイル〉)" --wait --timeout 〈ミリ秒〉
   ```

   タイムアウトや `agent_prompt_stalled` で戻っても、依頼が届いていないとは限らない。`herdr agent get` と `agent read` で状態を確かめてから、再送するか決める。

5. セッション ID を控える。ペインが閉じたあとは `agent get` で引けなくなる可能性があるため（閉じたペインでは確かめていない）、起動の直後に控える（[#37](https://github.com/m-miyawaki-m/everything-claude-code/issues/37)）。

   ```sh
   herdr agent get ecc-w〈番号〉 | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{const a=JSON.parse(s).result.agent;console.log(a.name,a.agent_session&&a.agent_session.value,a.cwd)})'
   ```

   `agent_session.value` がセッション ID（UUID）。作業担当の中からは環境変数 `CLAUDE_CODE_SESSION_ID` でも読める（同じ値であることを確かめた）。控えは進行役の手元の作業メモに置き、Issue には書かない。ID が分からなくなっても、起動時の `-n ecc-w〈番号〉` の名前で `claude --resume ecc-w〈番号〉` を試せる（`claude --help` の記載による。未検証）。同じ名前のセッションが複数あれば一覧から選ぶことになるため、ID を優先する。

### 監視

```sh
herdr agent list | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>{for(const a of JSON.parse(s).result.agents)console.log(a.name||"-",a.pane_id,a.tab_id,a.agent_status,a.cwd)})'
herdr agent read ecc-w〈番号〉 --source recent-unwrapped --lines 80
```

- 担当は名前で指定し、名前・ペイン ID・作業ディレクトリが一覧で一致することを確かめてから操作する。UI でフォーカスされているペインを当てにしない。
- `agent read` の出力は JSON ではなく画面の文字列。入力欄に灰色で出る次の操作の提案文は、送信された指示ではない（試行記録 2）。
- `blocked` は承認や質問の画面で止まっている。内容を読み、進行役の判断で済まないものは所有者に回す。
- 修正は同じ作業担当に依頼する。レビューは [FORK_FEATURE_15](../FORK_FEATURE_15/README.md) の方法で別に起動する。

### 終了

1. 一覧で、終了する担当の名前・ペイン ID・タブ ID・作業ディレクトリを照合する。進行役自身（`$HERDR_PANE_ID`）と他の担当のペインではないことを確かめる。
2. Claude Code を終える。試行では `send-keys … ctrl+c` を1回送っても終了しなかった。

   ```sh
   herdr agent prompt ecc-w〈番号〉 "/exit"
   herdr pane process-info --pane 〈ペイン ID〉
   ```

   `process-info` の前面のプロセスがシェルに戻り、`agent list` から名前が消えたことを確かめる。
3. 自分が作ったタブだけを閉じる。`herdr tab close 〈タブ ID〉`（タブ内の1ペインだけなら `herdr pane close 〈ペイン ID〉`）。
4. `herdr tab list --workspace "$HERDR_WORKSPACE_ID"` で、フォーカスが進行役のタブのままであることを確かめる。

PR を作って待機中の担当は、修正依頼に備えてペインを開いたままにしてよい。マージ後や取り下げ後に閉じる。

## 再起動後の復元

進行役や作業担当のセッションが終わっても、GitHub の記録だけで各 Issue の状態を判定でき、宣言済みの Issue に重複して着手しない。状態の判定には、手元の会話や Herdr のペインには頼らない。

```sh
R=m-miyawaki-m/everything-claude-code
git ls-remote origin 'refs/heads/issue-*'
gh pr list --repo $R --base fork --state all --json number,headRefName,state,body
gh api repos/$R/issues/〈番号〉/comments --jq '.[] | .created_at + " " + (.body | split("\n")[0])'
```

| 観測 | 状態 | 次の操作 |
|---|---|---|
| Issue が open で `issue-<番号>` も、それを head とする PR もない | 未着手 | `claim.sh` で宣言する |
| ブランチがあり、着手コメントがあり、PR がない | 着手済み（作業中か中断） | `agent list` に担当がいれば続ける。いなければ、控えたセッション ID があれば「作業担当の再開」で再開し、なければ同じブランチで担当を起動し直す。宣言し直さない |
| ブランチがあり、着手コメントがない | 宣言の直後に中断 | 進行役が確かめ、着手コメントを補うか、取り下げる |
| PR が open | レビュー・修正中 | [FORK_FEATURE_15](../FORK_FEATURE_15/README.md) の流れに戻る。承認可の SHA と PR の head を照合する |
| PR がマージ済みで Issue が open | 完了待ち | 進行役が完了条件を確かめて閉じる |
| 最後の判断待ちコメントに解除コメントが続かない | 判断待ち | [#16 の未決事項](../FORK_FEATURE_16/README.md)の検索で拾い、判断を待つ |
| Issue が closed | 完了（completed）か中止（not planned） | なし |

PR と Issue の対応は、PR の head ブランチ名 `issue-<番号>` と本文の `Refs #番号` で取る。作業担当を起動し直すときは、worktree が残っていればそこを使う。なければ、ローカルにブランチ `issue-<番号>` があれば `git worktree add 〈worktree の場所〉 issue-〈番号〉`、なければ「着手の宣言」の手順2で作る。

### 作業担当の再開（`--resume`）

着手済みで担当のペインが閉じた Issue は、控えたセッション ID（「起動」の手順5）で同じ会話を再開できる。新しい担当を起動し直すより、方針や途中の判断を引き継げる（[#37 の試行記録](https://github.com/m-miyawaki-m/everything-claude-code/issues/37#issuecomment-7652928875)）。

1. 「起動」の手順1〜2と同じく、worktree を作業ディレクトリとするタブを作る。
2. 同じ担当名で、`--resume` を付けて起動する。`--fork-session` は付けない（付けると新しいセッション ID になり、控えと合わなくなる）。

   ```sh
   herdr agent start ecc-w〈番号〉 --kind claude --pane 〈ペイン ID〉 --timeout 120000 -- --permission-mode auto --resume 〈セッション ID〉
   ```

   #37 の再開で進行役が実際にこの形で起動し、元と同じセッション ID で再開できた（[進行役の実行記録](https://github.com/m-miyawaki-m/everything-claude-code/issues/37#issuecomment-7653067590)）。担当名は `agent start` の引数で付き、`claude` の `-n` は使っていない。

3. 再開を伝える。何が中断したかは担当自身も分からないため、確かめる順を依頼に含める。

   > 再開しました。まず GitHub の記録（着手コメント、`issue-<番号>` のリモートの位置、PR の有無）と worktree の状態（`git status`、`git log`、未コミットの差分）を確かめ、重複して着手・コミット・PR 作成をしないことを確認してから続けてください。

再開した担当は、上の表で状態を判定し、次を守る。

- 着手コメントは投稿し直さない。PR があれば作り直さない。
- 中断時に実行中だったコマンドは、完了したとは限らない。コミットや push の途中だった場合は、`git log` とリモートの位置（`git ls-remote origin refs/heads/issue-〈番号〉`）を見比べてからやり直す。未コミットの差分は、中断前に意図した内容と一致するかを読んで確かめる。
- 中断と再開の経過（残ったもの、失われたもの）を Issue に残す。

再開後もセッション ID は変わらず、Herdr のペイン ID は新しいものになる（#37 で確認）。セッション ID が分からなくなったときや、会話の記録が使えないときは、上の表に従って記憶のない担当を起動し直す。

## 公式 continuous-agent-loop・loop-start との対応

公式は1つのループの選び方と安全条件を示すが、複数セッションの割り当てと排他は扱わない。使える部分は採り、足りない部分をこの文書で補う。

| 公式 | このフォークでの扱い |
|---|---|
| [continuous-agent-loop のループ選択](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/skills/continuous-agent-loop/SKILL.md#L12-L24) | 考え方を採用。1 Issue ＝ 1 PR を進行役が順に進める形は `continuous-pr`（CI と PR で管理）に近い。`rfc-dag` の依存関係は GitHub の依存関係で表す |
| [continuous-agent-loop の失敗パターンと回復](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/skills/continuous-agent-loop/SKILL.md#L34-L46) | 停止条件として採用。「同じ原因での再試行の繰り返し」は修正3回の上限（#10・[FORK_FEATURE_15](../FORK_FEATURE_15/README.md)）、「ループの凍結」は判断待ちに当てる。`/harness-audit` は未検証 |
| [loop-start の流れ 1](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/commands/loop-start.md#L18-L24)（リポジトリの状態とブランチ戦略の確認） | 採用。ブランチ戦略は「最新の `fork` から `issue-<番号>` を宣言で作る」 |
| loop-start の流れ 3（フック・プロファイルの有効化） | 保留。フックの常時有効化は副作用の検証後に判断する（#10） |
| loop-start の流れ 4（`.claude/plans/` に手順書を書く） | 不採用。独自領域の外のファイルになり、必須チェック `official-files-unchanged` に触れる。手順書はこの文書、経過は Issue に置く |
| loop-start の流れ 5（起動・監視コマンドの提示） | Herdr の手順で置き換える |
| [loop-start の安全確認](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/commands/loop-start.md#L26-L30) | テストの事前実行は fork 宛ての必須チェック（[FORK_FEATURE_13](../FORK_FEATURE_13/README.md)）で、明示的な停止条件は3回の上限と判断待ちで満たす。`ECC_HOOK_PROFILE` を全体で無効にしないことは、流れ 3 と同じく保留（#10） |
| [loop-status の他セッション監視](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/commands/loop-status.md#L13-L19) | 未採用・未検証。手元のセッション記録を走査する方式。並行の監視は `herdr agent list` で行う |
| [loop-operator のエスカレーション条件](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/agents/loop-operator.md#L39-L45) | 進行役が判断待ちにする目安として参照する |
| 公式 epic-claim・github-coordination | 不採用（上の比較を参照） |

公式で補えない部分は、着手の排他（`claim.sh`）、依存先の「マージ済み」の判定（completed で閉じる約束）、Herdr での担当の起動・終了、GitHub の記録からの復元。

## 検証

2026-12-12 に試行した。テスト用 Issue #26・#27 を作り、試行後に not planned で閉じ、ブランチも削除した。

| 試したこと | 結果 |
|---|---|
| `claim.sh 26` を3並列で同時に実行（5回） | 5回とも、取得成功が1件、`Reference already exists` による取得失敗が2件 |
| 担当者の付与を2並列で同時に実行 | 両方成功 |
| ラベルの付与を2並列で同時に実行 | 両方成功 |
| 同じ SHA を同じブランチ名へ2回 `git push` | 2回目も `Everything up-to-date` で成功（終了コード0） |
| Herdr の新しいタブに作業担当2名（t14a・t14b）を起動し、同じ依頼「#26・#27 の順に宣言を試み、最初に成功した1件だけ担当して着手コメントを残す」を同時に送る | t14b が #26、t14a が #27 を取得。t14a は #26 で取得失敗し #27 へ移った。各 Issue の着手コメントは1件ずつ。進行役のタブのフォーカスは移らなかった |
| t14a を終了し、同じペインで記憶のない担当 t14c を起動して、GitHub の記録だけで状態を判定させる | #26・#27 とも「着手済み」と判定し、宣言もコメントもしなかった |
| #27 を #26 に blocked by として登録し `claim.sh 27` | 終了コード2（依存先が未完了） |
| 依存先 #26 を not planned で閉じる | GitHub の未完了の依存数は0になったが、`claim.sh 27` は終了コード2 |
| 依存先を completed で閉じた Issue（#16）に替えて `claim.sh 27` | 取得成功。依存の登録は試行後に外した |
| 閉じた Issue（#26）、PR（#22）に `claim.sh` | どちらも終了コード2 |
| `issue-<番号>` を head とする PR がある Issue（#14：PR #28 が open、#13：PR #19 がマージ済み）に `claim.sh` | どちらも終了コード2。ブランチの作成は試みない |

- 依存関係の登録直後は、Issue の `issue_dependencies_summary` に数秒反映されないことがあった。`claim.sh` は依存先の一覧を直接読む。
- 試行のペインは作業ディレクトリと ID を照合してから終了し、作ったタブだけを閉じた。

## 未検証

- 3件の作業担当を実作業で並行させたときの宣言（試行は2名で、作業内容のない Issue）。
- Herdr 自体の再起動後に、ペインと担当名が残るか。復元は GitHub の記録だけで行う前提とした。
- `--resume` に担当名を渡して再開する方法（セッション ID による再開は #37 で確認した）。
- GitHub の依存関係を GitHub CLI 2.45 の `gh issue` コマンドで扱えるか（REST API で操作した）。
- `/harness-audit`、`ecc loop-status` の実行。
