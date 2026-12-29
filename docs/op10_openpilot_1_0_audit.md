# op10 vs openpilot 1.0 — capability audit, repo map, implementation plan

Audit date 2026-12-26. Sources: local repos + git history, device runtime snapshot, commaai blog/GitHub, sunnypilot docs.
Read this before touching control policy, modeld, or opendbc safety on the op10 branches.

## 1. Repo map (who is who)

| path | branch | role |
|---|---|---|
| `~/CustomAPP/kommuai-op10` | `op10_pre_release_2` | dev tree, full history (18452 commits), submodules (`opendbc_repo` pinned `cd9e7e1b5` on `kommuai/opendbc`) |
| `~/CustomAPP/kommuai-rel` | `op10_pre_release_2_release` | **what the KA2 device runs**; git worktree of `kommuai/.git`; 14 commits, squashed root `998e7920b "bukapilot v1.0"`, submodules **flattened as plain files**, built artifacts + `prebuilt` committed |
| `~/CustomAPP/kommuai` (this cwd) | `pre_release_2` | the old KA2 10.x tree, do not confuse with op10 |

Remotes (same in both op10 repos): `commaai` = commaai/openpilot, `origin` = bizzkoot/bukapilot, `upstream` = kommuai/bukapilot.

Upstream reference points (verified locally):
- `5df3948e3` "release: openpilot 1.0" (2026-12-15) = **merge-base with commaai/master** → the real 1.0 baseline.
- Tag `v1.0` locally points at `8773a6b3f` "update release" (2026-12-13), 4 commits **before** `5df3948e3` — do not use the tag as the diff base.
- `upstream/bumpbump` = `e21eb4576` (2026-12-23) "panda points to kommuai", 225 commits past 5df3948e3; README calls it "openpilot 1.0.1". It is an ancestor of dev HEAD; **our own work = 42 commits on top of bumpbump**, 267 commits past 5df3948e3.
- `commaai/master` @ `104c687d8`; upstream `RELEASES.md` already has a `1.0.1 … New Impala driving model` placeholder.

Layout gotchas:
- openpilot code is nested: `<repo>/openpilot/...(selfdrive|system|cereal|common)`; `launch_chffrplus.sh` does `cd openpilot/system/manager`.
- `prebuilt` marker is tracked only on the release branch → dev has no marker values, release does. `launch_chffrplus.sh:148-150` builds only when `prebuilt` is missing.
- Root `selfdrive/nav/`, `system/hardware/ka2/`, `system/sidecamerad.py` are **stale duplicates** of `openpilot/selfdrive/nav/` etc. Real imports resolve to `openpilot.*`. `system/hardware/ka2/agnos.py` survives as a legacy fallback in `launch_chffrplus.sh:101`.
- `kommuai-op10` lacks the acados prebuilt `*.so` / `c_generated_code` present in `kommuai-rel`; do controls experiments on `kommuai-rel` or copy those artifacts.
- `opendbc_repo/` upstream pin `66b40028` is not in the local object DB → the fork's opendbc delta **cannot be diffed offline**; the flattened release-branch copy is the source of truth.

Version markers: `version.h` = `1.0-release` (rel) / `1.0` (dev); `AGNOS_VERSION` = `13` on `/KA2` else `20.8` (fork release branch stays on `12.0.1`); `git describe` in rel is fatal (no reachable tag); `RELEASES.md` still tops out at "Version 10.1.2" — inconsistent with `1.0-release`.

## 2. Capability matrix vs openpilot 1.0

### We have (equal or ahead)

