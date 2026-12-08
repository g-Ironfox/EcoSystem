import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, writeFile, rm } from 'node:fs/promises';
import { resolve, basename } from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import { createServer } from 'vite';

// Exercise Vite's served transform cache, rather than reading the source file directly.
test('development server invalidates cached modules after a mounted source edit', async () => {
  const directory = await mkdtemp(resolve('watch-check-'));
  const file = resolve(directory, 'probe.ts');
  let server;
  try {
    await writeFile(file, 'export const marker: string = "before-edit";');
    server = await createServer({ configFile: resolve('vite.config.ts'),
      logLevel: 'silent', server: { host: '127.0.0.1', port: 0, open: false },
    });
    assert.equal(server.config.server.watch.usePolling, true);
    await server.listen();
    const port = server.httpServer.address().port;
    const url = 'http://127.0.0.1:' + port + '/' + basename(directory) + '/probe.ts';
    const initial = await fetch(url);
    assert.equal(initial.status, 200);
    assert.match(await initial.text(), /before-edit/);
    // Allow polling to record the initial stat before making the next edit.
    await delay(500);
    await writeFile(file, 'export const marker: string = "after-edit";');
    const deadline = Date.now() + 4000;
    let served = '';
    while (Date.now() < deadline) {
      served = await (await fetch(url)).text();
      if (served.includes('after-edit')) break;
      await delay(100);
    }
    assert.match(served, /after-edit/, 'Vite kept serving the stale cached module');
  } finally {
    if (server) await server.close();
    await rm(directory, { recursive: true, force: true });
  }
});
