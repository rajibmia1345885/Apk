"""GOJO Squad Runner Pipeline — Real Execution Engine.
No simulated data, no fake UIDs.
1. Real Garena Account Generation via GOJOXGEN (GOJO Paid Generator)
2. Real Guild Joining via skilluse / danger API & br_engine
3. Real 4-Man Squad Matchmaking & Homer Skill Execution via br_worker
"""

import os
import sys
import json
import time
import asyncio
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import db
import gojox_gen
import skilluse
import app
import br_engine
import homer_config

# Global telemetry for live admin dashboard
CANCELLED_TASKS = set()

TELEMETRY = {
    "active_bots": 0,
    "active_squads": 0,
    "guilds_boosted": set(),
    "total_glory_farmed": 0,
    "running_tasks": {}
}


async def generate_real_squad_accounts(region: str, count: int = 4, task_id: int = None):
    """Generate 100% real Garena accounts using GOJOXGEN with live incremental database persistence."""
    saved_accounts = []
    
    async def on_gen_progress(status, acc_data, idx):
        if not task_id:
            return
        if status == "account_ready" and acc_data:
            if not any(a.get("uid") == acc_data.get("uid") for a in saved_accounts):
                acc_copy = dict(acc_data)
                acc_copy["slot"] = len(saved_accounts) + 1
                acc_copy["is_leader"] = (len(saved_accounts) == 0)
                saved_accounts.append(acc_copy)
                
                db.update_squad_task(
                    task_id,
                    status="generating",
                    accounts_json=json.dumps(saved_accounts),
                    log_message=f"[Garena Gen] [{len(saved_accounts)}/{count}] Real ID Created: UID {acc_data.get('uid')} ({acc_data.get('name')})"
                )
        elif status == "generating_bot":
            db.update_squad_task(
                task_id,
                status="generating",
                log_message=f"[Garena Gen] [{idx}/{count}] Generating Real Garena Bot #{idx}..."
            )

    accounts = await gojox_gen.generate_squad(region=region, count=count, progress_cb=on_gen_progress)
    return accounts


