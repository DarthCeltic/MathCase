#!/usr/bin/env node

import { createHash } from 'node:crypto';
import { spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { mkdir, readFile, writeFile, access } from 'node:fs/promises';
import path from 'node:path';
import process from 'node:process';

const root = process.cwd();
const relativeOutput = process.argv[2] ?? 'data/local/verification/goal-continuation-2026-10-25/video-qa-r5';
const output = path.resolve(root, relativeOutput);
const captureProfile = path.join(output, 'chrome-profile');
const frameDir = path.join(output, 'frames');
const receiptPath = path.join(output, 'run-receipt.json');
const videoPath = path.join(output, 'mathcase-proofdesk-demo.mp4');
const sceneSeconds = 4.5;
const viewport = { width: 1600, height: 900, deviceScaleFactor: 1 };
const pageUrl = 'http://127.0.0.1:55135/ui/prototype/index.html?owner-view=video-demo-r2#case/bootstrap-dossier-0000/bootstrap0000-m4-lean-f3f27190f1ecf49e19e83419ad227c0b/understand';
const scenes = [
  { tab: 'understand', caption: 'CASE · A known theorem, stated in plain language', selector: '#pane-understand' },
  { tab: 'attempts', caption: 'ATTEMPTS · The checked result stays tied to this case', selector: '#pane-attempts', lastRun: true },
  { tab: 'explain', caption: 'EXPLANATION · Five tiers remain candidate text pending review', selector: '#pane-explain' },
  { tab: 'review', caption: 'DOSSIER · Unsigned, with open evidence and review gates', selector: '#pane-review', dossier: true },
  { tab: 'sources', caption: 'EVIDENCE · A plain-language summary opens before technical details', selector: '#pane-sources', openEvidence: true },
];

const isoNow = () => new Date().toISOString();
const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');
const delay = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

async function hashFile(filePath) {
  return sha256(await readFile(filePath));
}

async function locateExecutable(name, candidates = []) {
  for (const candidate of candidates) {
    try {
      await access(candidate);
      return candidate;
    } catch {
      // Continue through the explicit installation candidates.
    }
  }
  const where = spawnSync('where.exe', [name], { encoding: 'utf8', windowsHide: true });
  if (where.status === 0) {
    const found = where.stdout.split(/\r?\n/).map((line) => line.trim()).find(Boolean);
    if (found) return found;
  }
  throw new Error(`Could not locate ${name}.`);
}

async function waitForFile(filePath, child, timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) throw new Error(`Chrome exited early with code ${child.exitCode}.`);
    try {
      return await readFile(filePath, 'utf8');
    } catch {
      await delay(100);
    }
  }
  throw new Error(`Timed out waiting for ${filePath}.`);
}

async function connectDebugger(webSocketUrl) {
  const socket = new WebSocket(webSocketUrl);
  await Promise.race([
    once(socket, 'open'),
    once(socket, 'error').then(([error]) => Promise.reject(error)),
  ]);

  let nextId = 0;
  const pending = new Map();
  const networkHosts = new Set();
  socket.addEventListener('message', (event) => {
    let message;
    try {
      message = JSON.parse(event.data);
    } catch {
      return;
    }
    if (message.method === 'Network.requestWillBeSent') {
      try {
        networkHosts.add(new URL(message.params.request.url).hostname);
      } catch {
        networkHosts.add('invalid-url');
      }
    }
    if (message.id && pending.has(message.id)) {
      const waiter = pending.get(message.id);
      pending.delete(message.id);
      if (message.error) waiter.reject(new Error(message.error.message));
      else waiter.resolve(message.result ?? {});
    }
  });

  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++nextId;
    pending.set(id, { resolve, reject });
    socket.send(JSON.stringify({ id, method, params }));
  });
  return { socket, send, networkHosts };
}

async function evaluate(send, expression) {
  const response = await send('Runtime.evaluate', {
    expression,
    awaitPromise: true,
    returnByValue: true,
    userGesture: true,
  });
  if (response.exceptionDetails) {
    throw new Error(response.exceptionDetails.text || 'Browser expression failed.');
  }
  return response.result?.value;
}

