#!/usr/bin/env node

import { createHash } from 'node:crypto';
import { spawn, spawnSync } from 'node:child_process';
import { once } from 'node:events';
import { access, mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import process from 'node:process';

const root = process.cwd();
const sixProngOrigin = process.argv[2] ?? 'http://127.0.0.1:55135';
const rehearsalOrigin = process.argv[3] ?? 'http://127.0.0.1:55142';
const relativeOutput = process.argv[4] ?? 'data/local/verification/campaign-demo-2026-10-28-r1';
const output = path.resolve(root, relativeOutput);
const profileDir = path.join(output, 'chrome-profile');
const frameDir = path.join(output, 'frames');
const receiptPath = path.join(output, 'run-receipt.json');
const videoPath = path.join(output, 'mathcase-campaign-demo.mp4');
const viewport = { width: 1600, height: 900, deviceScaleFactor: 1 };
const sceneSeconds = 7.2;
const tutteRunID = 'campaign-l5-1-tutte-perfect-matching-20261028-r2';
const tutteURL = `${rehearsalOrigin}/ui/prototype/index.html#case/campaign-l5-1/${tutteRunID}/understand`;
const scenes = [];

const isoNow = () => new Date().toISOString();
const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');
const delay = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

async function locateExecutable(name, candidates = []) {
  for (const candidate of candidates) {
    try {
      await access(candidate);
      return candidate;
    } catch {
      // Try the next explicit path.
    }
  }
  const result = spawnSync('where.exe', [name], { encoding: 'utf8', windowsHide: true });
  if (result.status === 0) {
    const found = result.stdout.split(/\r?\n/).map((line) => line.trim()).find(Boolean);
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
  let nextID = 0;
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
    const id = ++nextID;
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
    throw new Error(response.exceptionDetails.exception?.description || response.exceptionDetails.text || 'Browser expression failed.');
  }
  return response.result?.value;
}

async function waitFor(send, expression, label, timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const result = await evaluate(send, expression);
    if (result) return result;
    await delay(250);
  }
  throw new Error(`Timed out waiting for ${label}.`);
}

async function navigate(send, url, readyExpression, label) {
  await send('Page.navigate', { url });
  await waitFor(send, `document.readyState === 'complete' && (${readyExpression})`, label);
  await delay(700);
}

async function captureScene(send, name, caption, setupExpression, index) {
  const state = await evaluate(send, setupExpression);
  if (!state?.ok) throw new Error(`${name}: ${state?.reason ?? 'scene did not meet its acceptance check.'}`);
  await delay(600);
  const screenshot = await send('Page.captureScreenshot', {
    format: 'png',
    fromSurface: true,
    captureBeyondViewport: false,
  });
  const bytes = Buffer.from(screenshot.data, 'base64');
  const filename = `scene-${String(index + 1).padStart(2, '0')}-${name}.png`;
  const framePath = path.join(frameDir, filename);
  await writeFile(framePath, bytes, { flag: 'wx' });
  const scene = {
    index: index + 1,
    name,
    caption,
    url: state.url,
    visible_text_sha256: sha256(Buffer.from(state.visibleText ?? '', 'utf8')),
    screenshot_path: path.relative(root, framePath).replaceAll('\\', '/'),
    screenshot_sha256: sha256(bytes),
    duration_seconds: sceneSeconds,
  };
  scenes.push(scene);
  return scene;
}

