#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cd "$root"
backend_port=${GEARBOX_BACKEND_PORT:-8000}
frontend_port=${GEARBOX_FRONTEND_PORT:-5173}
demo_port=${GEARBOX_DEMO_PORT:-9321}
backend_url="http://127.0.0.1:$backend_port"
frontend_url="http://127.0.0.1:$frontend_port"
python="$root/backend/.venv/bin/python"
bundle="$root/runs/audio_model/v2/gearbox_audio.joblib"
log_dir="$root/runs/local-site"
pids=()

cleanup() {
    for pid in "${pids[@]}"; do
        kill "$pid" 2>/dev/null || true
    done
    for pid in "${pids[@]}"; do
        wait "$pid" 2>/dev/null || true
    done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

fail() {
    printf 'DecodeLabs: %s\n' "$*" >&2
    exit 1
}

for tool in uv node npm curl; do
    command -v "$tool" >/dev/null || fail "Missing $tool. See README.md for prerequisites."
done
for port in "$backend_port" "$frontend_port" "$demo_port"; do
    [[ "$port" =~ ^[1-9][0-9]{0,4}$ && "$port" -le 65535 ]] || fail "Invalid port: $port."
done
[[ "$backend_port" != "$frontend_port" && "$demo_port" != "$frontend_port" && "$demo_port" != "$backend_port" ]] || fail "The backend, frontend and showcase need different ports."
[[ -r "$bundle" ]] || fail "Model V2 is missing at runs/audio_model/v2/gearbox_audio.joblib."
if [[ ! -r "$root/runs/gearbox/audio/gearbox_faulty.wav" && -r "$root/assets/pilot-audio/pilot-audio.tar.gz.part00" ]]; then
    cat "$root"/assets/pilot-audio/pilot-audio.tar.gz.part* | tar -xz -C "$root"
fi
mkdir -p "$log_dir"

if [[ ! -x "$python" ]]; then
    uv venv --python 3.12 backend/.venv
fi
if ! "$python" -B -c 'import uvicorn, fastapi, scipy, sklearn, httpx2, ai_edge_litert' >/dev/null 2>&1; then
    uv pip sync --python "$python" backend/requirements-lock.txt
fi

expected=$("$python" -B -c 'from hashlib import sha256; from pathlib import Path; import sys; print("v2:" + sha256(Path(sys.argv[1]).read_bytes()).hexdigest()[:12])' "$bundle")

http() {
    curl --noproxy '*' --silent --show-error --fail --max-time 2 "$@"
}
has_model() {
    http "$1/health" 2>/dev/null | "$python" -B -c '
import json
import sys
try:
    health = json.load(sys.stdin)
except ValueError:
    sys.exit(1)
sys.exit(health.get("model") != "boosted_phase" or health.get("model_version") != sys.argv[1])
' "$expected"
}
wait_for() {
    local url=$1 pid=$2 verifier=$3 log=$4
    for ((attempt=0; attempt<80; attempt++)); do
        "$verifier" "$url" && return 0
        kill -0 "$pid" 2>/dev/null || break
        sleep .25
    done
    tail -n 24 "$log" >&2 || true
    fail "Could not start $url. Details in $log."
}
serves_console() {
    http "$1/" 2>/dev/null | grep -Fq '<title>DecodeLabs | مراقبة ماكينة التروس</title>' && has_model "$1"
}

if has_model "$backend_url"; then
    [[ ! ${GEARBOX_DB+x} ]] || fail "Backend already running at $backend_url. Use a free GEARBOX_BACKEND_PORT with a custom GEARBOX_DB."
else
    if http "$backend_url/health" >/dev/null 2>&1; then
        fail "$backend_url is already serving a different backend or model. Set GEARBOX_BACKEND_PORT to a free port."
    fi
    sensor_map=$("$python" -B -m simulation.gearbox.showcase --sensor-map)
    OPENBLAS_NUM_THREADS=${OPENBLAS_NUM_THREADS:-2} OMP_NUM_THREADS=${OMP_NUM_THREADS:-2} \
        GEARBOX_MODEL="$bundle" GEARBOX_SENSOR_MAP="$sensor_map" \
        "$python" -B -m uvicorn backend.main:app --host 127.0.0.1 --port "$backend_port" \
        >"$log_dir/backend-$backend_port.log" 2>&1 &
    pids+=("$!")
    wait_for "$backend_url" "$!" has_model "$log_dir/backend-$backend_port.log"
fi

OPENBLAS_NUM_THREADS=${OPENBLAS_NUM_THREADS:-2} "$python" -B -m backend.seed_demo \
    --url "$backend_url" --fault-showcase >"$log_dir/showcase-$backend_port.json"

if ! serves_console "$frontend_url"; then
    if http "$frontend_url/" >/dev/null 2>&1; then
        fail "$frontend_url is already serving a different app or API. Set GEARBOX_FRONTEND_PORT to a free port."
    fi
    if [[ ! -x "$root/frontend/node_modules/.bin/vite" ]]; then
        npm --prefix "$root/frontend" ci
    fi
    VITE_LOCAL_PREVIEW=1 VITE_LOCAL_PREVIEW_URL="http://127.0.0.1:$demo_port/" npm --prefix "$root/frontend" run build
    (
        cd "$root/frontend"
        GEARBOX_API_URL="$backend_url" exec node node_modules/vite/bin/vite.js preview \
            --host 127.0.0.1 --port "$frontend_port" --strictPort --bypass-lock
    ) >"$log_dir/frontend-$frontend_port.log" 2>&1 &
    pids+=("$!")
    wait_for "$frontend_url" "$!" serves_console "$log_dir/frontend-$frontend_port.log"
fi

if ! http "http://127.0.0.1:$demo_port/" >/dev/null 2>&1; then
    if [[ ! -x "$root/front-deploy/node_modules/.bin/vite" ]]; then
        npm --prefix "$root/front-deploy" ci
    fi
    npm --prefix "$root/front-deploy" run build
    (cd "$root/front-deploy" && exec node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port "$demo_port" --strictPort) >"$log_dir/showcase-$demo_port.log" 2>&1 &
    pids+=("$!")
    wait_for "http://127.0.0.1:$demo_port/" "$!" http "$log_dir/showcase-$demo_port.log"
fi
printf '\nStandalone showcase: http://127.0.0.1:%s/\n' "$demo_port"

printf '\nDecodeLabs dashboard: %s/\nAPI docs: %s/docs\n' "$frontend_url" "$backend_url"
printf 'Model V2 is active. All six demonstration machines are ready.\n'
if (( ${#pids[@]} )); then
    printf 'Keep this terminal open. Press Ctrl+C to stop the services started here.\n'
    wait -n "${pids[@]}"
else
    printf 'The existing local services are ready.\n'
fi