async function writeScene(send, scene, index) {
  const expression = `(() => {
    const selectedCase = document.querySelector('#workspace-title')?.textContent?.trim();
    if (selectedCase !== 'Membership in a two-item list') {
      throw new Error('Unexpected case: ' + selectedCase);
    }
    const tab = document.getElementById('tab-${scene.tab}');
    if (!tab) throw new Error('Missing workspace tab ${scene.tab}');
    tab.click();
    const panel = document.querySelector('${scene.selector}');
    if (!panel) throw new Error('Missing workspace panel ${scene.selector}');
    if ('${scene.tab}' === 'understand') window.scrollTo({ top: 0, behavior: 'instant' });
    else if ('${scene.tab}' === 'attempts' && ${scene.lastRun === true}) {
      const cards = Array.from(document.querySelectorAll('#workspace-run-list > article'));
      const last = cards.at(-1);
      if (!last) throw new Error('No reopened attempt cards are available.');
      const proofDetails = last.querySelector('details');
      if (proofDetails) proofDetails.open = false;
      last.scrollIntoView({ block: 'start', behavior: 'instant' });
    } else panel.scrollIntoView({ block: 'start', behavior: 'instant' });
    let caption = document.getElementById('mc-demo-caption');
    if (!caption) {
      caption = document.createElement('div');
      caption.id = 'mc-demo-caption';
      caption.style.cssText = 'position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:2147483647;max-width:calc(100vw - 48px);padding:13px 20px;border:1px solid rgba(200,148,82,.9);border-radius:10px;background:rgba(4,14,24,.94);box-shadow:0 10px 35px rgba(0,0,0,.4);color:#f1dfbd;font:600 16px/1.4 Segoe UI,Arial,sans-serif;letter-spacing:.02em;text-align:center;white-space:nowrap';
      document.body.appendChild(caption);
    }
    caption.textContent = ${JSON.stringify(scene.caption)};
    return { selectedCase, selectedTab: tab.getAttribute('aria-selected'), title: document.title };
  })()`;
  const state = await evaluate(send, expression);
  if (state?.selectedTab !== 'true') throw new Error(`The ${scene.tab} view did not become selected.`);
  if (scene.dossier) {
    const deadline = Date.now() + 8000;
    let packetVisible = false;
    while (Date.now() < deadline) {
      packetVisible = await evaluate(send, `Boolean(document.getElementById('bootstrap-review-packet') && !document.getElementById('bootstrap-review-packet').hidden)`);
      if (packetVisible) break;
      await delay(250);
    }
    if (!packetVisible) throw new Error('The existing Bootstrap review packet did not reopen.');
    await evaluate(send, `document.getElementById('bootstrap-review-packet').scrollIntoView({block:'start',behavior:'instant'})`);
  }
  if (scene.openEvidence) {
    const buttonClicked = await evaluate(send, `(() => { const button = document.querySelector('#pane-sources button[data-evidence-href]'); if (!button) return false; button.click(); return true; })()`);
    if (!buttonClicked) throw new Error('The case did not expose a readable evidence action.');
    const deadline = Date.now() + 8000;
    let recordReady = false;
    while (Date.now() < deadline) {
      recordReady = await evaluate(send, `Boolean(document.getElementById('evidence-record-dialog')?.open && document.getElementById('evidence-record-summary')?.textContent?.trim())`);
      if (recordReady) break;
      await delay(250);
    }
    if (!recordReady) throw new Error('The evidence reader did not show a human-readable summary.');
  }
  await delay(500);
  const screenshot = await send('Page.captureScreenshot', {
    format: 'png',
    fromSurface: true,
    captureBeyondViewport: false,
  });
  const framePath = path.join(frameDir, `scene-${String(index + 1).padStart(2, '0')}-${scene.tab}.png`);
  const bytes = Buffer.from(screenshot.data, 'base64');
  await writeFile(framePath, bytes, { flag: 'wx' });
  return {
    index: index + 1,
    tab: scene.tab,
    caption: scene.caption,
    selected_case: state.selectedCase,
    screenshot_path: path.relative(root, framePath).replaceAll('\\', '/'),
    screenshot_sha256: sha256(bytes),
    duration_seconds: sceneSeconds,
  };
}