async function main() {
  try {
    await access(output).then(() => { throw new Error(`Output already exists: ${output}`); }, () => {});
  } catch (error) {
    if (error.message?.startsWith('Output already exists:')) throw error;
  }
  await mkdir(frameDir, { recursive: true });
  await mkdir(profileDir, { recursive: true });

  const chrome = await locateExecutable('chrome.exe', [
    path.join(process.env.ProgramFiles ?? 'C:\\Program Files', 'Google', 'Chrome', 'Application', 'chrome.exe'),
    path.join(process.env['ProgramFiles(x86)'] ?? 'C:\\Program Files (x86)', 'Google', 'Chrome', 'Application', 'chrome.exe'),
  ]);
  const ffmpeg = await locateExecutable('ffmpeg.exe');
  const ffprobe = path.join(path.dirname(ffmpeg), 'ffprobe.exe');
  const receipt = {
    schema_version: 'mathcase-campaign-demo-capture-v1',
    status: 'IN_PROGRESS',
    started_at_utc: isoNow(),
    source: {
      six_prong_url: `${sixProngOrigin}/ui/prototype/index.html#case/two-congruence-example/understand`,
      rehearsal_url: `${rehearsalOrigin}/ui/prototype/index.html`,
      selected_campaign_run_id: tutteRunID,
      content_class: 'PRIVATE_LOCAL_UI_WALKTHROUGH',
      provider_calls: 0,
      external_network: 'BLOCKED_BY_CHROME_HOST_RESOLVER_RULES_AND_CHECKED_BY_REQUEST_LOG',
      not_submission_ready_reason: 'Silent local-only walkthrough; source rights, independent review, judge access, and final qualification remain open.',
    },
    capture: {
      chrome_path: chrome,
      ffmpeg_path: ffmpeg,
      viewport,
      audio: 'NONE',
      scenes,
    },
    outputs: {},
    errors: [],
  };
  let child;
  let debuggerConnection;

  try {
    const caseContextURL = `${rehearsalOrigin}/api/case-context?case_id=campaign-l5-1&run_id=${encodeURIComponent(tutteRunID)}`;
    const caseContextResponse = await fetch(caseContextURL, { cache: 'no-store' });
    if (!caseContextResponse.ok) throw new Error(`Pinned Tutte context returned HTTP ${caseContextResponse.status}.`);
    const caseContextBytes = Buffer.from(await caseContextResponse.arrayBuffer());
    const caseContext = JSON.parse(caseContextBytes.toString('utf8'));
    if (caseContext.case_id !== 'campaign-l5-1' || caseContext.selected_run?.run_id !== tutteRunID) {
      throw new Error('The read-only context endpoint did not return the exact pinned Tutte run.');
    }
    receipt.source.tutte_case_context_sha256 = sha256(caseContextBytes);
    receipt.source.tutte_statement_sha256 = caseContext.statement_sha256;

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
      `--user-data-dir=${profileDir}`,
      '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
      'about:blank',
    ], { stdio: 'ignore', windowsHide: true });

    const activePortText = await waitForFile(path.join(profileDir, 'DevToolsActivePort'), child);
    const debuggerPort = Number(activePortText.split(/\r?\n/)[0]);
    if (!Number.isInteger(debuggerPort) || debuggerPort < 1) throw new Error('Chrome did not publish a valid DevTools port.');
    const browserResponse = await fetch(`http://127.0.0.1:${debuggerPort}/json/version`);
    if (!browserResponse.ok) throw new Error(`Chrome DevTools returned HTTP ${browserResponse.status}.`);
    const browserInfo = await browserResponse.json();
    const targetResponse = await fetch(`http://127.0.0.1:${debuggerPort}/json/new?about:blank`, { method: 'PUT' });
    if (!targetResponse.ok) throw new Error(`Chrome page target creation returned HTTP ${targetResponse.status}.`);
    const target = await targetResponse.json();
    debuggerConnection = await connectDebugger(target.webSocketDebuggerUrl);
    const send = debuggerConnection.send;
    await send('Page.enable');
    await send('Runtime.enable');
    await send('Network.enable');

    const sixProngURL = `${sixProngOrigin}/ui/prototype/index.html#case/two-congruence-example/understand`;
    await navigate(send, sixProngURL, `Boolean(document.getElementById('workspace-title')?.textContent?.trim())`, 'six-prong case');
    await waitFor(send, `(() => { const node=document.getElementById('case-journey'); return Boolean(node && !node.hidden && document.getElementById('case-journey-content')?.children.length >= 6); })()`, 'all six connected prongs');
    await captureScene(send, 'six-prong-case', 'ONE CASE · The six connected stages keep question, assumptions, prior work, proof, explanation, and next steps together.', `(() => { const node=document.getElementById('case-journey'); const content=document.getElementById('case-journey-content'); node.open=true; node.scrollIntoView({block:'start',behavior:'instant'}); return {ok:!node.hidden && content.children.length>=6,url:location.href,visibleText:node.innerText}; })()`, scenes.length);

    const intakeURL = `${rehearsalOrigin}/ui/prototype/index.html#intake`;
    await navigate(send, intakeURL, `Boolean(document.getElementById('problem-campaign-toggle'))`, 'campaign intake');
    await waitFor(send, `document.getElementById('problem-campaign-status')?.textContent?.includes('39 bounded search runs')`, '30/30 campaign projection');
    await captureScene(send, 'campaign-30-of-30', '30/30 DISTINCT PROBLEMS · 39 bounded searches. Outcomes stay experimental until the independent review gates pass.', `(() => { const toggle=document.getElementById('problem-campaign-toggle'); if(document.getElementById('problem-campaign-panel').hidden) toggle.click(); const panel=document.getElementById('problem-campaign-panel'); panel.scrollIntoView({block:'start',behavior:'instant'}); const text=document.getElementById('problem-campaign-status')?.innerText||''; return {ok:!panel.hidden && text.includes('30 proposed slots') && text.includes('30 distinct problems searched') && text.includes('39 bounded search runs'),reason:text,url:location.href,visibleText:text+' '+panel.innerText}; })()`, scenes.length);

    await evaluate(send, `(() => { const level=[...document.querySelectorAll('#problem-campaign-levels button')].find(button=>button.textContent.trim()==='Level 5'); if(!level) return false; level.click(); return true; })()`);
    await waitFor(send, `Boolean(document.querySelector('#problem-campaign-slot-list [data-campaign-slot-id="L5-1"]'))`, 'L5-1 campaign row');
    await captureScene(send, 'campaign-slot-identity', 'ACTUAL CASE · The campaign card names the pinned Tutte target while keeping the unresolved proposal caveat visible.', `(() => { const slot=document.querySelector('#problem-campaign-slot-list [data-campaign-slot-id="L5-1"]'); const heading=slot?.querySelector('h4')?.textContent?.trim()||''; const text=slot?.innerText||''; slot?.scrollIntoView({block:'start',behavior:'instant'}); const ok=heading==='L5-1 · Tutte perfect-matching theorem' && text.includes('A finite graph has a perfect matching exactly when it has no Tutte violator.') && text.includes('Original proposal remains unresolved') && text.includes('owner approval and independent statement/difficulty review remain pending'); return {ok,reason:heading+' · '+text.slice(0,900),url:location.href,visibleText:text}; })()`, scenes.length);
    const openedTutteRun = await evaluate(send, `(() => { const slot=document.querySelector('#problem-campaign-slot-list [data-campaign-slot-id="L5-1"]'); const button=[...slot.querySelectorAll('button')].find(value=>value.textContent.trim()==='Open this campaign run'); if(!button) return false; button.click(); return true; })()`);
    if (!openedTutteRun) throw new Error('The read-only campaign row did not expose its saved Tutte run.');
    await waitFor(send, `location.hash.includes(${JSON.stringify(tutteRunID)})`, 'pinned Tutte run selection');
    await waitFor(send, `(() => { const node=document.getElementById('post30-optimization-panel'); return Boolean(node && !node.hidden && node.innerText.length>300); })()`, 'automatic post-30 context report');
    await captureScene(send, 'automatic-context-and-measurement', 'PINNED GRAPH CASE · MathCase assembles the bounded, hash-bound context automatically. The measured run used fewer tactics but took longer overall.', `(() => { const node=document.getElementById('post30-optimization-panel'); node.scrollIntoView({block:'start',behavior:'instant'}); const text=node.innerText||''; return {ok:!node.hidden && text.includes('15222') && text.includes('259.415'),reason:text.slice(0,1200),url:location.href,visibleText:text}; })()`, scenes.length);

    await evaluate(send, `document.getElementById('tab-attempts')?.click()`);
    await waitFor(send, `document.getElementById('tab-attempts')?.getAttribute('aria-selected')==='true'`, 'pinned-run evidence tab');
    await captureScene(send, 'attempt-evidence-boundary', 'EVIDENCE BOUNDARY · Candidate, local kernel check, runner mismatch, and pending standard review remain separate states.', `(() => { const pane=document.getElementById('pane-attempts'); const text=pane?.innerText||''; pane?.scrollIntoView({block:'start',behavior:'instant'}); return {ok:Boolean(pane && document.getElementById('tab-attempts')?.getAttribute('aria-selected')==='true' && text.length>100),reason:text.slice(0,900),url:location.href,visibleText:text}; })()`, scenes.length);

    await navigate(send, `${rehearsalOrigin}/ui/prototype/index.html#item/nat-add-assoc/understand`, `document.getElementById('workspace-title')?.textContent?.trim()==='Associativity of natural-number addition'`, 'portable proof case transition');
    await waitFor(send, `document.getElementById('post30-optimization-panel')?.hidden===true`, 'case-bound post-30 panel clearing');
    await captureScene(send, 'case-bound-evidence', 'CASE-BOUND EVIDENCE · The Tutte optimization panel clears when another portable case opens.', `(() => { const panel=document.getElementById('post30-optimization-panel'); const text=document.getElementById('workspace-title')?.textContent?.trim()||''; return {ok:Boolean(panel?.hidden && text.length>0),reason:text,url:location.href,visibleText:text+' · post-30 panel hidden'}; })()`, scenes.length);

    const unexpectedHosts = [...debuggerConnection.networkHosts].filter((host) => host !== '127.0.0.1' && host !== 'localhost');
    if (unexpectedHosts.length) throw new Error(`Unexpected non-local browser requests: ${unexpectedHosts.join(', ')}.`);
    receipt.capture.chrome_product = browserInfo.Browser;
    receipt.capture.chrome_protocol_version = browserInfo['Protocol-Version'];
    receipt.capture.network_hosts = [...debuggerConnection.networkHosts].sort();
    receipt.capture.scenes = scenes;

    const concatPath = path.join(output, 'video-frames.txt');
    const concatRows = [];
    for (const scene of scenes) {
      const absolute = path.resolve(root, scene.screenshot_path).replaceAll('\\', '/').replaceAll("'", "'\\''");
      concatRows.push(`file '${absolute}'`, `duration ${sceneSeconds}`);
    }
    const lastFrame = path.resolve(root, scenes.at(-1).screenshot_path).replaceAll('\\', '/').replaceAll("'", "'\\''");
    concatRows.push(`file '${lastFrame}'`);
    await writeFile(concatPath, `${concatRows.join('\n')}\n`, { flag: 'wx' });
    const encode = spawnSync(ffmpeg, [
      '-hide_banner', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', concatPath,
      '-fps_mode', 'cfr', '-r', '30', '-vf', 'scale=1600:900:flags=lanczos,format=yuv420p',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '22', '-movflags', '+faststart', '-an', videoPath,
    ], { encoding: 'utf8', windowsHide: true });
    if (encode.status !== 0) throw new Error(`FFmpeg failed (${encode.status}): ${encode.stderr || encode.stdout}`);
    const probeRun = spawnSync(ffprobe, [
      '-v', 'error', '-show_entries', 'format=duration:stream=codec_name,width,height,nb_frames', '-of', 'json', videoPath,
    ], { encoding: 'utf8', windowsHide: true });
    if (probeRun.status !== 0) throw new Error(`ffprobe failed: ${probeRun.stderr || probeRun.stdout}`);
    const probe = JSON.parse(probeRun.stdout);
    const videoStream = probe.streams?.find((stream) => stream.codec_name === 'h264');
    const duration = Number(probe.format?.duration ?? 0);
    if (!videoStream || videoStream.width !== viewport.width || videoStream.height !== viewport.height || duration <= 20 || duration >= 180) {
      throw new Error('The final video did not meet its codec, size, or under-three-minute checks.');
    }
    const videoBytes = await readFile(videoPath);
    receipt.outputs = {
      video_path: path.relative(root, videoPath).replaceAll('\\', '/'),
      video_sha256: sha256(videoBytes),
      video_bytes: videoBytes.length,
      video_probe: probe,
      scene_count: scenes.length,
      scene_index_path: path.relative(root, path.join(output, 'scene-index.json')).replaceAll('\\', '/'),
    };
    await writeFile(path.join(output, 'scene-index.json'), `${JSON.stringify(scenes, null, 2)}\n`, { flag: 'wx' });
    receipt.status = 'CAPTURED_SILENT_LOCAL_UI_WALKTHROUGH_NO_PROVIDER_CALL';
  } catch (error) {
    receipt.status = 'FAILED_ATTEMPT_PRESERVED';
    receipt.errors.push(error.message || String(error));
  } finally {
    receipt.finished_at_utc = isoNow();
    if (debuggerConnection?.socket?.readyState === WebSocket.OPEN) debuggerConnection.socket.close();
    if (child && child.exitCode === null) child.kill();
    await writeFile(receiptPath, `${JSON.stringify(receipt, null, 2)}\n`, { flag: 'wx' });
  }
  console.log(JSON.stringify(receipt, null, 2));
  if (receipt.status !== 'CAPTURED_SILENT_LOCAL_UI_WALKTHROUGH_NO_PROVIDER_CALL') process.exitCode = 1;
}

main().catch((error) => {
  console.error(error.stack || error.message || String(error));
  process.exitCode = 1;
});
