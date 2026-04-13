#!/bin/bash
# Run OpenLane2 flow inside Docker
set -e
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DESIGN_DIR="openlane"
RUN_TAG="xsc_run"
IMAGE="ghcr.io/the-openroad-project/openlane:ff5509f65b17bfa4068d5336495ab1718987ff69"
PDK="${PDK_ROOT:-$HOME/.volare}"

echo "=== OpenLane2 for XSC Co-Processor ==="
echo "Project: $PROJECT_ROOT"
echo "Design: $DESIGN_DIR"
echo "Tag: $RUN_TAG"
echo "PDK: $PDK"

if [ ! -d "$PDK" ]; then
  echo "PDK path not found: $PDK"
  exit 1
fi

docker run --rm \
  -v "$PROJECT_ROOT:/work" \
  -v "$PDK:/pdks" \
  -e PDK_ROOT=/pdks \
  -e OPENLANE_ROOT=/openlane \
  -w /work \
  "$IMAGE" \
  /openlane/flow.tcl -design "$DESIGN_DIR" -tag "$RUN_TAG"