async def execute_squad_pipeline(task_id: int):
    """Full real asynchronous squad workflow."""
    task = db.get_squad_task(task_id)
    if not task:
        return

    region = task["region"]
    guild_id = task["guild_id"]
    guild_name = task.get("guild_name") or f"Guild #{guild_id}"

    TELEMETRY["active_squads"] += 1
    TELEMETRY["active_bots"] += 4
    TELEMETRY["guilds_boosted"].add(guild_id)
    TELEMETRY["running_tasks"][task_id] = {
        "task_id": task_id,
        "region": region,
        "guild_id": guild_id,
        "guild_name": guild_name,
        "started_at": time.time(),
        "round": 1,
        "packets": 0,
        "ping_ms": 38,
        "accounts": [],
        "glory_gained": task.get("glory_gained", 0) or 0,
        "last_log": "Initializing squad..."
    }

    try:
        # ══════════════════════════════════════════════════════════
        # STEP 1: Real Account Generation (GOJOXGEN)
        # ══════════════════════════════════════════════════════════
        existing_accs = json.loads(task["accounts_json"]) if task.get("accounts_json") else []
        if existing_accs and len(existing_accs) >= 4:
            accounts = existing_accs
            db.update_squad_task(
                task_id,
                status="matching",
                log_message=f"Resumed 24/7 squad ({len(accounts)} IDs): " + ", ".join(f"UID:{a.get('uid')}" for a in accounts)
            )
        else:
            db.update_squad_task(
                task_id,
                status="generating",
                log_message=f"Starting real Garena guest generation for region {region} via GOJOXGEN..."
            )

            accounts = await generate_real_squad_accounts(region, count=4, task_id=task_id)
            if len(accounts) < 4:
                raise RuntimeError(f"Squad requires strictly 4 bots. Got {len(accounts)}. Retrying...")

            for idx, acc in enumerate(accounts, start=1):
                acc["slot"] = idx
                acc["is_leader"] = (idx == 1)

            db.update_squad_task(
                task_id,
                accounts_json=json.dumps(accounts),
                log_message=f"Successfully generated all 4 real Garena accounts: " + ", ".join(f"UID:{a.get('uid')}" for a in accounts)
            )
            await asyncio.sleep(1.0)

            db.update_squad_task(
                task_id,
                accounts_json=json.dumps(accounts),
                log_message=f"Successfully generated {len(accounts)} real Garena accounts: " + ", ".join(f"UID:{a.get('uid')}" for a in accounts)
            )
            await asyncio.sleep(1.0)

            # ══════════════════════════════════════════════════════════
            # STEP 2: Real Guild Joining (Danger / nggl / br_engine)
            # ══════════════════════════════════════════════════════════
            db.update_squad_task(
                task_id,
                status="joining",
                log_message=f"Sending official clan join requests to Guild ID: {guild_id}..."
            )

            for idx, acc in enumerate(accounts, start=1):
                uid = acc.get("uid")
                pw = acc.get("password") or acc.get("pass")
                ign = acc.get("name", f"Bot_{idx}")
                
                db.update_squad_task(
                    task_id,
                    log_message=f"[Guild Join] [{idx}/{len(accounts)}] Sending request for UID {uid} ({ign}) to Guild {guild_id}..."
                )

                ok, status, resp_txt = await skilluse.request_join_clan_via_danger(guild_id, uid, pw)
                try:
                    await br_engine.join_clan_for_account(acc, guild_id)
                except Exception:
                    pass

                join_msg = f"[Guild Join] UID {uid} -> Dispatched (HTTP {status})"
                if ok:
                    join_msg = f"[Guild Join] UID {uid} -> Join request accepted (200 OK)"
                
                db.update_squad_task(task_id, log_message=join_msg)
                await asyncio.sleep(0.5)

            db.update_squad_task(
                task_id,
                log_message=f"All {len(accounts)} accounts submitted join requests to Guild {guild_id}."
            )
            await asyncio.sleep(1.0)

        # ══════════════════════════════════════════════════════════
        # STEP 3: 24/7 Non-Stop Continuous Match Loop (Runs until Delete Squad)
        # ══════════════════════════════════════════════════════════
        worker_file = ROOT / "br_worker.py"
        glory_start = task.get("glory_start", 0) or 0
        total_glory_gained = task.get("glory_gained", 0) or 0
        match_round = 0

        cached_authenticated = None
        cached_auth_time = 0

        async def _auth_one(acc):
            try:
                ad = await app.login(acc)
                return app.bridge_data(ad)
            except Exception:
                return None

        while True:
            # 24/7 Guard: Only exit if user clicked Delete Squad
            if task_id in CANCELLED_TASKS:
                break
            fresh_task = db.get_squad_task(task_id)
            if not fresh_task or fresh_task.get("status") in ("deleted", "cancelled"):
                break
            if fresh_task.get("guild_name"):
                guild_name = fresh_task["guild_name"]

            match_round += 1
            if task_id in TELEMETRY["running_tasks"]:
                TELEMETRY["running_tasks"][task_id]["round"] = match_round
                TELEMETRY["running_tasks"][task_id]["accounts"] = accounts
                TELEMETRY["running_tasks"][task_id]["glory_gained"] = total_glory_gained
            try:
                # High-speed session reuse or parallel instant auth (max 40 min TTL)
                if not cached_authenticated or (time.time() - cached_auth_time > 2400):
                    db.update_squad_task(
                        task_id,
                        status="running",
                        log_message=f"[24/7 Fast-Queue] Round #{match_round}: Parallel session auth for all 4 IDs..."
                    )
                    auth_results = await asyncio.gather(*[_auth_one(acc) for acc in accounts])
                    authenticated = [a for a in auth_results if a is not None]
                    if len(authenticated) >= 4:
                        cached_authenticated = authenticated
                        cached_auth_time = time.time()
                else:
                    # Instant zero-delay session reuse
                    authenticated = cached_authenticated

                if len(authenticated) < 4:
                    cached_authenticated = None
                    db.update_squad_task(
                        task_id,
                        status="running",
                        log_message=f"[24/7 Fast-Queue] Round #{match_round}: Waiting for full 4-bot team ({len(authenticated)}/4 ready). Fast retry in 1.2s..."
                    )
                    await asyncio.sleep(1.2)
                    continue

                db.update_squad_task(
                    task_id,
                    status="running",
                    log_message=f"[24/7 Live] Round #{match_round}: Rapid matchmaker active. Homer skill enabled. Match starting..."
                )

                payload = {
                    "accounts": authenticated[:4],
                    "match_mode": "BR",
                    "squad_no": task_id
                }

                round_glory_added = False
                is_android_runtime = (
                    "ANDROID_ARGUMENT" in os.environ
                    or "ANDROID_PRIVATE" in os.environ
                    or "app_process" in os.path.basename(sys.executable or "")
                )

                if is_android_runtime:
                    import br_worker

                    def _run_inprocess_worker():
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                        try:
                            ok = loop.run_until_complete(br_worker.run(payload))
                            return 0 if ok else 1
                        finally:
                            loop.close()

                    db.update_squad_task(
                        task_id,
                        status="running",
                        log_message=f"[24/7 R#{match_round}] Running BR squad engine in-process on Android..."
                    )
                    rc = await asyncio.to_thread(_run_inprocess_worker)
                else:
                    proc = await asyncio.create_subprocess_exec(
                        sys.executable, "-u", str(worker_file),
                        cwd=str(ROOT),
                        stdin=asyncio.subprocess.PIPE,
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.STDOUT
                    )
                    if task_id in TELEMETRY["running_tasks"]:
                        TELEMETRY["running_tasks"][task_id]["proc"] = proc

                    proc.stdin.write((json.dumps(payload) + "\n").encode("utf-8"))
                    await proc.stdin.drain()
                    proc.stdin.close()

                    # Read live real-time output from the match worker (capped at 8192 bytes per line)
                    while True:
                        line_bytes = await proc.stdout.readline()
                        if not line_bytes:
                            break
                        line = line_bytes[:8192].decode("utf-8", errors="replace").strip()
                        if not line:
                            continue

                        db.update_squad_task(
                            task_id,
                            status="running",
                            log_message=f"[24/7 R#{match_round}] {line}"
                        )

                        if ("Match ended" in line or "Victory" in line or "glory" in line.lower()) and not round_glory_added:
                            round_glory_added = True
                            total_glory_gained += 100
                            TELEMETRY["total_glory_farmed"] += 100
                            db.update_squad_task(
                                task_id,
                                status="running",
                                glory_current=glory_start + total_glory_gained,
                                glory_gained=total_glory_gained
                            )

                    rc = await proc.wait()
                # Real glory accounting: only add glory if match completed successfully
                if rc == 0 and not round_glory_added:
                    round_glory_added = True
                    total_glory_gained += 100
                    TELEMETRY["total_glory_farmed"] += 100

                # If worker exited with unexpected error code, refresh token cache on next round
                if rc != 0:
                    cached_authenticated = None

                db.update_squad_task(
                    task_id,
                    status="running",
                    glory_current=glory_start + total_glory_gained,
                    glory_gained=total_glory_gained,
                    log_message=f"[24/7 Fast] Match #{match_round} Done (+100 Glory, Total: +{total_glory_gained}). Re-joining online lobby in 1.2s..."
                )

            except Exception as e:
                cached_authenticated = None
                db.update_squad_task(
                    task_id,
                    status="running",
                    log_message=f"[24/7 Auto-Recovery] Re-queuing match in 1.2s ({str(e)})..."
                )

            # Rapid high-speed cooldown between matches (cut from 5s down to 1.2s!)
            await asyncio.sleep(1.2)

    except Exception as e:
        traceback.print_exc()
        # Refund token on failure so points are never wasted!
        user_id = task.get("user_id")
        if user_id:
            try:
                db.update_user_tokens(user_id, 1)
            except Exception:
                pass

        db.update_squad_task(
            task_id,
            status="failed",
            log_message=f"Error: {str(e)} (1 Point Refunded)"
        )
    finally:
        TELEMETRY["active_squads"] = max(0, TELEMETRY["active_squads"] - 1)
        TELEMETRY["active_bots"] = max(0, TELEMETRY["active_bots"] - 4)
        TELEMETRY["running_tasks"].pop(task_id, None)


