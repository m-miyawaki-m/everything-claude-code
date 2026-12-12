'use strict';

// fork-guard.js の単体テスト。依存なし: node FORK_FEATURES/FORK_FEATURE_13/fork-guard.test.js

const assert = require('assert');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const guard = require('./fork-guard');

let failed = 0;
const tempDirs = [];
function test(name, fn) {
  try { fn(); console.log(`ok   ${name}`); } catch (error) { failed++; console.log(`FAIL ${name}\n     ${error.message}`); }
  // 各テストで作った一時ディレクトリを削除する。
  while (tempDirs.length) fs.rmSync(tempDirs.pop(), { recursive: true, force: true });
}

function tempDir() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'fork-guard-'));
  tempDirs.push(dir);
  return dir;
}

function write(root, file, content) {
  fs.mkdirSync(path.dirname(path.join(root, file)), { recursive: true });
  fs.writeFileSync(path.join(root, file), content);
}

function git(root, ...args) {
  return execFileSync('git', args, { cwd: root, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();
}

function initRepo() {
  const root = tempDir();
  git(root, 'init', '-q', '-b', 'main');
  git(root, 'config', 'user.email', 'test@example.invalid');
  git(root, 'config', 'user.name', 'test');
  git(root, 'config', 'commit.gpgsign', 'false');
  write(root, 'README.md', 'official\n');
  write(root, 'scripts/a.js', 'a\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'official');
  return root;
}

test('独自領域の判定', () => {
  assert.ok(guard.isForkPath('FORK_README.md'));
  assert.ok(guard.isForkPath('FORK_FEATURES/FORK_FEATURE_13/README.md'));
  assert.ok(guard.isForkPath('.github/workflows/fork-guard.yml'));
  assert.ok(!guard.isForkPath('README.md'));
  assert.ok(!guard.isForkPath('.github/workflows/ci.yml'));
  assert.ok(!guard.isForkPath('.github/workflows/fork-guard.yaml'));
  assert.ok(!guard.isForkPath('.github/workflows/fork-other.yml'));
  assert.ok(!guard.isForkPath('.github/workflows/sub/fork-guard.yml'));
  assert.ok(!guard.isForkPath('.github/CODEOWNERS'));
  assert.ok(!guard.isForkPath('docs/FORK_README.md'));
  assert.ok(!guard.isForkPath('FORK_FEATURES'));
});

test('チェック機構のパス判定', () => {
  assert.ok(guard.isGuardPath('.github/workflows/fork-guard.yml'));
  assert.ok(guard.isGuardPath('FORK_FEATURES/FORK_FEATURE_13/fork-guard.js'));
  assert.ok(guard.isGuardPath('FORK_FEATURES/FORK_FEATURE_13/README.md'));
  assert.ok(!guard.isGuardPath('FORK_FEATURES/FORK_FEATURE_130/README.md'));
  assert.ok(!guard.isGuardPath('FORK_FEATURES/FORK_FEATURE_14/README.md'));
  assert.ok(!guard.isGuardPath('FORK_README.md'));
});

// fork ブランチに PR ブランチを --no-ff で仮マージし、Actions と同じく HEAD^1 が base の先端になる状態を作る。
function prMerge(root, prBranch) {
  git(root, 'checkout', '-q', 'fork');
  git(root, 'checkout', '-q', '-b', `merge-${prBranch}`);
  git(root, 'merge', '-q', '--no-ff', '--no-edit', prBranch);
}

function forkWithGuard() {
  const root = initRepo();
  git(root, 'checkout', '-q', '-b', 'fork');
  write(root, '.github/workflows/fork-guard.yml', 'name: guard\n');
  write(root, 'FORK_FEATURES/FORK_FEATURE_13/fork-guard.js', 'v1\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'guard installed');
  return root;
}

test('導入時（base に fork-guard.yml が無い）はチェック機構の変更検査の対象外', () => {
  const root = initRepo();
  git(root, 'checkout', '-q', '-b', 'fork');
  git(root, 'checkout', '-q', '-b', 'pr');
  write(root, '.github/workflows/fork-guard.yml', 'name: guard\n');
  write(root, 'FORK_FEATURES/FORK_FEATURE_13/fork-guard.js', 'v1\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'introduce guard');
  prMerge(root, 'pr');
  assert.strictEqual(guard.guardChanges('HEAD^1', 'HEAD', root), null);
});

test('base に機構がある場合、機構の変更・削除は検出し、他の独自領域は検出しない', () => {
  const root = forkWithGuard();
  git(root, 'checkout', '-q', '-b', 'pr-docs');
  write(root, 'FORK_README.md', 'docs\n');
  write(root, 'FORK_FEATURES/FORK_FEATURE_14/README.md', 'other\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'docs only');
  prMerge(root, 'pr-docs');
  assert.deepStrictEqual(guard.guardChanges('HEAD^1', 'HEAD', root), []);

  git(root, 'checkout', '-q', 'fork');
  git(root, 'checkout', '-q', '-b', 'pr-guard');
  write(root, 'FORK_FEATURES/FORK_FEATURE_13/fork-guard.js', 'weakened\n');
  write(root, 'FORK_FEATURES/FORK_FEATURE_13/README.md', 'new\n');
  git(root, 'rm', '-q', '.github/workflows/fork-guard.yml');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'touch guard');
  prMerge(root, 'pr-guard');
  const files = guard.guardChanges('HEAD^1', 'HEAD', root).map(entry => `${entry.status} ${entry.file}`).sort();
  assert.deepStrictEqual(files, [
    'A FORK_FEATURES/FORK_FEATURE_13/README.md',
    'D .github/workflows/fork-guard.yml',
    'M FORK_FEATURES/FORK_FEATURE_13/fork-guard.js'
  ]);
});

test('CLI: 機構を変える PR は official-files が失敗し、導入時と他の独自領域だけなら成功', () => {
  const root = forkWithGuard();
  git(root, 'branch', 'upstream', 'main');
  const cli = path.join(__dirname, 'fork-guard.js');
  const status = args => {
    try { execFileSync(process.execPath, [cli, ...args], { cwd: root, stdio: 'ignore' }); return 0; } catch (error) { return error.status; }
  };
  git(root, 'checkout', '-q', '-b', 'pr-docs');
  write(root, 'FORK_README.md', 'docs\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'docs');
  prMerge(root, 'pr-docs');
  assert.strictEqual(status(['official-files', 'main', 'HEAD', 'upstream', 'HEAD^1']), 0);

  git(root, 'checkout', '-q', 'fork');
  git(root, 'checkout', '-q', '-b', 'pr-guard');
  write(root, 'FORK_FEATURES/FORK_FEATURE_13/fork-guard.js', 'weakened\n');
  git(root, 'commit', '-q', '-am', 'weaken');
  prMerge(root, 'pr-guard');
  assert.strictEqual(status(['official-files', 'main', 'HEAD', 'upstream', 'HEAD^1']), 1);
  // baseRef を省略しても既定の HEAD^1 で検査し、失敗する（省略で検査が外れない）。
  assert.strictEqual(status(['official-files', 'main', 'HEAD', 'upstream']), 1);
  // base を解決できなければ、導入時として扱わずに失敗する。
  assert.strictEqual(status(['official-files', 'main', 'HEAD', 'upstream', 'no-such-base']), 1);
  // 導入時扱いは、base を解決でき、そこに fork-guard.yml が無い場合だけ（main には機構が無い）。
  assert.strictEqual(status(['official-files', 'main', 'HEAD', 'upstream', 'main']), 0);
});

test('base の参照を解決できなければ例外', () => {
  const root = forkWithGuard();
  assert.throws(() => guard.guardChanges('no-such-base', 'HEAD', root), /解決できない/);
  // 親の無いルートコミットの HEAD^1 も解決できない。
  const fresh = tempDir();
  git(fresh, 'init', '-q', '-b', 'main');
  git(fresh, 'config', 'user.email', 'test@example.invalid');
  git(fresh, 'config', 'user.name', 'test');
  git(fresh, 'config', 'commit.gpgsign', 'false');
  write(fresh, 'README.md', 'x\n');
  git(fresh, 'add', '-A');
  git(fresh, 'commit', '-q', '-m', 'root');
  assert.throws(() => guard.guardChanges('HEAD^1', 'HEAD', fresh), /解決できない/);
});

test('name-status -z の解析', () => {
  assert.deepStrictEqual(guard.parseNameStatus('M\0README.md\0A\0FORK_README.md\0'), [
    { status: 'M', file: 'README.md' },
    { status: 'A', file: 'FORK_README.md' }
  ]);
});

test('独自領域だけの変更は違反なし', () => {
  const root = initRepo();
  git(root, 'checkout', '-q', '-b', 'fork');
  write(root, 'FORK_README.md', 'fork\n');
  write(root, '.github/workflows/fork-guard.yml', 'name: x\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'fork');
  const result = guard.officialChanges('main', 'HEAD', root);
  assert.strictEqual(result.changed.length, 2);
  assert.strictEqual(result.violations.length, 0);
  assert.strictEqual(result.mergeBaseInUpstream, null);
});

test('独自ファイルを公式パスへ改名、.github 配下の追加・変更は違反', () => {
  const root = initRepo();
  write(root, '.github/CODEOWNERS', '* @someone\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'official github');
  git(root, 'checkout', '-q', '-b', 'fork');
  write(root, 'FORK_FEATURES/x.md', 'x\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'fork file');
  fs.mkdirSync(path.join(root, 'docs'));
  git(root, 'mv', 'FORK_FEATURES/x.md', 'docs/x.md');
  write(root, '.github/CODEOWNERS', '* @other\n');
  write(root, '.github/workflows/fork-other.yml', 'name: y\n');
  write(root, '.github/workflows/sub/fork-x.yml', 'name: z\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'move and add');
  const files = guard.officialChanges('main', 'HEAD', root).violations.map(entry => `${entry.status} ${entry.file}`).sort();
  assert.deepStrictEqual(files, [
    'A .github/workflows/fork-other.yml',
    'A .github/workflows/sub/fork-x.yml',
    'A docs/x.md',
    'M .github/CODEOWNERS'
  ]);
});

test('比較元が本家 main の履歴上にないと検出する', () => {
  const root = initRepo();
  git(root, 'branch', 'upstream');
  // 所有者が main に直接 push した独自コミットを想定する。
  write(root, 'README.md', 'tampered\n');
  git(root, 'commit', '-q', '-am', 'direct push to main');
  git(root, 'checkout', '-q', '-b', 'fork');
  write(root, 'FORK_README.md', 'fork\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'fork');
  const result = guard.officialChanges('main', 'HEAD', root, 'upstream');
  assert.strictEqual(result.violations.length, 0);
  assert.strictEqual(result.mergeBaseInUpstream, false);
  git(root, 'checkout', '-q', 'upstream');
  assert.strictEqual(guard.officialChanges('main', 'fork', root, 'main').mergeBaseInUpstream, true);
});

test('CLI の終了コード', () => {
  const root = initRepo();
  git(root, 'branch', 'upstream');
  git(root, 'checkout', '-q', '-b', 'fork');
  write(root, 'FORK_README.md', '[ok](README.md)\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'fork');
  const cli = path.join(__dirname, 'fork-guard.js');
  const status = args => {
    try { execFileSync(process.execPath, [cli, ...args], { cwd: root, stdio: 'ignore' }); return 0; } catch (error) { return error.status; }
  };
  assert.strictEqual(status(['official-files', 'main', 'HEAD', 'upstream']), 0);
  assert.strictEqual(status(['links']), 0);
  assert.strictEqual(status(['unknown']), 1);
  write(root, 'README.md', 'changed\n');
  write(root, 'FORK_README.md', '[bad](MISSING.md)\n');
  git(root, 'commit', '-q', '-am', 'break');
  assert.strictEqual(status(['official-files', 'main', 'HEAD', 'upstream']), 1);
  assert.strictEqual(status(['links']), 1);
  assert.strictEqual(status(['official-files', 'no-such-ref', 'HEAD']), 1);
});

test('公式ファイルの変更・削除・改名は違反', () => {
  const root = initRepo();
  git(root, 'checkout', '-q', '-b', 'fork');
  write(root, 'README.md', 'official \n');
  fs.mkdirSync(path.join(root, 'FORK_FEATURES'));
  git(root, 'mv','scripts/a.js', 'FORK_FEATURES/a.js');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'touch official');
  const files = guard.officialChanges('main', 'HEAD', root).violations.map(entry => `${entry.status} ${entry.file}`).sort();
  assert.deepStrictEqual(files, ['D scripts/a.js', 'M README.md']);
});

test('main が先に進んでも未同期の公式変更は違反にしない', () => {
  const root = initRepo();
  git(root, 'checkout', '-q', '-b', 'fork');
  write(root, 'FORK_README.md', 'fork\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'fork');
  git(root, 'checkout', '-q', 'main');
  write(root, 'scripts/b.js', 'upstream\n');
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', 'upstream sync');
  git(root, 'checkout', '-q', 'fork');
  assert.strictEqual(guard.officialChanges('main', 'HEAD', root).violations.length, 0);
  // main を取り込む同期 PR でも、取り込んだ公式変更は違反にしない。
  git(root, 'merge', '-q', '--no-edit', 'main');
  assert.strictEqual(guard.officialChanges('main', 'HEAD', root).violations.length, 0);
});

test('コードブロックとインラインコード内のリンクは除外', () => {
  const md = [
    '[a](README.md) と `[b](nope.md)`',
    '```text',
    '[c](nope.md)',
    '```',
    '![img](img/x.png "title")',
    '[ref]: docs/ref.md',
    '[^1]: 脚注の本文はリンクではない'
  ].join('\n');
  assert.deepStrictEqual(guard.extractLinks(md).map(link => link.target), ['README.md', 'img/x.png', 'docs/ref.md']);
});

test('外部 URL とアンカーは対象外、相対パスは文書の位置から解決', () => {
  const root = '/repo';
  assert.strictEqual(guard.resolveLocalTarget('https://example.com/a', 'FORK_README.md', root), null);
  assert.strictEqual(guard.resolveLocalTarget('#section', 'FORK_README.md', root), null);
  assert.strictEqual(guard.resolveLocalTarget('README.md#reset', 'FORK_README.md', root), path.resolve('/repo/README.md'));
  assert.strictEqual(guard.resolveLocalTarget('../../README.md', 'FORK_FEATURES/X/README.md', root), path.resolve('/repo/README.md'));
  assert.strictEqual(guard.resolveLocalTarget('/commands/', 'FORK_FEATURES/X/README.md', root), path.resolve('/repo/commands'));
});

test('リンク切れとリポジトリ外への参照を検出', () => {
  const root = tempDir();
  write(root, 'README.md', 'x');
  write(root, 'commands/plan.md', 'x');
  write(root, 'FORK_README.md', '[ok](README.md#a) [dir](commands/) [url](https://example.com) [bad](MISSING.md)\n');
  write(root, 'FORK_FEATURES/F/README.md', '[ok](../../commands/plan.md)\n[out](../../../etc/passwd)\n');
  const result = guard.brokenLinks(root);
  assert.deepStrictEqual(result.docs, ['FORK_FEATURES/F/README.md', 'FORK_README.md']);
  assert.deepStrictEqual(result.broken.map(link => `${link.file}:${link.line} ${link.target}`), [
    'FORK_FEATURES/F/README.md:2 ../../../etc/passwd',
    'FORK_README.md:1 MISSING.md'
  ]);
});

console.log(failed ? `${failed} 件失敗` : 'すべて成功');
process.exit(failed ? 1 : 0);
