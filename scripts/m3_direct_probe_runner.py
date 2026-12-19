#!/usr/bin/env python3
from datetime import datetime, timezone
from pathlib import Path
import argparse, hashlib, json, os, re, shutil, subprocess, sys, threading, time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.m3_replay_imports import rewrite_replay_imports
from scripts.m3_cache_provenance import cache_lean_path, cache_mount_args, load_cache_provenance
from scripts.m3_run_instrumentation import (
    cache_volume_mount_args,
    instrument_replay_source,
    phase_split,
    validate_cache_volume_receipts,
)
from scripts import m3_before_side_prescreen as before_screen

IMAGE = 'sha256:4369ceac887f69dfcc4b7247f1f70513da4dcdbb8dfb730f4fad399814b32b1d'
REVISION = '0df444a360eaa60ab8c11dca51a86af692955474'
LEAN_TOOLCHAIN = 'Lean 4.33.1'
LEAN_VERSION = re.compile(r'Lean \(version 4\.33\.1(?:[,)]|\s)')
LEAN_VERSION_PREFLIGHT_BUDGET_SECONDS = 90.0
LEAN_VERSION_PREFLIGHT_ATTEMPT_SECONDS = 30.0
LEAN_VERSION_PREFLIGHT_RETRY_INTERVAL_SECONDS = 1.0
NO_AXIOMS = re.compile(r"(?m)^'([^\r\n]+?)' does not depend on any axioms[ \t]*$")
HAS_AXIOMS = re.compile(r"(?ms)^'([^\r\n]+?)' depends on axioms:[ \t]*\[(.*?)\]")
PRINT = re.compile(r'(?m)^\s*#print axioms\s+([A-Za-z_][A-Za-z0-9_\'.]*)\s*$')

def sha(data): return hashlib.sha256(data).hexdigest()
def now(): return datetime.now(timezone.utc).isoformat()

def parse_axiom_observations(text):
    """Parse Lean's #print axioms output, including axiom lists wrapped across lines."""
    observed={}
    for match in NO_AXIOMS.finditer(text):
        observed[match.group(1)]=[]
    for match in HAS_AXIOMS.finditer(text):
        payload=match.group(2).replace('\r',' ').replace('\n',' ')
        observed[match.group(1)]=[item.strip() for item in payload.split(',') if item.strip()]
    return observed

def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data); stream.flush(); os.fsync(stream.fileno())
def write_json_new(path, value):
    write_new(path, (json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))