| 1.0 item | Our op10 | Evidence |
|---|---|---|
| One e2e model: steering + gas + brakes | **Yes** — single 2580-float supercombo with `action` head | `openpilot/selfdrive/modeld/modeld.py:125-158`, `constants.py:31-73`, `models/driving_rknn_metadata.json` |
| Scarab-class on-device model | **Yes** — `driving_supercombo.rknn.gz` (61.7 MB, `ds_v2_opt3fa.rknn`, 114.7 MB raw) on RKNN NPU, ~30 ms NPU / 36-42 ms total; `driving_tinygrad.pkl` fallback; upstream `64dce15d2 "Scarab Model (model rename)"` is in dev history | `modeld.py:514-527`, `ka2_driving.c/.py`; device log: `using RKNN driving backend (driving_supercombo.rknn.gz)`, `models loaded in 1.2-1.9s` |
| Separate lat/long controllers (stock 1.0) | **Yes**, unchanged split; planner = `min(mpc, cruise, e2e accel)` | `controlsd.py:100-131`, `lib/longitudinal_planner.py:148-156` |
| "Initial max speed" (`InitialCruiseSpeedKph`) | **Yes** + DNGA fix so the emulated PCM uses it (device value: 60) | `car/card.py:169,200`, `opendbc/car/dnga/carstate.py:33-35,127-130` |
| Set speed as maximum | **Yes** — `min()` over candidates; OSM limit caps planner ceiling | `nav/nav_longitudinal.py:34-48` |
| 3D plan + `hidden_state` + meta disengage probs | **Yes** (`PLAN_WIDTH=15`, `Meta.GAS_PRESS/BRAKE_PRESS`) | `constants.py:53-73`, `fill_model_msg.py:139-140` |

### We do not have (gaps)

