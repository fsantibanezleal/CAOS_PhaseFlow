import { execFileSync } from 'node:child_process';
import { test } from 'node:test';

test('test_adversarial_catalog exposes every entry and preserves evidence labels and direct routes across the browser matrix', () => {
  execFileSync(process.execPath, ['scripts/verify-case-catalog.mjs'], { cwd: process.cwd(), stdio: 'inherit' });
});
