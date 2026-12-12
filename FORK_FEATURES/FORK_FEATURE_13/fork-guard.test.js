'use strict';

// fork-guard.js の単体テスト。依存なし: node FORK_FEATURES/FORK_FEATURE_13/fork-guard.test.js

const assert = require('assert');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const guard = require('./fork-guard');

let failed = 0;
function test(name, fn) {
  try { fn(); console.log(`ok   ${name}`); } catch (error) { failed++; console.log(`FAIL ${name}\n     ${error.message}`); }
}

function tempDir() {
  return fs.mkdtempSync(path.join(os.tmpdir(), 'fork-guard-'));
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
  assert.ok(!guard.isForkPath('docs/FORK_README.md'));
  assert.ok(!guard.isForkPath('FORK_FEATURES'));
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
    '[ref]: docs/ref.md'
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