async function main() {
  try {
    await access(output).then(() => { throw new Error(`Output already exists: ${output}`); }, () => {});
  } catch (error) {
    if (error.message?.startsWith('Output already exists:')) throw error;
  }

  await mkdir(frameDir, { recursive: true });
  await mkdir(captureProfile, { recursive: true });
  const chrome = await locateExecutable('chrome.exe', [
    path.join(process.env.ProgramFiles ?? 'C:\\Program Files', 'Google', 'Chrome', 'Application', 'chrome.exe'),
    path.join(process.env['ProgramFiles(x86)'] ?? 'C:\\Program Files (x86)', 'Google', 'Chrome', 'Application', 'chrome.exe'),
  ]);
  const ffmpeg = await locateExecutable('ffmpeg.exe');
  const startedAt = isoNow();
  let child;
  let cdp;
  const receipt = {
    schema_version: 'mathcase-proofdesk-demo-capture-v1',
    status: 'IN_PROGRESS',
    started_at_utc: startedAt,
    source: {
      url: pageUrl,
      case_id: 'bootstrap-dossier-0000',
      run_id: 'bootstrap0000-m4-lean-f3f27190f1ecf49e19e83419ad227c0b',
      claim_class: 'BOOTSTRAP/CALIBRATION',
      case_context_snapshot_path: path.relative(root, path.join(output, 'case-context-response.json')).replaceAll('\\', '/'),
      provider_dispatch: 'NOT_PERFORMED',
      external_network: 'BLOCKED_BY_HOST_RESOLVER_RULES_AND_CHECKED_BY_REQUEST_LOG',
    },
    capture: {
      chrome_path: chrome,
      ffmpeg_path: ffmpeg,
      viewport,
      audio: 'NONE',
      scenes: [],
    },
    outputs: {},
    errors: [],
  };

  try {
    child = spawn(chrome, [
      '--headless=new',
      '--disable-gpu',
      '--disable-extensions',
      '--disable-background-mode',
      '--disable-background-networking',
      '--disable-component-update',
      '--disable-sync',
      '--hide-scrollbars',
      `--window-size=${viewport.width},${viewport.height}`,
      '--remote-debugging-port=0',
      '--remote-allow-origins=*',
      `--user-data-dir=${captureProfile}`,
      '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
      'about:blank',
    ], { stdio: 'ignore', windowsHide: true });
    child.on('error', (error) => receipt.errors.push(`Chrome launch: ${error.message}`));

    const activePortText = await waitForFile(path.join(captureProfile, 'DevToolsActivePort'), child);
    const port = Number(activePortText.split(/\r?\n/)[0]);
    if (!Number.isInteger(port) || port < 1) throw new Error('Chrome did not publish a valid DevTools port.');
    const versionResponse = await fetch(`http://127.0.0.1:${port}/json/version`);
    if (!versionResponse.ok) throw new Error(`Chrome DevTools version request failed: HTTP ${versionResponse.status}.`);
    const browserInfo = await versionResponse.json();
    const targetResponse = await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent(pageUrl)}`, { method: 'PUT' });
    if (!targetResponse.ok) throw new Error(`Chrome page target creation failed: HTTP ${targetResponse.status}.`);
    const target = await targetResponse.json();
    cdp = await connectDebugger(target.webSocketDebuggerUrl);
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Network.enable');

    const contextResponse = await fetch('http://127.0.0.1:55135/api/case-context?case_id=bootstrap-dossier-0000', { cache: 'no-store' });
    if (!contextResponse.ok) throw new Error(`The exact case context could not be read: HTTP ${contextResponse.status}.`);
    const contextBytes = Buffer.from(await contextResponse.arrayBuffer());
    const caseContext = JSON.parse(contextBytes.toString('utf8'));
    if (caseContext.case_id !== 'bootstrap-dossier-0000' || caseContext.selected_run?.run_id !== 'bootstrap0000-m4-lean-f3f27190f1ecf49e19e83419ad227c0b' || caseContext.selected_run?.kernel_passed !== true || caseContext.selected_run?.axioms_passed !== true) {
      throw new Error('The saved case context did not bind the expected kernel-and-axiom-passed run.');
    }
    await writeFile(path.join(output, 'case-context-response.json'), contextBytes, { flag: 'wx' });
    receipt.source.case_context_sha256 = sha256(contextBytes);
    receipt.source.statement_sha256 = caseContext.statement_sha256;
    receipt.source.selected_run_receipt_sha256 = caseContext.selected_run.receipt_sha256;
    receipt.source.selected_run_proof_sha256 = caseContext.selected_run.proof_sha256;
    receipt.source.selected_run_kernel_and_axioms_passed = true;
    receipt.source.exposition_state = caseContext.expositor?.state ?? 'NOT_RECORDED';

    const readyDeadline = Date.now() + 20000;
    let loaded = false;
    while (Date.now() < readyDeadline) {
      const state = await evaluate(cdp.send, `({ ready: document.readyState, caseTitle: document.querySelector('#workspace-title')?.textContent?.trim(), caseId: new URL(location.href).hash.split('/')[1] })`);
      if (state?.ready === 'complete' && state.caseTitle === 'Membership in a two-item list' && state.caseId === 'bootstrap-dossier-0000') {
        loaded = true;
        break;
      }
      await delay(250);
    }
    if (!loaded) throw new Error('The local MathCase workspace did not finish loading the requested saved case.');

    receipt.capture.chrome_product = browserInfo.Browser;
    receipt.capture.chrome_protocol_version = browserInfo['Protocol-Version'];
    receipt.capture.preview_identity = await evaluate(cdp.send, `document.querySelector('#preview-backend-status')?.getAttribute('aria-label') || document.querySelector('#preview-backend-status')?.textContent?.trim() || 'preview identity unavailable'`);
    for (const [index, scene] of scenes.entries()) {
      receipt.capture.scenes.push(await writeScene(cdp.send, scene, index));
    }

    const nonLocalHosts = [...cdp.networkHosts].filter((host) => !['127.0.0.1', 'localhost'].includes(host));
    if (nonLocalHosts.length > 0) throw new Error(`Unexpected non-local network requests: ${nonLocalHosts.join(', ')}`);
    receipt.capture.network_hosts = [...cdp.networkHosts].sort();

    const concatPath = path.join(output, 'video-frames.txt');
    const concatRows = [];
    for (const scene of receipt.capture.scenes) {
      const absolute = path.resolve(root, scene.screenshot_path).replaceAll('\\', '/').replaceAll("'", "'\\''");
      concatRows.push(`file '${absolute}'`, `duration ${sceneSeconds}`);
    }
    const lastAbsolute = path.resolve(root, receipt.capture.scenes.at(-1).screenshot_path).replaceAll('\\', '/').replaceAll("'", "'\\''");
    concatRows.push(`file '${lastAbsolute}'`);
    await writeFile(concatPath, `${concatRows.join('\n')}\n`, { flag: 'wx' });

    const ffmpegResult = spawnSync(ffmpeg, [
      '-hide_banner', '-loglevel', 'error', '-y',
      '-f', 'concat', '-safe', '0', '-i', concatPath,
      '-fps_mode', 'cfr', '-r', '30',
      '-vf', 'scale=1600:900:flags=lanczos,format=yuv420p',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '22',
      '-movflags', '+faststart', '-an', videoPath,
    ], { encoding: 'utf8', windowsHide: true });
    if (ffmpegResult.status !== 0) throw new Error(`FFmpeg failed (${ffmpegResult.status}): ${ffmpegResult.stderr || ffmpegResult.stdout}`);

    const ffprobe = path.join(path.dirname(ffmpeg), 'ffprobe.exe');
    const probeResult = spawnSync(ffprobe, [
      '-v', 'error', '-show_entries', 'format=duration:stream=codec_name,width,height,nb_frames', '-of', 'json', videoPath,
    ], { encoding: 'utf8', windowsHide: true });
    if (probeResult.status !== 0) throw new Error(`ffprobe failed (${probeResult.status}): ${probeResult.stderr}`);
    const probe = JSON.parse(probeResult.stdout);
    const videoStream = probe.streams?.find((stream) => stream.codec_name === 'h264');
    if (!videoStream || videoStream.width !== viewport.width || videoStream.height !== viewport.height || Number(probe.format?.duration ?? 0) < 20) {
      throw new Error('The rendered video failed codec, dimension, or duration validation.');
    }

    receipt.outputs.video_path = path.relative(root, videoPath).replaceAll('\\', '/');
    receipt.outputs.video_sha256 = await hashFile(videoPath);
    receipt.outputs.video_bytes = (await readFile(videoPath)).length;
    receipt.outputs.video_probe = probe;
    receipt.outputs.scene_index_path = path.relative(root, path.join(output, 'scene-index.json')).replaceAll('\\', '/');
    receipt.status = 'CAPTURED_LOCAL_UI_ONLY_NO_PROVIDER_CALL';
    receipt.finished_at_utc = isoNow();
    await writeFile(path.join(output, 'scene-index.json'), `${JSON.stringify(receipt.capture.scenes, null, 2)}\n`, { flag: 'wx' });
  } catch (error) {
    receipt.status = 'FAILED_ATTEMPT_PRESERVED';
    receipt.finished_at_utc = isoNow();
    receipt.errors.push(error.message || String(error));
  } finally {
    if (cdp?.socket?.readyState === WebSocket.OPEN) cdp.socket.close();
    if (child && child.exitCode === null) child.kill();
    await writeFile(receiptPath, `${JSON.stringify(receipt, null, 2)}\n`, { flag: 'wx' });
  }

  console.log(JSON.stringify(receipt, null, 2));
  if (receipt.status !== 'CAPTURED_LOCAL_UI_ONLY_NO_PROVIDER_CALL') process.exitCode = 1;
}

main().catch((error) => {
  console.error(error.stack || error.message || String(error));
  process.exitCode = 1;
});
