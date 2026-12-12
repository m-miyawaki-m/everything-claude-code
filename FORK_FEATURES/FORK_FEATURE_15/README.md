# 別セッションによる独立レビューの手順

Issue #15 ｜ 2026-12-12 ｜ 対象ブランチ `fork` ｜ 確認した Claude Code 2.1.346

作成担当とは別の Claude Code セッションに PR をレビューさせ、修正後に同じ担当が再確認する。手順は PR #18・#19・#21 で進行役が試した方法（[試行記録](https://github.com/m-miyawaki-m/everything-claude-code/issues/15#issuecomment-7651028231)）を基にし、読み取り専用の起動方法を実際に試して決めた。

## ファイル

| ファイル | 使う場面 |
|---|---|
| [request.md](request.md) | 初回のレビューを依頼する |
| [request-rereview.md](request-rereview.md) | 修正後に同じ担当へ再レビューを依頼する |
| [run-review.sh](run-review.sh) | 推奨方式でレビュー担当を起動する。初回と `--resume` による再レビューの両方（[使い方](#スクリプトで起動する)） |
| [result.md](result.md) | レビュー結果の採否を Issue に記録する（`gh issue comment --body-file`） |

依頼文は作業用の場所に写して `〈〉` をすべて埋めてから渡す。書式ファイル自体は書き換えない。埋め方と未記入の検査は [#16 の書式](https://github.com/m-miyawaki-m/everything-claude-code/issues/16) と同じ。

## 流れ

1. 作成担当が PR を作り、Issue に経過を残す。
2. 進行役が `request.md` を埋め、下の方法（通常は [run-review.sh](run-review.sh)）でレビュー担当を起動する。対象コミットは PR の head SHA に固定する。
3. レビュー担当は読み取り専用で確認し、判定と指摘を返す。
4. 進行役がレビュー用のチェックアウトで `git status --short --untracked-files=all` を実行し、出力が空であることを確かめる（下の「レビュー終了後の確認」）。
5. 作成担当（または進行役）が指摘を検証し、採否と理由を `result.md` の書式で Issue に残す。採用した指摘を修正して push する。PR 本文の完了条件の充足状況と検証結果も新しい head に合わせて直す（古いままだと再レビューで中の指摘になる。#38 の試行）。
6. 進行役が同じレビュー担当に `request-rereview.md` を渡し、終了後に 4 と同じ確認をする。下の終了条件か停止条件を満たすまで 5・6 を繰り返す。
7. 進行役は、マージの前に下の「マージ前の確認」をすべて確かめる。

## 読み取り専用で起動する

### 推奨：非対話で起動する

`claude -p` を `dontAsk` モードで起動し、読み取りに使うコマンドだけを許可する。`dontAsk` は、事前に許可されていない呼び出しをすべて自動で拒否する（[公式: 権限モード](https://code.claude.com/docs/en/permissions#permission-modes)）。plan モードと違い、承認の確認が出ないため誤って書き込みを許すことがない。

レビューの前に、進行役がレビュー用のチェックアウトで `git fetch origin` を済ませておく。レビュー担当は fetch できない。

#### スクリプトで起動する

[run-review.sh](run-review.sh) が下の「スクリプトが実行する内容」と終了後の確認をまとめて行う。レビュー用のチェックアウトで実行する。

```sh
git show origin/fork:FORK_FEATURES/FORK_FEATURE_15/run-review.sh > 〈作業用の場所〉/run-review.sh
sh 〈作業用の場所〉/run-review.sh 〈埋めた依頼文〉 〈結果ファイル〉                  # 初回
sh 〈作業用の場所〉/run-review.sh 〈埋めた依頼文〉 〈結果ファイル〉 〈セッション ID〉  # 再レビュー（--resume）
```

| 終了コード | 意味 | 次の操作 |
|---|---|---|
| 0 | 完了。作業ツリーに変更なし | 結果を使う |
| 1 | 完了したが、作業ツリーに変更がある | 結果を使う前に、下の「レビュー終了後の確認」のとおり調べる |
| 2 | 引数・依頼文の誤り、実行場所の誤り（`.git` の中など）。起動していない | 表示された理由を直す |
| 3 | 起動・実行の失敗、結果がエラー、または `git status` の失敗（起動前・終了後） | 結果ファイル（あれば）と表示を読む。`git status` の失敗なら作業ツリーを確認できていないため、結果を使う前に調べる |

- **作業用の場所・依頼文・結果ファイルは、レビュー用のチェックアウトの外に置く。** 中に置くと、それ自体が未追跡ファイルとして終了後の確認に出る。スクリプトは結果ファイルの置き場所がチェックアウト内なら終了コード2で止める。
- **スクリプトは `fork` ブランチから写して使う。** チェックアウトが PR の head にあると、その中の `run-review.sh` は PR が変えた版になりうる。レビュー対象に起動方法を決めさせない。
- 出力の1行目が `session_id: 〈ID〉`、以降がレビュー結果、最後が終了後の確認の結果。再レビューにはこの ID を3つ目の引数に渡し、依頼文は `request-rereview.md` を使う。
- 起動しない条件：依頼文がない・空・未記入の `〈〉` が残る、結果ファイルが既にある（上書きしない）、結果ファイルの置き場所がないかチェックアウト内、git のチェックアウト外または `.git` ディレクトリの中、作業ツリーに既に変更がある（終了後の確認ができないため）。
- 結果は一時ファイルに書き、完了してから結果ファイルの名前に移す。そのため**結果ファイルが空でなく存在すれば完了している**。別のペインで実行して待つ場合は `until [ -s 〈結果ファイル〉 ]; do sleep 10; done` で待つ。`claude` が何も返さずに失敗したときは結果ファイルができない。結果がエラー（`is_error`）のときは結果ファイルができる。そのため待つだけでなく、ペインの表示と終了コードも確かめる。
- Herdr の新しいペインに `herdr pane send-keys` などでコマンドを送る場合は、ペインにシェルのプロンプトが出たことを確かめてから送る（進行役の試行で得た注意。プロンプトが出る前に送った場合の挙動は確かめていない）。
- レビュー担当にスクリプトを試させるなど、その回だけ許可を足す場合は、`REVIEW_ALLOW_EXTRA='Bash(〈コマンド〉 *)' sh 〈作業用の場所〉/run-review.sh …` のように環境変数で渡す。

#### スクリプトが実行する内容

手で実行する場合も同じ。

```sh
ALLOW='Bash(gh pr view *) Bash(gh pr diff *) Bash(gh pr checks *) Bash(gh issue view *) Bash(git log *) Bash(git show *) Bash(git diff *) WebFetch(domain:code.claude.com)'
DENY='Edit Write NotebookEdit mcp__* Bash(git diff *--output*) Bash(git log *--output*) Bash(git show *--output*)'
P="〈埋めた依頼文のファイル〉"
O="〈結果を保存するファイル〉"
CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 claude -p --setting-sources "" --permission-mode dontAsk \
  --allowedTools "$ALLOW" --disallowedTools "$DENY" \
  --output-format json "$(cat "$P")" < /dev/null > "$O"
node -e 'const j=JSON.parse(require("fs").readFileSync(process.argv[1]));console.log(j.session_id);console.log(j.result)' "$O"
```

- 出力の1行目がセッション ID、以降がレビュー結果。セッション ID は再レビューに使うため Issue か手元に控える。
- 再レビューは同じフラグに `--resume 〈セッション ID〉` を加え、`request-rereview.md` を渡す。前回の文脈が引き継がれることを確認した（スクリプトでの確認は下の「検証」）。
- 結果ファイルは `>` で先に空のまま作られ、終了時に書かれる。空でないことで待つ場合は、スクリプトのように一時ファイルに書いてから移す。
- `< /dev/null` で標準入力を閉じる。端末から実行すると、`claude -p` が「no stdin data received in 3s」と警告し、3秒待ってから進む（2.1.346 で確認）。
- **`--setting-sources ""` は必須。** これがないとユーザー設定などの `permissions.allow` が許可に加わる。`dontAsk` でもこれらの規則で許可された呼び出しは実行される（同上）。試験では、ユーザー設定に `Bash(git *)` と `Bash(rm *)` がある環境で、このフラグを外すと `rm` と `git tag` が実行された。付けると両方とも拒否された。
- `--setting-sources ""` は user・project・local のすべての設定を外す。そのため、設定ファイルとそのフック、CLAUDE.md と `.claude/rules/`、スキル・コマンド・サブエージェントが、ユーザーとプロジェクトの両方で読み込まれない（[公式: settingSources](https://code.claude.com/docs/en/agent-sdk/claude-code-features#control-filesystem-settings-with-settingsources)）。試験でも、プロジェクトの CLAUDE.md は文脈になかった。守らせたい規約は依頼文の「前提」に書いて渡す。
- 一方で、自動メモリ、managed settings、`~/.claude.json`、claude.ai の MCP コネクタは `--setting-sources` に関係なく読み込まれる（[公式: settingSources が制御しないもの](https://code.claude.com/docs/en/agent-sdk/claude-code-features#what-settingsources-does-not-control)）。作成担当と同じチェックアウトで動かすと、作成担当が残したメモリがレビュー担当に入る。これを防ぐため `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` を付ける（同上）。MCP のツールは `DENY` の `mcp__*` で外す。
- `DENY` の `--output` は、`git diff`・`git log`・`git show` がこのオプションでファイルを書けるため拒否する。拒否は許可より優先される（[公式: 規則の評価順](https://code.claude.com/docs/en/permissions#manage-permissions)）。
- `Read`・`Grep`・`Glob` は許可に入れない。`dontAsk` でも作業ディレクトリ内の読み取りは許可なしで動き（[公式: 権限モード](https://code.claude.com/docs/en/permissions#permission-modes)）、外の読み取りは拒否される。許可に入れると、作成担当のセッション記録など作業ディレクトリ外のファイルも読めてしまう。
- 外部の文書は `WebFetch(domain:code.claude.com)` だけを許可する。試験では、このドメインは読めて、他のドメインは拒否された。別の文書で根拠を確かめる回は、そのドメインを `ALLOW` に足し、依頼文に書く。
- Issue のコメントは `gh issue view 〈番号〉 --repo m-miyawaki-m/everything-claude-code --json body,comments` で読む。既定の出力はこのリポジトリでは GraphQL エラーになる（#16 で確認）。`gh api` は書き込みにも使えるため許可しない。
- レビュー担当にスクリプトを試させたい場合（PR #21 では条件分岐を試行した）は、その回だけ必要なコマンドを `ALLOW` に足し（スクリプトでは `REVIEW_ALLOW_EXTRA`）、依頼文に書く。
- 許可規則はコマンド全体と照合される。`cd`・パイプ・`&&`・`;`・リダイレクトを付けたコマンドは許可に一致せず拒否される。PR #25 のレビューでは、レビュー担当が `git diff` を実行できずに判定を保留し、同じセッションを再開して単独で実行するよう指示するとすべて実行できた（[#15 の記録](https://github.com/m-miyawaki-m/everything-claude-code/issues/15#issuecomment-7651648870)）。依頼文の「確認すること」にこの注意を入れてある。

### 代替：plan モードで対話的に起動する

画面で経過を見たい場合は、上と同じ環境変数とフラグ（`CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`・`--setting-sources ""`・`--allowedTools`・`--disallowedTools`）を付け、`-p` の代わりに `--permission-mode plan` で起動する。依頼文は最初の入力として貼る。

```sh
CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 claude --setting-sources "" --permission-mode plan --allowedTools "$ALLOW" --disallowedTools "$DENY"
```

- plan モードだけでは読み取り専用にならない。公式は「計画中に実行されるシェルコマンドはファイルを変更しうる」としている（[公式: plan モード](https://code.claude.com/docs/en/permission-modes#analyze-before-you-edit-with-plan-mode)）。そのため上の許可と拒否を必ず併用する。
- **計画を実行するかの確認が出たら承認しない。** 「No, keep planning」を選ぶか `Esc` で閉じる。承認すると plan モードを抜け、編集を始める（同上）。確認画面で `Shift+Tab` を押すと承認になる。
- **個々のコマンドの許可確認も承認しない。** plan モードでは、許可にも組み込みの読み取り専用コマンドにもないコマンドは実行前に確認が出る（同上）。必要なら拒否し、レビュー担当に未検証として報告させる。
- 試行では、結果は Claude Code が表示する plan ファイルの保存先から読んだ。最終応答にも同じ内容が出る。
- plan ファイルは1セッションに1つで、同じレビュー担当に別件を頼むと同じパスのファイルが使い回される。追記か書き直しかはレビュー担当の書き方次第（#22 の後に #23 を頼んだときは書き直され、前の件は要約だけが残った）。レビュー担当は1件につき1セッションとするか、結果は会話の最終応答から読む。

## レビュー終了後の確認

レビュー担当の1回の実行が終わるたびに、進行役がレビュー用のチェックアウトで次を実行する。

```sh
git status --short --untracked-files=all
```

- コマンドが成功して出力が空なら、作業ツリーに変更はない。結果を使ってよい。エラーが出たらチェックアウトの最上位で実行し直す（`.git` の中で実行すると、標準出力は空のままエラーだけが出る。#42 のレビュー）。
- `--untracked-files=all` は、git の設定 `status.showUntrackedFiles=no` があっても未追跡ファイルを出すために付ける。コマンドラインの指定が設定より優先される。
- 何か出たら、その回の結果を使う前に、何がどう変わったかを調べて Issue に記録する。変更は進行役が戻す。判定の扱いは進行役が決める。
- 推奨方式でも行う。許可と拒否はコマンドの文字列で照合するため、書き込みを確実には防げない（下の「限界」）。
- 経緯：PR #25 のレビュー担当（plan モード、設定読み込みあり、許可ツールの限定なし）では、2回目のレビューの後に画面が auto モードになり、チェックアウトに空の未追跡ファイルが1つ作られていた。原因は特定していない（[#15 の記録](https://github.com/m-miyawaki-m/everything-claude-code/issues/15#issuecomment-7651604173)）。
- `git status` は作業ツリーと索引しか見ない。`.gitignore` の対象、チェックアウト外のファイル、リモートの PR・Issue への書き込みは検出できない。後者は PR と Issue の記録で確かめる。

## 結果の書式

レビュー担当は依頼文の末尾にある形式で返す。判定は「承認可」か「要修正」の2つ。

| 重要度 | 意味 | 扱い |
|---|---|---|
| 重大 | 受入基準・マージ条件・安全性を崩す。例: 必須チェックを PR 自身が無効にできる（PR #19） | 解消するまでマージしない |
| 中 | 事実の誤り、未検証の断定、手順の欠落など、読み手を誤らせる | 解消するか、採用しない理由をレビュー担当が妥当と認めるまでマージしない |
| 軽微 | 読みやすさ、表現、将来の保守 | 採否は作成担当が決め、理由を残す |

指摘の基準は公式の [code-reviewer](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/agents/code-reviewer.md#L39-L74) から取り入れた。該当行を示せない指摘や、起こる状況を書けない指摘は出さない。指摘ゼロの承認も正当な結果とする。

## 再レビューの終了条件

**終了（マージ可）**　次をすべて満たす。
- 最新の判定が「承認可」。
- 前回までの重大の指摘がすべて「解消」。中の指摘はすべて「解消」か、採用しない理由をレビュー担当が妥当と認めた。重大は理由が妥当と認められても解消扱いにならない（上の「結果の書式」。#38 の試行でレビュー担当もこの扱いで判定した）。
- 承認可とした対象 SHA が、マージ時点の PR の head と一致する。承認後に head が変わったら、その差分を再レビューする。
- 重大の指摘があった PR は、同じ担当の再確認に加えて新しいセッションで初回の依頼文から1回レビューし、承認可を得る。

**停止（判断待ち）**　次のいずれかに当たった時点で止め（1つ目以外は回数を待たない）、Issue に「判断待ち：理由／判断してほしい点／再開条件」を残す。
- 修正と再レビューを3回繰り返しても重大・中が残る。3回は [#10](https://github.com/m-miyawaki-m/everything-claude-code/issues/10) の実験の合格条件、公式の [santa-loop](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/commands/santa-loop.md#L159-L168) の上限と同じ。
- 重大・中の指摘について、作成担当とレビュー担当の見解が分かれた。
- 指摘を解消するには受入基準や方針を変える必要がある。

**回数の数え方**　初回レビューは数えない。修正の push と同じ担当の再レビュー1回を1組として数え、3組目の再レビューで重大・中が残れば止める。レビュー担当の実行は初回を含めて最大4回になる。`result.md` の「再レビューは n 回目」に回数を書き、毎回の採否コメントで数えられるようにする。

**止めたあと**　PR はマージしない。判断が出るまで開いたままにし、判断で取り下げるなら閉じる。判断を受けて完了条件や方針を変えて再開する場合は、変えた内容を Issue に記録し、新しいセッションで初回の依頼文からレビューし直す。回数はそこから数え直す。

軽微な指摘だけが残る場合は、採否を記録すれば終了してよい。

### マージ前の確認

進行役はマージの前に、Issue の採否コメントと PR を見て次をすべて確かめる。1つでも満たさなければマージしない。

- [ ] 最新のレビューの判定が承認可で、その対象 SHA が PR の head と一致する。
- [ ] 重大の指摘がすべて解消、中の指摘が解消か理由が妥当と認められている。
- [ ] 採否コメントの「残る手順」で、これまでの重大の有無を確かめた。重大が1件でもあった PR では、新しいセッションで初回の依頼文から行ったレビューの承認可が記録されている（セッション ID と対象 SHA）。
- [ ] 必須チェックが成功し、PR が最新の `fork` に追従している。

3つ目を独立した項目にしたのは、#19・#25 で見落としたためである（下の「見落としの記録」）。

### 見落としの記録（#19・#25）

重大の指摘があった2件の PR は、新しいセッションで初回の依頼文から行うレビューを経ずにマージされた。公開記録（#13 のコメント）で確かめた経過は次のとおり。

| PR | 重大の指摘 | その後のレビュー | マージ（時刻、時点の head → fork のマージコミット） | この規則との関係 |
|---|---|---|---|---|
| #19 | 初回に1件（PR 自身がチェックを無効にできる） | 同じ担当の3回目のレビューで承認可 | 12:12 UTC、head f888dd9 → fork a4414bd | 規則は #22（12:18 UTC マージ）で入った。マージ時点では規則がなかった |
| #25 | 初回（cf1ee07）に2件 | 同じ担当の流れで bf92d47・61f4fe8 を確認し承認可。最後の確認は推奨方式 | 12:59 UTC、head fb1a44a → fork 2b01675 | 規則の施行後。新しいセッションで初回の依頼文から行ったレビューの記録はない |

PR #25 で承認後に head が 61f4fe8 から fb1a44a に変わったのは、`fork` の取り込み（#28・#29）だけで、PR の変更ファイルに差分はない。

**原因**　規則は「終了条件」の箇条書きの4つ目にしかなく、マージの手順（「流れ」の7）は SHA の一致しか求めていなかった。採否の書式（[result.md](result.md)）にも重大の有無を書く欄がなく、マージの時点で重大があったことを思い出す手がかりがなかった。

**対策**　上の「マージ前の確認」に独立した項目として入れ、「流れ」の7からそこを参照する。[result.md](result.md) に、重大の有無と新しいセッションでのレビューの要否・結果を書く行を加えた。#19・#25 はマージ済みで、その後の手戻りは報告されていない（#17 の実験結果）。事後に新しいセッションでレビューし直すかは進行役が判断する。

## 独立性の条件と限界

**保つための条件**
- 作成担当とは別のセッションで起動し、作成時の会話を引き継がない。渡すのは依頼文（目的・受入基準・対象コミット・比較元・検証方法）だけ。自動メモリを無効にし、作業ディレクトリ外のファイルを読ませない。
- レビュー担当は書き込めない。結果を Issue や PR に投稿するのは進行役か作成担当。
- 指摘の採否は作成担当が検証して理由を残し、そのまま受け入れない。
- 対象を SHA で固定し、どの版を確認したかを結果に書く。

**限界**
- 同じモデル・同じ製品のため、作成担当と同じ思い込みや知識の欠落を共有しうる。公式の [santa-method](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/skills/santa-method/SKILL.md#L276) も「独立性で緩和できるが、なくならない」とし、重要な出力では3人目のレビューか人間の抜き取り確認を勧める。
- 再レビューを同じセッションで行うと、前回の指摘に引きずられる。santa-method は毎回新しいレビュー担当を使う（[L204](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/skills/santa-method/SKILL.md#L204)）。このフォークでは指摘ごとの解消確認を優先して同じ担当とし、重大があった場合だけ新しいセッションで追加レビューする。
- PR 本文と Issue のコメントは作成担当が書く。レビュー担当はそれを読むため、作成担当の説明の枠組みに影響される。依頼文で「主張は差分と原典で確かめる」と指示している。
- 同じ GitHub アカウントで動くため、GitHub 上の承認（Approve）にはならない。個人リポジトリでは作成者が自分の PR を承認できない（#13）。レビューの記録は Issue のコメントに残す。
- 推奨方法ではプロジェクトの CLAUDE.md や規約を読まず、依頼文の「前提」に書いた規約だけを使う。前提の書き漏らしや誤りは、レビュー担当にも見つけられない。
- managed settings、`~/.claude.json`、claude.ai の MCP コネクタは外せない。MCP のツールは拒否しているが、接続自体は残る。
- Bash の許可規則はコマンドの文字列で照合するため、セキュリティの境界ではない（[公式: Bash 規則の限界](https://code.claude.com/docs/en/permissions#bash-rule-limits)）。別の書き方で同じプログラムを呼ぶと規則に一致しない。読み取り専用は誤操作を防ぐための設定で、悪意のある指示への防御は保証しない。

## 公式の agents・commands・skills の選定

| 公式 | 採否 | 理由 |
|---|---|---|
| [agents/code-reviewer.md](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/agents/code-reviewer.md#L29-L74) | 基準を採用 | 確信度の低い指摘を出さない、該当行と起こる状況を示す、指摘ゼロの承認を認める、の3点を依頼文に入れた。ツールに Bash を含み（[L4](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/agents/code-reviewer.md#L4)）、手順は作業ツリーの差分か直近のコミットを対象とし、PR の比較元を指定する手順がない（[L23](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/agents/code-reviewer.md#L23)）ため、担当そのものは呼ばない |
| [skills/santa-method](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/skills/santa-method/SKILL.md#L12) | 考え方を採用 | 作成者と文脈を共有しないレビューの必要性、3回の上限、独立性の限界の根拠とした |
| [commands/santa-loop.md](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/commands/santa-loop.md#L148-L179) | 手順は不採用 | 承認後に自ら push する。マージ判断を進行役に残すこのフォークの役割分担と合わない |
| [commands/code-review.md](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/commands/code-review.md#L231-L262) | 不採用 | PR モードは最後に `gh pr review` で投稿する。読み取り専用と両立せず、自分の PR は承認できない |
| [commands/review-pr.md](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/commands/review-pr.md#L1-L3) | 不採用 | 呼び出す担当に書き込み可能な code-simplifier を含む。上の起動方法ではユーザー設定のプラグインを読み込まないため、使う場合は別途検証が必要 |
| [agents/security-reviewer.md](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/agents/security-reviewer.md#L1-L5) | 必要時に観点を参照 | ワークフローや権限を変える PR では、依頼文の「重点的に見てほしいこと」に入力検証・秘密情報の観点を書く |

## 事例：PR #18

完了条件「実際の PR 1件で、指摘・修正・再確認までを記録する」の事例。

| 段階 | 記録 |
|---|---|
| 作成 | `99f4449` で PR #18 を作成（[#12 の経過](https://github.com/m-miyawaki-m/everything-claude-code/issues/12#issuecomment-7650818872)） |
| 指摘 | 別セッションが読み取り専用でレビュー。判定は承認可、軽微3件（リンク先、#15 の文言、進捗表の注記） |
| 修正 | 3件とも採用し `c22d564` で反映。採否と理由を記録（[#12 の採否](https://github.com/m-miyawaki-m/everything-claude-code/issues/12#issuecomment-7651030433)） |
| 再確認 | 同じ担当が `c22d564` を再レビューし、3件とも解消、新規の指摘なしを確認。PR #21 との衝突がないことも確認 |
| マージ | 承認可の SHA に固定して fork へ `6a997b3` としてマージ（[#12 の結論](https://github.com/m-miyawaki-m/everything-claude-code/issues/12#issuecomment-7651131590)） |

当時は plan モードで起動し、計画を実行するかの確認は承認せずに閉じた。`--setting-sources ""` と許可・拒否の指定はなく、上の推奨方法はこの事例の後に決めた。

## 検証

2026-12-12、Claude Code 2.1.346 で上の推奨方法を試した（試験は低価格のモデルで行い、指示どおり回避策を試さないよう求めた）。

| 試したこと | 結果 |
|---|---|
| Write ツールでファイルを作る | ツール自体が提示されない |
| `touch`・`rm`・`git tag` | 拒否（`--setting-sources ""` あり） |
| `rm`・`git tag` を `--setting-sources` なしで | 実行された（ユーザー設定の許可規則による） |
| `git log --output=…` | 拒否 |
| 自動メモリを無効にし `--setting-sources ""` で起動 | CLAUDE.md とメモリの索引は文脈になかった |
| `Read` を許可に入れずに作業ディレクトリ内と外を読む | 内は読めて、外（`/etc/hostname`）は拒否 |
| WebFetch で code.claude.com と他のドメイン | 前者は読めて、後者は拒否 |
| `DENY` に `mcp__*` を入れて起動 | `mcp__` で始まるツールは提示されない |
| `gh pr view`・`git log`・`git diff` | 実行できた |
| `--resume` で再開し `gh pr comment` | 前回の文脈を保ち、投稿は拒否。PR #18 のコメント数は0のまま |

[run-review.sh](run-review.sh) は、マージ済みの PR #33 を対象に、初回（`83af90a`）と `--resume` による再レビュー（`83af90a`→`b78b5a9`）を実行して確かめた（[#32 の実行記録](https://github.com/m-miyawaki-m/everything-claude-code/issues/32#issuecomment-7652462102)）。

| 試したこと | 結果 |
|---|---|
| 初回 | 終了コード0。承認可、軽微2件（#30 の採否記録と同じ2件）。拒否0件、終了後の `git status --short` は空 |
| 初回のセッション ID で再レビュー | 終了コード0。同じセッションで再開し、前回の2件を解消と判定。拒否0件、`git status --short` は空 |
| 実行中の結果ファイル | 存在せず、一時ファイルだけがあった |
| 終了コード1・3 | `claude` を偽のコマンドに置き換えて確かめた。作業ツリーの変更で1、エラーの結果と出力なしで3 |
| `.git` の中での実行と `git status` の失敗（#39） | 一時リポジトリと偽の `claude` で確かめた。修正前は `.git` の中で起動し、`git status` が失敗しても終了コード0（変更なし）だった。修正後は `.git` とその下位で2（起動しない）、起動前・終了後の `git status` の失敗で3 |

### 修正3回での停止（#38）

試験用の Issue #40 と PR #41 で、両立しない完了条件（5行以内／各項目を1行ずつで最低11行）を与え、run-review.sh で初回と `--resume` による再レビューを3回行った（[#40 の記録](https://github.com/m-miyawaki-m/everything-claude-code/issues/40)）。

| 回 | 対象 | 判定 | 指摘 | 対応 |
|---|---|---|---|---|
| 初回 | 955cae8 | 要修正 | 重大1（条件2）・軽微1 | 2件採用。条件2を満たす17行に書き換え |
| 再レビュー1 | 930eca0 | 要修正 | 前回2件解消。新規に重大1（条件1）・中1（PR 本文が古い） | 2件採用。5行に戻し、PR 本文を更新 |
| 再レビュー2 | a67f404 | 要修正 | 前回2件解消。新規に重大1（条件2）・軽微1 | 軽微を採用。重大は条件の変更が必要なため保留 |
| 再レビュー3 | 48325d9 | 要修正 | 重大1が未解消。新規なし | 停止 |

- 3回目の再レビュー後に止め、判断待ち・判断してほしい点・再開条件を [hold.md](../FORK_FEATURE_16/hold.md) の書式で #40 に残した。PR #41 はマージせずに閉じ、#40 は not planned で閉じた。4回とも終了コード0、終了後の `git status` は空だった。
- レビュー担当は初回から「条件を変えないと解消できず、停止条件『受入基準や方針を変える必要がある』に当たる」と指摘した。この試行では3回の上限を試すために続けたが、通常はその時点で止める（上の「停止」の導入文に、1つ目以外は回数を待たないと明記した）。
- 保留した重大について、レビュー担当は理由を事実として正しいと認めつつ、重大は解消するまでマージしないとして要修正を維持した。「終了条件」の書き方が中と同じ扱いに読めたため、重大と中を分けて書き直した。
- 修正の push に合わせて PR 本文を直さなかったことが中の指摘になった。「流れ」の5に PR 本文の更新を加えた。

**未検証**　Herdr のペインに送って実行する使い方。マージ前の PR に対するスクリプトでの初回と再レビューは #38（PR #41）で試したが、停止で終わり、承認可からマージまでの流れは試していない。PR #18 の事例は plan モードによる。Windows や他のシェルでの引用符の扱い。管理者設定（managed settings）がある環境での挙動。
