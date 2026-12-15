set -eu
python3 - <<'PY'
from pathlib import Path
import json
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-free-decoders-20261215');H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');snapshot=json.loads((P/'snapshot.json').read_text());c=json.loads((H/'config.json').read_text());keys=['BLINK_ROUTE_SERIAL_FLOW','BLINK_ROUTE_SERIAL_ASSOCIATION','BLINK_ROUTE_FRAME_CACHE_MB','BLINK_ROUTE_VALIDATION_CACHE_MB','BLINK_ROUTE_VALIDATION_CACHE_AUDIT_DIR'];print(json.dumps(dict(private_flags={k:snapshot['flags'].get(k)for k in keys},production_config={k:c.get(k)for k in('route_serial_flow','route_serial_association','prepared_identity_scoring','validation_frame_cache_mb','validation_route_budget_seconds')},owned_pause=(H/'claims-paused').exists())))
PY