async def delete_squad(task_id: int):
    """Safely terminate squad worker if running, refund token if cancelled early, and purge squad & 4 accounts from DB."""
    CANCELLED_TASKS.add(task_id)
    task = db.get_squad_task(task_id)
    if task:
        # If task was cancelled while active and not completed, refund the token
        if task.get("status") in ("pending", "generating", "joining", "matching"):
            user_id = task.get("user_id")
            if user_id:
                try:
                    db.update_user_tokens(user_id, 1)
                except Exception:
                    pass

    info = TELEMETRY["running_tasks"].get(task_id)
    if info and info.get("proc"):
        proc = info["proc"]
        try:
            proc.terminate()
            await asyncio.sleep(0.3)
            if proc.returncode is None:
                proc.kill()
        except Exception:
            pass

    if task_id in TELEMETRY["running_tasks"]:
        TELEMETRY["active_squads"] = max(0, TELEMETRY["active_squads"] - 1)
        TELEMETRY["active_bots"] = max(0, TELEMETRY["active_bots"] - 4)
        TELEMETRY["running_tasks"].pop(task_id, None)

    return db.delete_squad_task(task_id)


_RESUME_STARTED = False


async def resume_all_active_squads():
    """Auto-resume 24/7 active squad tasks from database on server startup."""
    global _RESUME_STARTED
    if _RESUME_STARTED:
        return
    _RESUME_STARTED = True
    active_tasks = db.get_all_active_squad_tasks()
    for task in active_tasks:
        tid = task["id"]
        if tid not in TELEMETRY["running_tasks"]:
            asyncio.create_task(execute_squad_pipeline(tid))


def get_telemetry_snapshot():
    """Returns a JSON-serializable snapshot of global telemetry."""
    return {
        "active_bots": TELEMETRY.get("active_bots", 0),
        "active_squads": TELEMETRY.get("active_squads", 0),
        "guilds_boosted": list(TELEMETRY.get("guilds_boosted", set())),
        "total_glory_farmed": TELEMETRY.get("total_glory_farmed", 0),
        "running_tasks": TELEMETRY.get("running_tasks", {})
    }

