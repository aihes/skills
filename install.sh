#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_ROOT="$SCRIPT_DIR/skills"
TARGET_DIR="${HOME}/.agents/skills"
ONLY_SKILL=""
DRY_RUN=0

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Symlink skills from ./skills/* into a local agent skills directory.

Options:
  --target <dir>    Destination directory (default: ~/.agents/skills)
  --skill <name>    Install only the named skill directory
  --dry-run         Print actions without creating symlinks
  -h, --help        Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      TARGET_DIR="$2"
      shift 2
      ;;
    --skill)
      ONLY_SKILL="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [[ ! -d "$SKILLS_ROOT" ]]; then
  echo "Skills directory not found: $SKILLS_ROOT" >&2
  exit 1
fi

if [[ "$DRY_RUN" -eq 0 ]]; then
  mkdir -p "$TARGET_DIR"
fi

count=0
for skill_dir in "$SKILLS_ROOT"/*; do
  [[ -d "$skill_dir" ]] || continue
  skill_name="$(basename "$skill_dir")"
  if [[ -n "$ONLY_SKILL" && "$skill_name" != "$ONLY_SKILL" ]]; then
    continue
  fi
  if [[ ! -f "$skill_dir/SKILL.md" ]]; then
    echo "Skipping $skill_name (missing SKILL.md)"
    continue
  fi

  dest="$TARGET_DIR/$skill_name"
  if [[ -e "$dest" && ! -L "$dest" ]]; then
    echo "Skipping $skill_name: $dest already exists and is not a symlink. Remove or back it up first." >&2
    continue
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "[dry-run] ln -sfn \"$skill_dir\" \"$dest\""
  else
    ln -sfn "$skill_dir" "$dest"
    echo "Installed $skill_name -> $dest"
  fi
  count=$((count + 1))
done

if [[ "$count" -eq 0 ]]; then
  echo "No matching skills installed." >&2
  exit 1
fi