def capture(argv, timeout=20):
    started=now(); tick=time.monotonic_ns()
    try:
        p=subprocess.run(argv, capture_output=True, check=False, timeout=timeout, shell=False)
        return {'argv':argv,'exit_code':p.returncode,'timed_out':False,'elapsed_ms':(time.monotonic_ns()-tick)//1_000_000,'started_at_utc':started,'finished_at_utc':now(),'stdout':p.stdout,'stderr':p.stderr}
    except subprocess.TimeoutExpired as exc:
        return {'argv':argv,'exit_code':None,'timed_out':True,'elapsed_ms':(time.monotonic_ns()-tick)//1_000_000,'started_at_utc':started,'finished_at_utc':now(),'stdout':exc.stdout or b'','stderr':exc.stderr or b''}

def probe_lean_version(
    docker,
    *,
    total_timeout=LEAN_VERSION_PREFLIGHT_BUDGET_SECONDS,
    attempt_timeout=LEAN_VERSION_PREFLIGHT_ATTEMPT_SECONDS,
    retry_interval=LEAN_VERSION_PREFLIGHT_RETRY_INTERVAL_SECONDS,
    capture_fn=None,
    cleanup_fn=None,
    monotonic=time.monotonic,
    sleep_fn=time.sleep,
):
    """Retry blank Lean version probes inside a bounded wall-clock preflight budget."""
    if total_timeout <= 0 or attempt_timeout <= 0 or retry_interval <= 0:
        raise ValueError('Lean version preflight timeouts and retry interval must be positive')
    if capture_fn is None:
        capture_fn = capture
    if cleanup_fn is None:
        cleanup_fn = cleanup_timed_out_preflight_container
    started=monotonic(); deadline=started+total_timeout; attempts=[]; status='TIMEOUT_NO_NONEMPTY_RESPONSE'
    final_record=None; final_text=''
    while True:
        remaining=deadline-monotonic()
        if remaining <= 0:
            break
        container=f'mathcase-lean-preflight-{os.getpid()}-{time.time_ns()}-{len(attempts)+1}'
        argv=[docker,'run','--rm','--pull=never','--name',container,'--network=none','--entrypoint=lean',IMAGE,'--version']
        record=capture_fn(argv,timeout=min(attempt_timeout,remaining))
        stdout=record.get('stdout',b'') or b''; stderr=record.get('stderr',b'') or b''
        if isinstance(stdout,str): stdout=stdout.encode('utf-8')
        if isinstance(stderr,str): stderr=stderr.encode('utf-8')
        text=stdout.decode('utf-8',errors='replace').strip()
        version_matches=bool(LEAN_VERSION.search(text))
        cleanup=None
        if record.get('timed_out'):
            cleanup=cleanup_fn(docker,container)
        if not text:
            response_disposition='EMPTY_RESPONSE_RETRY'
        elif version_matches:
            response_disposition='VALID_VERSION_RESPONSE'
        else:
            response_disposition='NONEMPTY_VERSION_MISMATCH'
        attempts.append({
            'attempt':len(attempts)+1,
            'container_name':container,
            'command_argv':argv,
            'started_at_utc':record.get('started_at_utc'),
            'finished_at_utc':record.get('finished_at_utc'),
            'exit_code':record.get('exit_code'),
            'timed_out':bool(record.get('timed_out')),
            'elapsed_ms':record.get('elapsed_ms'),
            'stdout_bytes':len(stdout),'stdout_sha256':sha(stdout),'stdout_text':text,
            'stderr_bytes':len(stderr),'stderr_sha256':sha(stderr),
            'timeout_cleanup':cleanup,
            'response_disposition':response_disposition,
        })
        final_record=record; final_text=text
        if text:
            if not version_matches:
                status='FAILED_NONEMPTY_RESPONSE_MISMATCH'
            elif record.get('exit_code')==0 and not record.get('timed_out'):
                status='PASS'
            elif record.get('timed_out') and cleanup and cleanup.get('status')=='PASS_CONTAINER_ABSENT':
                # The exact pinned version is already known from stdout; Docker's client may
                # remain hung after the container exits. Accept only after absence is verified.
                status='PASS'
            elif record.get('timed_out'):
                status='FAILED_TIMEOUT_CONTAINER_CLEANUP'
            else:
                status='FAILED_NONEMPTY_RESPONSE_MISMATCH'
            break
        if record.get('timed_out') and cleanup and cleanup.get('status')!='PASS_CONTAINER_ABSENT':
            status='FAILED_TIMEOUT_CONTAINER_CLEANUP'
            break
        remaining=deadline-monotonic()
        if remaining <= 0:
            break
        if retry_interval:
            sleep_fn(min(retry_interval,remaining))
    elapsed_ms=round((monotonic()-started)*1000,3)
    return {
        'status':status,
        'budget_seconds':total_timeout,
        'per_attempt_timeout_seconds':attempt_timeout,
        'retry_interval_seconds':retry_interval,
        'elapsed_ms':elapsed_ms,
        'attempt_count':len(attempts),
        'attempts':attempts,
        'exit_code':final_record.get('exit_code') if final_record else None,
        'timed_out':bool(final_record.get('timed_out')) if final_record else False,
        'stdout_text':final_text,
        'stdout_sha256':attempts[-1]['stdout_sha256'] if attempts else sha(b''),
        'response_disposition':attempts[-1]['response_disposition'] if attempts else 'NO_RESPONSE',
        'candidate_attempt_consumed':False,
        'infrastructure_strike_consumed':False,
    }

def capture_probe(argv, marker_dir, container, timeout=300):
    """Run Lean while the host timestamps phase markers written by the sandbox."""
    started=now(); tick=time.perf_counter(); marker_names=('imports_loaded','proofs_begin','proofs_end')
    marker_times={}; stdout_parts=[]; stderr_parts=[]; timeout_stop=None
    try:
        proc=subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL,shell=False)
    except OSError as exc:
        return {'argv':argv,'exit_code':None,'timed_out':False,'elapsed_ms':round((time.perf_counter()-tick)*1000,3),'started_at_utc':started,'finished_at_utc':now(),'stdout':b'','stderr':str(exc).encode(),'marker_times_ms':marker_times,'marker_dir':str(marker_dir),'timeout_stop':None}
    def pump(stream, parts):
        while True:
            chunk=stream.read(8192)
            if not chunk: break
            parts.append(chunk)
    readers=[threading.Thread(target=pump,args=(proc.stdout,stdout_parts),daemon=True),threading.Thread(target=pump,args=(proc.stderr,stderr_parts),daemon=True)]
    for reader in readers: reader.start()
    def observe_markers():
        for name in marker_names:
            path=marker_dir/name
            if name not in marker_times and path.is_file():
                marker_times[name]=round((time.perf_counter()-tick)*1000,3)
    timed_out=False
    while proc.poll() is None:
        observe_markers()
        if time.perf_counter()-tick>=timeout:
            timed_out=True
            try:
                stop=subprocess.run([argv[0],'stop','--timeout','5',container],capture_output=True,check=False,timeout=15,shell=False)
                timeout_stop={'argv':[argv[0],'stop','--timeout','5',container],'exit_code':stop.returncode,'stdout':stop.stdout,'stderr':stop.stderr,'timed_out':False}
            except (OSError,subprocess.TimeoutExpired) as exc:
                timeout_stop={'argv':[argv[0],'stop','--timeout','5',container],'exit_code':None,'stdout':b'','stderr':repr(exc).encode(),'timed_out':True}
            try: proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try: proc.wait(timeout=10)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait(timeout=10)
            break
        time.sleep(0.025)
    try: proc.wait(timeout=15)
    except subprocess.TimeoutExpired: proc.kill(); proc.wait(timeout=10)
    observe_markers()
    for reader in readers: reader.join(timeout=5)
    if proc.stdout: proc.stdout.close()
    if proc.stderr: proc.stderr.close()
    total=round((time.perf_counter()-tick)*1000,3)
    return {'argv':argv,'exit_code':proc.returncode,'timed_out':timed_out,'elapsed_ms':total,'started_at_utc':started,'finished_at_utc':now(),'stdout':b''.join(stdout_parts),'stderr':b''.join(stderr_parts),'marker_times_ms':marker_times,'marker_dir':str(marker_dir),'timeout_stop':timeout_stop}

def absent_record(record, container):
    err=record['stderr'].lower()
    return record['exit_code'] != 0 and not record['timed_out'] and (b'no such object' in err or b'no such container' in err)

def cleanup_timed_out_preflight_container(docker, container):
    """Stop and confirm removal of only the uniquely named timed-out preflight container."""
    actions=[]
    for argv in (
        [docker,'stop','--timeout','2',container],
        [docker,'rm','--force',container],
    ):
        record=capture(argv,timeout=5)
        actions.append({
            'argv':argv,'exit_code':record['exit_code'],'timed_out':record['timed_out'],
            'stdout_sha256':sha(record['stdout']),'stderr_sha256':sha(record['stderr']),
            'stderr_text':record['stderr'].decode('utf-8',errors='replace').strip(),
        })
    final=capture([docker,'inspect',container],timeout=5)
    actions.append({
        'argv':final['argv'],'exit_code':final['exit_code'],'timed_out':final['timed_out'],
        'stdout_sha256':sha(final['stdout']),'stderr_sha256':sha(final['stderr']),
        'stderr_text':final['stderr'].decode('utf-8',errors='replace').strip(),
    })
    return {'status':'PASS_CONTAINER_ABSENT' if absent_record(final,container) else 'FAIL_CONTAINER_PRESENCE_UNRESOLVED','actions':actions}


def before_prescreen_allows_container(receipt):
    """Fail closed unless the exact candidate Before proof passed native pre-screen."""
    return (
        isinstance(receipt, dict)
        and receipt.get('status') == 'BEFORE_ELABORATED_NATIVE_PRESCREEN_PASS'
        and receipt.get('container_replay_authorized') is True
        and receipt.get('candidate_attempt_consumed') is False
        and receipt.get('infrastructure_strike_consumed') is False
    )


def run_native_before_prescreen(draft, candidate_root, rank, replay_text, source_module, lake_manifest_sha256, output_dir):
    """Reopen and elaborate only the candidate's hash-bound Before theorem natively."""
    screen_dir = output_dir / 'native-before-prescreen'
    if screen_dir.exists():
        raise SystemExit('refusing to overwrite existing native before-prescreen evidence')
    screen_dir.mkdir()
    source_path = screen_dir / 'before-only.lean'
    stdout_path = screen_dir / 'stdout.bin'
    stderr_path = screen_dir / 'stderr.bin'
    receipt_path = screen_dir / 'run-receipt.json'
    contention_path = output_dir / 'contention-start-snapshot-r1.json'
    contention_ref = None
    if contention_path.is_file():
        contention_ref = {
            'path': contention_path.relative_to(ROOT).as_posix(),
            'sha256': sha(contention_path.read_bytes()),
        }

    stage = 'INPUT_AND_CONTENTION_PREFLIGHT'
    source_sha = None
    source_detail = None
    native_cache = None
    firewall = None
    connection = None
    version_record = None
    stdout = b''
    stderr = b''
    exit_code = None
    timed_out = False
    elapsed_ms = 0
    started = now()
    failure = None
    classified = None
    try:
        if contention_ref is None:
            raise RuntimeError('required contention-start snapshot is missing; no native or container launch permitted')
        if draft.get('owner_contention_override_in_force') is not True:
            raise RuntimeError('candidate draft does not record the owner contention override in force')
        before_name = f'MathCaseM3Rank{rank:04d}Before'
        expected_before = draft.get('candidate_before_proof')
        if not isinstance(expected_before, str) or sha(expected_before.encode('utf-8')) != draft.get('candidate_before_proof_sha256'):
            raise RuntimeError('candidate Before proof bytes do not match the pinned draft digest')
        marker = f'universe u\nsection M3Rank{rank:04d}\n'
        if replay_text.count(marker) != 1:
            raise RuntimeError('candidate template lacks one unique rank-bound statement/context boundary')
        candidate_template = replay_text[replay_text.index(marker):]
        before_source, source_detail = before_screen.compose_before_only_source(
            candidate_template, before_name, expected_before, source_module,
        )
        source_raw = before_source.encode('utf-8')
        write_new(source_path, source_raw)
        source_sha = sha(source_raw)

        stage = 'NATIVE_ENVIRONMENT_PREFLIGHT'
        native = json.loads(before_screen.NATIVE_RUN.read_text(encoding='utf-8'))
        lean_executable = Path(native['lean_executable']).resolve(strict=True)
        lean_sha = sha(lean_executable.read_bytes())
        if lean_sha != native.get('lean_executable_sha256'):
            raise RuntimeError('native Lean executable digest differs from its pinned diagnostic receipt')
        lean_path = native.get('lean_path')
        if not isinstance(lean_path, str) or any(not Path(path).is_dir() for path in lean_path.split(';')):
            raise RuntimeError('native LEAN_PATH is incomplete')
        firewall = before_screen.firewall_snapshot(lean_executable)
        connection = before_screen.connection_probe(lean_executable, lean_path)
        native_cache = load_cache_provenance(
            before_screen.CACHE_ROOT,
            before_screen.CACHE_RECEIPT,
            expected_mathlib_revision=REVISION,
            expected_lean_toolchain=LEAN_TOOLCHAIN,
            expected_lake_manifest_sha256=lake_manifest_sha256,
            module=source_module,
        )
        version_record = subprocess.run(
            [str(lean_executable), '--version'], cwd=before_screen.MATHLIB,
            env={**os.environ, 'LEAN_PATH': lean_path}, capture_output=True, timeout=30, check=False,
        )
        version_text = version_record.stdout.decode('utf-8', errors='replace').strip()
        if version_record.returncode != 0 or not LEAN_VERSION.search(version_text):
            raise RuntimeError(f'native Lean version mismatch: {version_text!r}')

        stage = 'BEFORE_ONLY_ELABORATION'
        env = os.environ.copy()
        env['LEAN_PATH'] = lean_path
        tick = time.monotonic()
        try:
            result = subprocess.run(
                [str(lean_executable), str(source_path)], cwd=before_screen.MATHLIB,
                env=env, capture_output=True, timeout=300, check=False,
            )
            exit_code, timed_out = result.returncode, False
            stdout, stderr = result.stdout, result.stderr
        except subprocess.TimeoutExpired as exc:
            exit_code, timed_out = None, True
            stdout, stderr = exc.stdout or b'', exc.stderr or b''
        elapsed_ms = round((time.monotonic() - tick) * 1000, 3)
        classified = before_screen.classify_before_only_result(
            exit_code=exit_code, timed_out=timed_out, stdout=stdout, stderr=stderr,
            qualified_before_name=source_detail['qualified_before_name'],
        )
    except Exception as exc:
        failure = f'{type(exc).__name__}: {exc}'
        classified = {
            'status': 'PRESCREEN_SETUP_BLOCKED_NO_CONTAINER_REPLAY',
            'classification': 'INFRASTRUCTURE_OR_SOURCE_CONTEXT_UNRESOLVED',
            'qualified_before_name': source_detail.get('qualified_before_name') if source_detail else None,
            'observed_axiom_declarations': [], 'error_diagnostics': [failure],
            'sorryAx_observed': False, 'container_replay_authorized': False,
            'candidate_closed': False, 'candidate_attempt_consumed': False,
            'infrastructure_strike_consumed': False,
        }
    stdout_sha = write_new(stdout_path, stdout)
    stderr_sha = write_new(stderr_path, stderr)
    receipt = {
        'schema_version': 'mathcase-m3-candidate-native-before-prescreen-v1',
        'recorded_at_utc': now(),
        'status': classified['status'],
        'classification': classified['classification'],
        'candidate_root': Path(candidate_root).resolve(strict=True).relative_to(ROOT.resolve(strict=True)).as_posix(),
        'pair_id': draft.get('pair_id'), 'queue_rank': rank,
        'candidate_before_proof_sha256': draft.get('candidate_before_proof_sha256'),
        'candidate_source_path': draft.get('source_path'),
        'candidate_source_sha256': draft.get('source_sha256'),
        'source_module_derived_from_candidate_path': source_module,
        'source_path_binding_sha256': sha(str(draft.get('source_path', '')).encode('utf-8')),
        'before_only_source_path': source_path.relative_to(ROOT).as_posix() if source_path.is_file() else None,
        'before_only_source_sha256': source_sha,
        'before_source_detail': source_detail,
        'native_lean_path': native.get('lean_executable') if 'native' in locals() else None,
        'native_lean_sha256': lean_sha if 'lean_sha' in locals() else None,
        'native_lean_version': version_text if 'version_text' in locals() else None,
        'native_cache_provenance': native_cache,
        'firewall_snapshot': firewall,
        'firewall_connection_probe': connection,
        'contention_snapshot': contention_ref,
        'owner_contention_override_in_force': draft.get('owner_contention_override_in_force'),
        'argv': [native['lean_executable'], str(source_path)] if 'native' in locals() and source_path.is_file() else None,
        'started_at_utc': started, 'finished_at_utc': now(),
        'elapsed_ms': elapsed_ms, 'exit_code': exit_code, 'timed_out': timed_out,
        'stdout_path': stdout_path.relative_to(ROOT).as_posix(), 'stdout_sha256': stdout_sha,
        'stderr_path': stderr_path.relative_to(ROOT).as_posix(), 'stderr_sha256': stderr_sha,
        **classified,
        'failure_detail': failure,
        'container_replays_started': 0,
        'accepted_pairs_added': 0,
    }
    write_json_new(receipt_path, receipt)
    return receipt_path, receipt, sha(receipt_path.read_bytes())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--candidate-root',required=True)
    parser.add_argument('--cache-root',required=True)
    parser.add_argument('--cache-run-receipt',required=True)
    parser.add_argument('--cache-volume')
    parser.add_argument('--volume-verify-receipt')
    parser.add_argument('--volume-verify-sha256')
    parser.add_argument('--volume-prep-receipt')
    parser.add_argument('--volume-prep-sha256')
    args=parser.parse_args()
    candidate=Path(args.candidate_root).resolve(strict=True)
    draft=json.loads((candidate/'source-statement-provenance-draft.json').read_text(encoding='utf-8'))
    rank=int(draft['queue_rank'])
    replay_template=candidate/'direct-probe/replay.lean'
    out=candidate/'direct-probe'
    replay=out/'replay-derived.lean'
    receipt_path=out/'run-receipt.json'
    if receipt_path.exists(): raise SystemExit('refusing to overwrite an existing probe receipt')
    environment_path=out/'runner-environment-receipt.json'
    if environment_path.exists(): raise SystemExit('refusing to overwrite an existing runner environment receipt')
    lean_preflight_path=out/'lean-version-preflight-receipt.json'
    if lean_preflight_path.exists(): raise SystemExit('refusing to overwrite an existing Lean version preflight receipt')
    source=candidate/'source'/draft['source_path']
    rights=candidate/'evidence'/f"rights-review-{draft['source_id']}.json"
    source_bytes=source.read_bytes()
    source_text=source_bytes.decode('utf-8')
    if sha(source_bytes)!=draft['source_sha256'] or sha(rights.read_bytes())!=draft['rights_evidence_sha256']:
        raise SystemExit('candidate source or item-rights digest does not match the queue record')
    docker=shutil.which('docker')
    if not docker: raise SystemExit('docker executable is not on PATH')
    mathlib=(ROOT/'data/local/raw/mathlib4').resolve()
    commit=subprocess.check_output(['git','-C',str(mathlib),'rev-parse','HEAD'],text=True).strip()
    dirty=subprocess.check_output(['git','-C',str(mathlib),'status','--porcelain=v1','--untracked-files=all'],text=True).strip()
    if commit!=REVISION or dirty: raise SystemExit(f'Mathlib checkout mismatch or dirty state: {commit} {dirty!r}')
    lake_manifest=mathlib/'lake-manifest.json'
    lake_manifest_sha256=sha(lake_manifest.read_bytes())
    template_bytes=replay_template.read_bytes()
    replay_text, import_binding = rewrite_replay_imports(
        draft,
        template_bytes.decode('utf-8'),
        source_file_text=source_text if isinstance(draft.get('source_statement'), str) else None,
    )
    source_context_binding={
        'status':'PASS_SOURCE_CONTEXT_DERIVED' if import_binding.source_statement_sha256 else 'SOURCE_STATEMENT_NOT_AVAILABLE',
        'source_path':draft['source_path'],
        'source_sha256':sha(source_bytes),
        'source_statement_sha256':import_binding.source_statement_sha256,
        'source_declaration_line':import_binding.source_declaration_line,
        'active_open_commands':list(import_binding.source_open_commands),
        'context_markers':{
            'begin':'-- MATHCASE_DERIVED_SOURCE_OPEN_CONTEXT_BEGIN',
            'end':'-- MATHCASE_DERIVED_SOURCE_OPEN_CONTEXT_END',
        },
    }
    before_prescreen_path, before_prescreen, before_prescreen_sha = run_native_before_prescreen(
        draft, candidate, rank, replay_text, import_binding.source_module,
        lake_manifest_sha256, out,
    )
    if not before_prescreen_allows_container(before_prescreen):
        print(json.dumps({
            'status': before_prescreen['status'],
            'rank': rank,
            'pair_id': draft.get('pair_id'),
            'candidate_closed': False,
            'candidate_attempt_consumed': False,
            'infrastructure_strike_consumed': False,
            'container_replays_started': 0,
            'before_prescreen_receipt_path': str(before_prescreen_path),
            'before_prescreen_receipt_sha256': before_prescreen_sha,
        }, indent=2))
        return 1
    replay_text, marker_instrumentation = instrument_replay_source(replay_text)
    replay_bytes=replay_text.encode('utf-8')
    cache_root=Path(args.cache_root).resolve(strict=True)
    cache_provenance=load_cache_provenance(
        cache_root,
        Path(args.cache_run_receipt),
        expected_mathlib_revision=commit,
        expected_lean_toolchain=LEAN_TOOLCHAIN,
        expected_lake_manifest_sha256=lake_manifest_sha256,
        module=import_binding.source_module,
    )
    if import_binding.source_module!=cache_provenance['module_olean']['module']:
        raise SystemExit('candidate import module does not match the verified cache module')
    volume_provenance=None
    if args.cache_volume:
        required=(args.volume_verify_receipt,args.volume_verify_sha256,args.volume_prep_receipt,args.volume_prep_sha256)
        if any(value is None for value in required): raise SystemExit('cache volume mode requires both verified volume receipts and their SHA-256 values')
        volume_provenance=validate_cache_volume_receipts(
            volume_name=args.cache_volume,
            expected_inventory_sha256=cache_provenance['inventory_sha256'],
            cache_inventory_path=Path(cache_provenance['inventory_path']),
            verify_receipt_path=Path(args.volume_verify_receipt),
            verify_receipt_sha256=args.volume_verify_sha256,
            prep_receipt_path=Path(args.volume_prep_receipt),
            prep_receipt_sha256=args.volume_prep_sha256,
        )
    elif any((args.volume_verify_receipt,args.volume_verify_sha256,args.volume_prep_receipt,args.volume_prep_sha256)):
        raise SystemExit('cache volume evidence was supplied without a cache volume')
    image_probe=capture([docker,'image','inspect',IMAGE,'--format','{{.Id}}'])
    if image_probe['exit_code']!=0 or image_probe['stdout'].decode().strip()!=IMAGE: raise SystemExit('pinned image inspect mismatch')
    lean_version_probe=probe_lean_version(docker)
    lean_version_receipt={
        'schema_version':'mathcase-m3-lean-version-preflight-v2',
        'recorded_at_utc':now(),'runner_script_sha256':sha(Path(__file__).read_bytes()),
        'image_id':IMAGE,'expected_lean_toolchain':LEAN_TOOLCHAIN,
        'network_mode':'none','command_argv':[docker,'run','--rm','--pull=never','--network=none','--entrypoint=lean',IMAGE,'--version'],
        **lean_version_probe,
        'candidate_attempt_consumed':False,'infrastructure_strike_consumed':False,
    }
    write_json_new(lean_preflight_path,lean_version_receipt)
    lean_preflight_sha256=sha(lean_preflight_path.read_bytes())
    lean_version_text=lean_version_probe['stdout_text']
    if lean_version_probe['status']!='PASS':
        raise SystemExit(f'pinned image Lean version preflight {lean_version_probe["status"]}: {lean_version_text!r} after {lean_version_probe["elapsed_ms"]} ms')
    lean_version_attempt=lean_version_probe['attempts'][-1]
    version=capture([docker,'version','--format','{{.Server.Version}}'])
    if version['exit_code']!=0: raise SystemExit('Docker daemon version check failed')
    write_json_new(environment_path, {
        'schema_version':'mathcase-python-runner-environment-v1',
        'recorded_at_utc':now(),
        'python_executable':sys.executable,
        'python_version':sys.version,
        'python_implementation':sys.implementation.name,
        'sys_prefix':sys.prefix,
        'sys_base_prefix':sys.base_prefix,
        'argv':sys.argv,
        'runner_script_sha256':sha(Path(__file__).read_bytes()),
        'working_directory':str(Path.cwd()),
        'run_purpose':f'M3 rank {rank} direct pinned Lean probe',
        'lean_toolchain':LEAN_TOOLCHAIN,
        'lean_version_preflight_receipt_path':'direct-probe/lean-version-preflight-receipt.json',
        'lean_version_preflight_receipt_sha256':lean_preflight_sha256,
        'lean_version_preflight_summary':{key:lean_version_probe[key] for key in ('status','budget_seconds','elapsed_ms','attempt_count')},
        'cache_provenance':cache_provenance,
        'cache_volume_provenance':volume_provenance,
        'before_side_prescreen_receipt_path':before_prescreen_path.relative_to(candidate).as_posix(),
        'before_side_prescreen_receipt_sha256':before_prescreen_sha,
        'before_side_prescreen_status':before_prescreen['status'],
        'source_context_binding':source_context_binding,
        'phase_marker_instrumentation':marker_instrumentation,
    })
    write_new(replay, replay_bytes)
    replay_hash=sha(replay_bytes)
    container=f'mathcase-m3-rank{rank:04d}-direct-{replay_hash[:8]}'
    marker_dir=out/'phase-markers'
    marker_dir.mkdir()
    pre=capture([docker,'inspect',container])
    if pre['exit_code']==0 or pre['timed_out']: raise SystemExit(f'refusing occupied or unresolved container name {container}')
    argv=[docker,'run','--rm','--pull=never','--name',container,'--network=none','--read-only','--user=65532:65532','--cap-drop=ALL','--security-opt=no-new-privileges:true','--cpus=2','--memory=4g','--pids-limit=128','--tmpfs','/tmp:rw,noexec,nosuid,nodev,size=128m,mode=1777','--env=HOME=/tmp','--env=TMPDIR=/tmp','--env=TMP=/tmp','--env','LEAN_PATH='+cache_lean_path(),'--mount',f'type=bind,source={mathlib},target=/mathlib,readonly']
    if volume_provenance:
        argv.extend(cache_volume_mount_args(args.cache_volume))
    else:
        argv.extend(cache_mount_args(cache_root))
    argv.extend(['--mount',f'type=bind,source={marker_dir},target=/markers','--mount',f'type=bind,source={replay},target=/workspace/replay.lean,readonly','--workdir=/mathlib','--entrypoint=lean',IMAGE,'/workspace/replay.lean'])
    run=capture_probe(argv,marker_dir,container,timeout=300)
    cleanup=[]
    if run['timeout_stop']: cleanup.append(run['timeout_stop'])
    post=capture([docker,'inspect',container],timeout=15)
    absent=absent_record(post,container)
    if not absent:
        cleanup.append(capture([docker,'stop','--timeout','5',container],timeout=15))
        cleanup.append(capture([docker,'rm','--force',container],timeout=15))
        post=capture([docker,'inspect',container],timeout=15); absent=absent_record(post,container)
    stdout=run['stdout']; stderr=run['stderr']
    write_new(out/'stdout.bin',stdout); write_new(out/'stderr.bin',stderr)
    text=stdout.decode('utf-8',errors='replace'); observed=parse_axiom_observations(text)
    expected=set(PRINT.findall(replay_bytes.decode('utf-8')))
    marker_evidence={}
    for name in ('imports_loaded','proofs_begin','proofs_end'):
        marker_path=marker_dir/name
        marker_evidence[name]={'path':marker_path.relative_to(candidate).as_posix(),'observed_ms_from_launch':run['marker_times_ms'].get(name),'present':marker_path.is_file(),'sha256':sha(marker_path.read_bytes()) if marker_path.is_file() else None,'content':marker_path.read_text(encoding='utf-8',errors='replace') if marker_path.is_file() else None}
    marker_integrity=all(marker_evidence[name]['present'] for name in marker_evidence)
    status='EXECUTED_PASS' if run['exit_code']==0 and not run['timed_out'] and absent and set(observed)==expected and marker_integrity else 'EXECUTED_FAIL_OR_INCOMPLETE'
    record={
        'schema_version':'mathcase-m3-direct-candidate-probe-v4',
        'recorded_at_utc':now(), 'rank':rank, 'pair_id':draft['pair_id'], 'queue_identity':draft['queue_identity'],
        'source_id':draft['source_id'], 'source_path':draft['source_path'], 'source_revision':draft['source_revision'],
        'source_sha256':draft['source_sha256'], 'rights_evidence_id':draft['rights_evidence_id'],
        'rights_evidence_sha256':draft['rights_evidence_sha256'], 'catalog_snapshot_file_sha256':draft['catalog_snapshot_file_sha256'],
        'replay_template_source_path':'direct-probe/replay.lean', 'replay_template_source_sha256':sha(template_bytes),
        'replay_source_path':'direct-probe/replay-derived.lean', 'replay_source_sha256':replay_hash,
        'source_module_import':import_binding.source_module, 'template_imports_discarded':list(import_binding.discarded_template_imports),
        'emitted_imports':list(import_binding.emitted_imports), 'cache_provenance':cache_provenance,
        'source_context_binding':source_context_binding,
        'before_side_prescreen_receipt_path':before_prescreen_path.relative_to(candidate).as_posix(),
        'before_side_prescreen_receipt_sha256':before_prescreen_sha,
        'before_side_prescreen_status':before_prescreen['status'],
        'cache_backend':'docker-volume-read-only' if volume_provenance else 'host-bind-read-only',
        'cache_volume_provenance':volume_provenance,
        'phase_marker_instrumentation':marker_instrumentation,
        'phase_marker_evidence':marker_evidence, 'phase_markers_complete':marker_integrity,
        'load_proof_split_ms':phase_split(run['marker_times_ms'],run['elapsed_ms']),
        'lean_toolchain':LEAN_TOOLCHAIN,
        'lean_version_probe':{'exit_code':lean_version_attempt['exit_code'],'stdout':lean_version_text,'stdout_sha256':lean_version_attempt['stdout_sha256']},
        'lean_version_preflight_receipt_path':'direct-probe/lean-version-preflight-receipt.json',
        'lean_version_preflight_receipt_sha256':lean_preflight_sha256,
        'lean_version_preflight_summary':{key:lean_version_probe[key] for key in ('status','budget_seconds','elapsed_ms','attempt_count')},
        'docker_executable':docker,'docker_server_version':version['stdout'].decode().strip(),'image_id':IMAGE,
        'image_probe_exit_code':image_probe['exit_code'],'image_probe_stdout_sha256':sha(image_probe['stdout']),
        'mathlib_checkout_clean':True,'container_name':container,'command_argv':argv,
        'started_at_utc':run['started_at_utc'],'finished_at_utc':run['finished_at_utc'],
        'elapsed_milliseconds':run['elapsed_ms'],'exit_code':run['exit_code'],'timed_out':run['timed_out'],
        'stdout_path':'direct-probe/stdout.bin','stdout_sha256':sha(stdout),'stdout_bytes':len(stdout),
        'stderr_path':'direct-probe/stderr.bin','stderr_sha256':sha(stderr),'stderr_bytes':len(stderr),
        'expected_theorem_names':sorted(expected),'observed_theorem_axioms':observed,
        'final_inspect_exit_code':post['exit_code'],'final_inspect_stderr':post['stderr'].decode('utf-8',errors='replace'),
        'container_absent_after_run':absent,
        'cleanup_actions':[{'argv':x['argv'],'exit_code':x['exit_code'],'timed_out':x['timed_out']} for x in cleanup],
        'probe_outcome':status,
    }
    write_new(receipt_path,(json.dumps(record,indent=2,ensure_ascii=False)+'\n').encode('utf-8'))
    print(json.dumps({'status':status,'rank':rank,'exit_code':run['exit_code'],'timed_out':run['timed_out'],'elapsed_ms':run['elapsed_ms'],'container_absent':absent,'observed_axioms':observed,'stdout_sha256':sha(stdout),'receipt_path':str(receipt_path)},ensure_ascii=True,indent=2))
    if status!='EXECUTED_PASS':
        print('failure_stdout_unicode_escape='+text.encode('unicode_escape').decode('ascii'))
        print('failure_stderr_unicode_escape='+stderr.decode('utf-8',errors='replace').encode('unicode_escape').decode('ascii'))
        return 1
    return 0
if __name__=='__main__': raise SystemExit(main())