| 1.0 item | Status |
|---|---|
| **MADS / steering alive while braking** | Present in this branch (`MadsEnabled` in the `ka2_lat_tune` store, default `"0"`, DNGA only): vendored `openpilot/sunnypilot/mads`, `selfdriveStateSP`/`onroadEventsSP` cereal slots, `selfdrived` brake-override and `controlsd` lateral gating. Unverified on a physical bench. |
| **Auto-set cruise target speed** | Not an upstream 1.0 feature (only "Initial max speed" #39081). Our OSM limit caps the planner silently; `CS.vCruise` and the cluster HUD keep the driver's number; no UI element at all. |
| **Springbok / chestnut large model** | Not present, not applicable to RK3588. No `springbok`/`scarab` strings anywhere in our code. |
| **Autospeed-always-on (ExperimentalMode)** | `ExperimentalMode` is dead code (param key only, zero hits in `controls/`/`selfdrived/`); e2e accel is unconditionally a planner candidate. Device still has `ExperimentalMode=1` set — the toggle is **inert**. |
| **Stop-light detection** | No model stop head. `shouldStop = v_ego<0.3 and a_target<0.1` heuristic (`lib/drive_helpers.py:16-17`). Fork stop stops = OSM stop-sign (`nav/stop_sign_control.py`) + heuristic. Upstream blog claims red-light stops while upstream `LIMITATIONS.md` says stop lights "are not detected" — unresolved upstream contradiction. |
| **comma four UI / driver-cam preview** | Moot: `ui` disabled on KA2 (headless, companion app instead), `process_config.py`. |
| **Updater fixes #39722/#39704** | Not applicable — our `updated.py` is forked (skip fetch when up-to-date, duplicate-finalized removal, auto-rollback on swap without install, no `git gc`). |

### Two findings that matter more than the feature gaps

1. **Lateral semantics are intentionally forked**: curvature comes from the `plan` (`c58966b83`, `modeld.py:141-149`), not `action[0,0]` — we do not use the 1.0 lateral policy output.
2. **Safety layer is the weakest link**: `opendbc_repo/opendbc/safety/modes/dnga.h` calls `enter_controls()` on **every** RX packet (`:48`), has **no** `steer_torque_cmd_checks` on `STEERING_LKAS` (464), records but never uses gas/brake for TX rejection, no accel/brake rate limits, and sets `.ignore_checksum/.ignore_counter/.ignore_quality_flag = true` for all RX checks (`:293-299`). Contrast `toyota.h` which has all of these.

Dead weight still committed: `driving_vision.rknn` (75.7 MB) + `driving_policy.rknn` (15.7 MB) + `runners/driving_rknn.*` (nothing imports them), stale root duplicates, `docs/development/modeld_rknn.md` describes the old split path.

## 3. Fork-unique attributes (what only we have)

| Area | Files |
|---|---|
| KA2 platform (RK3588, AGNOS 12.0.1, headless) | `openpilot/common/hardware/ka2/**` (hardware.h, pins, agnos.py/json, status_led, onboarding), `launch_chffrplus.sh`, `process_config.py` (KA2 gating: sidecamerad on, navd/mapsd off, ui off, appbridged/navigationd/indicatord on) |
| RKNN NPU modeld | `modeld/{ka2_driving.c,ka2_driving.py,ka2_dm.c,ka2_dm.py,ka2_cl.c}`, `models/driving_supercombo.rknn.gz`, `driving_rknn_metadata.json`, env knobs `USE_RKNN`, `USE_RKNN_DM`, `RKNN_DRIVING_MODEL`, `RKNN_DRIVING_CORE_MASK='3'`, `RKNN_DM_CORE_MASK` |
| BLE companion bridge | `openpilot/selfdrive/appbridged/**` (~6.2k lines, `CHANNEL_VISUALISATION 0x01`, `CHANNEL_SETTINGS 0x02`, fail-closed BLE auth, parked update mode) |
| OSM Malaysia nav + speed limits | `openpilot/selfdrive/nav/{navigationd,route_engine,osm_speed,curve_lookahead,stop_sign_control,nav_longitudinal,nav_desire,destination_store}.py`, index `/data/ka2_osm_my.bin` (8.2 MB on device), builder `tools/osm/build_ka2_osm_index.py` |
| Fork controls additions | `curve_speed.py` (CurveSpeedController), `standstill_alerts.py` (green-light / lead-departing chimes), `alc_helper.py` (ALC gate), latcontrol tuning + `DrivePathOffset`, `ldw.py` threshold 0.1→0.01, `LatLongitudinalPlanSource.stopSign` |
| Toggle store (avoids C++ params rebuild) | `openpilot/common/ka2_lat_tune.py` → `/data/params/ka2_lat_tune.json`; `BOOL_KEYS = GreenLightAlert, LeadDepartingAlert, SharpCurveAlert, SpeedLimitControllerEnabled, StopSignStopsEnabled, MadsEnabled`; `OFFSET_RANGE_KPH=(-15,15)` |
| Vehicle ports | `opendbc/car/{dnga,perodua_qve,proton,chery,geely,mg,kommu_no_output}`, `safety/modes/{dnga,proton,chery,perodua_qve}.h`; `PERODUA_ALZA` (Alza+Veloz, wheelbase 2.750, steerRatio 17.0, DNGAFlags.SNG, `openpilotLongitudinalControl=True`, PID torque lateral) |
| Cereal schema additions | `log.capnp`: `stopSign`, `blinkerSteerRequired@107`, `greenLightAlert@108`, `leadDepartingAlert@109`, `sharpCurveAlert@110`, `npuUsagePercent@53`, side-cam fields, `ka2@8` device, `kedua@11` panda. **Schema change ⇒ delete `prebuilt` + rebuild** |
| OTA hardening | `updated.py` (no `git gc`, cached copytree with cleanup, `remove_stale_finalized()`, `rolled_back_commit()`), `launch_chffrplus.sh:57-72` 120 s rollback |
| RK3588 camera/encode | `system/camerad/{camera/rk.*,isp/*,sensor/ox03c10*}`, `loggerd/encoder/mpp_encoder*`, `sidecamerad/mpp_decoder*` |

## 4. Sibling repos — what to borrow

- **sunnypilot** (`sunnypilot/sunnypilot`, branch `staging-mici`/`dev`; user-docs on GitHub). MADS = 5-state machine **Disabled / Enabled / Paused / Soft Disabling / Overriding** (same shape as our stock `selfdrived/state.py` Active/Overriding/Soft-Disabling/User-Disable). Settings: `Main Cruise Allowed`, `Unified Engagement Mode`, `Steering Mode on Brake` (0 Remain Active / 1 Pause / 2 Disengage), `Steering Mode on Disengage`. Platform limits: cars without full bus access force `Disengage` on brake. Their 1.0 sync landed in dev/staging first.
- **Starpilot** (fork of FrogPilot): "Always On Lateral" (AOL) with the same idea under another name; steering with cruise off, plus learned curve speed / adaptive speed limit. Useful as second implementation reference for the engagement state machine; not as a merge source.
- **commaai master**: only upstream truth. Target only when we intentionally sync past 5df3948e3.

## 5. Implementation plan (ordered)

Rule: `docs/` + `prebuilt`: Python-only edits need `sudo systemctl restart kommu`; anything in `cereal/*.capnp`, `opendbc_repo/opendbc/safety/*`, C/Cython needs `rm prebuilt` + on-device `system/manager/build.py`. Release branch is squashed by `tools/release/build_release_ka2.sh`, so every change lands in dev first, then release.

### Step 0 — safety hardening (blocks MADS) · `opendbc_repo/opendbc/safety/modes/dnga.h`

**Status 2026-12-26: partially done** (device tree `kommuai-rel` @ `21df61f19`; dev submodule `opendbc_repo` @ `2e2954e8`).

Done:
1. **RX integrity**: toyota checksum hooks added (`dnga_get_checksum`/`dnga_compute_checksum`); checksum enforced on all five rx checks; 3-bit rolling counter enforced on `ACC_BRAKE` (byte 6 bits 2..4, max_counter 7).
2. **Driver-override gating**: removed the unconditional `enter_controls()` on every RX packet and the `enter_controls()` in `dnga_init()`. `controls_allowed` now tracks the pedals: brake or gas pressed → exit; pedals released → enter. `generic_rx_checks()` still exits on brake press while moving.
3. **ACC_BRAKE TX**: no brake actuation unless engaged && `controls_allowed` && gas released — requires `BRAKE_REQ == 0` and neutral `MAGNITUDE` (raw 200); pump pulses stay allowed (they occur on real disengage frames).

Verified against stored KA2 routes (`2026-12-25--21-39-16--1`, `2026-12-25--11-57-42--5`): 24 465 RX-checked frames, **0 checksum failures, 0 counter breaks**; 3 954 of our TX frames replayed against the new rules, **0 would-be rejections**. Unit tests `opendbc.safety.tests.test_dnga` (17), `test_defaults`, `test_globals` pass on macOS; manual run of the full safety suite has 6 pre-existing BYD failures, unchanged with the dnga.h change stashed.

**Finding that changes the original plan**: DNGA has **no car-side engagement signal** in the monitored CAN frames. On stored routes the camera `ACC_CMD_HUD`/`LKAS_HUD` content is unchanged while openpilot is engaged (engagement is emulated with PCM button presses), and no bus-0 message changes at the engage/disengage transitions. `controls_allowed` therefore cannot be derived from stock ACC engagement; it is derived from driver override only.

Still open (deferred, needs bench verification of byte layouts and limits):
- steering torque check on `STEERING_LKAS` (464). Decode is known (`raw11 = (d[0] << 3) | (d[1] >> 5)`, sign-extend 11 bits; verified against the packer for all 2047 values), but **no plain per-frame rate limit works**: `carcontroller` ramps `STEER_CMD` per 100 Hz tick (`DngaSteerDeltaUp` 3..6) while only sending every other tick, and the send cadence jitters, so real route 2 frames show up to +13 per frame; a 6/30 per-frame limit would have dropped 397 legitimate frames. A panda rate limit has to be time-based (like `rt_torque_rate_limit_check`) and tuned on the bench. Stock-LDW pass-through also sends `steer_req` while openpilot is not enabled (4 frames in route 2 `2026-12-25--11-57-42--5`), so steering cannot be gated on `controls_allowed` either.
- accel/brake rate-of-change limits and engage-edge rules on `ACC_CMD_HUD`/`ACC_BRAKE`.
- remaining semantic checks listed in the `TODO` comments in `dnga.h`.

**Deployment note**: `dnga.h` runs on the panda MCU. Deploying it needs a panda firmware rebuild + flash (`rm prebuilt` then `openpilot/system/manager/build.py` on the device, panda artifacts are committed prebuilt on the release branch); the device currently still runs the old safety firmware (`ca6b5c9e1`), so nothing changes until the next flash — do not drive between the firmware change and a stationary bench check.

### Step 1 — MADS: lateral stays alive on brake · prerequisites: Step 0

**Status 2026-12-26: implemented (lateral override flavor), default OFF** — `kommuai-rel` @ `5eb113878`, dev @ `7f13da352`.

- Toggle: `MadsEnabled` in the `ka2_lat_tune` JSON store (`BOOL_KEYS`, per-key default `"0"`), also accepted from the companion app `saveConfig` allow-list in `appbridged.py`. No params-registry or C++ rebuild.
- Behavior when enabled: a brake press emits the new `EventName.brakePressedOverride @111` (`cereal/log.capnp`, `events.py` → `ET.OVERRIDE_LONGITUDINAL`, empty alert) instead of `pedalPressed` (`USER_DISABLE`). State machine goes `enabled` → `overriding`: `selfdriveState.active` stays true so `CC.latActive` stays true, the `overrideLongitudinal` onroad event makes `CC.longActive` false (`longcontrol` → `off` → accel 0 → neutral `ACC_BRAKE`, which the new panda safety now requires while braking), and on release the state returns to `enabled` (lateral + longitudinal resume).
- Verified on device: `EventName.brakePressedOverride` in `EVENTS` with `overrideLongitudinal`, state machine `2 → 4 → 2` for enable → brake → release and `→ 0` for stock `pedalPressed`; `py_compile` clean; `test_ka2_lat_tune` 4/4; `kommu` active, no tracebacks.
- **Not verified / open**: no physical bench test with the toggle on (engage → brake → steering must stay, release must resume longitudinal — also check the car's PCM accepts the resumed ACC after a brake press); the companion app has no row for `MadsEnabled` yet (write `"MadsEnabled": "1"` to `/data/params/ka2_lat_tune.json` to test); this is sunnypilot's "Remain Active" flavor, not the independent-engagement MADS (lateral without ACC) and not the "Pause" flavor (no new pause state).
- Files: `openpilot/common/ka2_lat_tune.py`, `openpilot/selfdrive/selfdrived/{selfdrived.py,events.py}`, `openpilot/selfdrive/appbridged/appbridged.py`, `openpilot/cereal/log.capnp`, `openpilot/common/tests/test_ka2_lat_tune.py`.


### Step 2 — auto-set cruise + HUD · controls/nav + companion app
- Two options, pick one before coding:
  - **(a) Divide by ceiling only (no behavior change):** keep `nav_speed_limit_ceiling`; publish `{speedLimitKph, appliedCapKph, active}` into `/data/params/ka2_lat_tune.json`-adjacent state (`common/ka2_osm_state.py`) and surface it in the companion app / chime. Cheapest, zero risk.
  - **(b) Real set speed write:** `VCruiseHelper` (`car/cruise.py:139`) + `dnga/carstate.py` `cruise_speed` + cluster/HUD so the driver sees the applied cap. Needed if the requirement "auto-set cruise target speed on activation" is literal.
- Files: `openpilot/selfdrive/nav/nav_longitudinal.py:34-48`, `openpilot/selfdrive/controls/lib/longitudinal_planner.py:60-63`, `openpilot/selfdrive/car/{cruise.py,card.py}`, `opendbc/car/dnga/carstate.py:33-35,127-130`, `nav/navigationd.py:1040-1051`, `appbridged.py` settings.
- Also decide what to do with the inert `ExperimentalMode=1` param and the stale `RELEASES.md` numbering.

### Step 3 — 1.0 model parity · modeld

**Status 2026-12-26: done (Python-only, no model rebuild)**

- Provenance recorded in `docs/development/modeld_ka2_rk_guide.md` §0: ONNX pointer `586696c9…` (69699274 B, upstream `64dce15d2` Scarab rename), `driving_supercombo.rknn.gz` sha256 `e075747c…c09a`, `driving_tinygrad.pkl` sha256 `99f96d46…e40c` with `model_checkpoint 22843c35-…/b387361f-…/1`, metadata `fdc58aa2…`, `dmonitoring_model.rknn` `e345cdde…`.
- `modeld.py`: `_sha256_file()` helper at module level; startup logs now `using RKNN driving backend (<file>) sha256=…` and `KA2 driving backend=<rknn|tinygrad|tinygrad_fallback> model=<file> sha256=…` — a stale model or a fallback to the slow Mali pkl is detectable in `/data/log`.
- Lateral curvature source: **decided to keep plan-derived** (`c58966b83`, `modeld.py:126-160`); switching to native `action[0,0]` needs bench A/B + route replay, still open.
- Hygiene: deleted dead split path from both trees — `models/driving_vision.rknn`, `models/driving_policy.rknn` (~95 MB in the release tree), `runners/driving_rknn.py`, `runners/driving_rknnmodel.{cc,h,pxd}`, `runners/driving_rknnmodel_pyx.pyx`, `docs/development/modeld_rknn.md`, and `'driving_rknnmodel'` from `modeld/SConscript`.
- Fallback observability: distinct `tinygrad_fallback` backend label + exception in swaglog (no new param; params_keys.h would need a C++ rebuild).


### Step 4 — stop-light / stop-sign behaviour · measure first

**Status 2026-12-26: measured from all stored routes — not enough engaged-stop data; no threshold change made**

- Added `tools/ka2_stop_analysis.py` (release `30a5906c8`, fix `342ad6dca`): replays stored rlogs and reports every standstill episode with `modelV2.action.desiredAcceleration` / `shouldStop`, `longitudinalPlan.longitudinalPlanSource` / `aTarget`, vCruise, gas/brake and engaged state.
- Result over the 8 stored routes (35 segments, incl. the 18-segment drive `2026-12-25--11-57-42`): 22 standstill episodes, **0 while engaged**; `shouldStop` flag seen in the 6 s before 4 of them; plan source at standstill `e2e` 18, `lead0` 3, `cruise` 2 (seg 2's `lead0`/seg 3's `cruise` in the 18-seg route came from unengaged slow-downs); **no `stopSign` source ever fired** (OSM stop nodes are sparse and only fire on an active route).
- Conclusion: `should_stop` thresholds cannot be tuned from this data; the stopSign candidate wiring stays as implemented and unexercised. Next drive should include engaged stops (and a route through OSM stop nodes) and be re-run through `tools/ka2_stop_analysis.py`.
- Do not add a new model head unless measurement shows e2e accel misses the stop events.


### Step 5 — low-risk hygiene (anytime)

**Status 2026-12-26: done**

- Deleted the stale root duplicates from both trees: `selfdrive/nav/` (9 older files; the live copy is `openpilot/selfdrive/nav/`), `system/hardware/ka2/` (agnos.py/json, pins, iwlist, esim, status_led, updater; live copy is `openpilot/common/hardware/ka2/`), `system/sidecamerad.py` (live copy `openpilot/system/sidecamerad.py`). The only remaining references to the legacy paths are the intentional pre-nested-layout strings in `openpilot/system/updated/updated.py:292` (fallback manifest path in the old tree) and `launch_chffrplus.sh:101` (AGNOS verify against `old_openpilot`).
- `RELEASES.md`: added a `Version 1.0 (2026-12-15)` section on top and noted that the 10.1.x entries are the earlier KA2 release line, matching `openpilot/common/version.h` (`1.0` / `1.0-release`).


## 6. Runtime snapshot (device, 2026-12-26)

```
/data: 8.2G 4.0G used, 3.8G free
prebuilt: present            UpdaterState: idle
swaglog: using RKNN driving backend (driving_supercombo.rknn.gz) / models loaded in 1.2s, 1.9s
params: ExperimentalMode=1 (inert), InitialCruiseSpeedKph=60, IsLdwEnabled=1, DisengageOnAccelerator=0, OpenpilotEnabledToggle=1
        SpeedLimitControllerEnabled=<unset>, StopSignStopsEnabled=<unset> (defaults from ka2_lat_tune.json)
ka2_lat_tune.json: present (CornerLookahead 0.10, DngaSteerDeltaUp 4, GreenLightAlert 1, LeadDepartingAlert 1, SharpCurveAlert 1)
OSM index: /data/ka2_osm_my.bin 8.2 MB
models dir: driving_supercombo.rknn.gz (64.7 MB), driving_tinygrad.pkl (78.4 MB), dmonitoring_model.rknn (9.4 MB),
            dead driving_vision.rknn (79.4 MB) + driving_policy.rknn (16.4 MB)
```

## 7. Open risks / unresolved

1. `dnga.h` (Step 0) — partially hardened (RX integrity + pedal override + neutral brake TX), but steering torque limits and accel rate limits are still missing, and `controls_allowed` cannot track a real engagement signal because none exists in the monitored CAN. **Still blocking on-road validation of MADS until bench tested.**
2. Model provenance of `driving_supercombo.rknn.gz` is unverified (name `ds_v2_opt3fa` is fork-built); tinygrad pkl `model_checkpoint 22843c35-…` matches 1.0 supercombo shape, not a pinned upstream artifact.
3. Upstream opendbc commit `66b40028` is missing locally → our opendbc delta vs commaai cannot be diffed without a fetch.
4. Which upstream is authoritative for future merges: `commaai 5df3948e3` vs `kommuai/bumpbump` (225 commits apart, both treated as ours today).
5. Toggle split: some bools live in `ka2_lat_tune.py` JSON, others in `params_keys.h` C++ params — a new feature must know which side it is on.
