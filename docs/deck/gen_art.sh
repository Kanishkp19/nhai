#!/usr/bin/env bash
# Generate the deck's illustrations with Google Antigravity (`agy`) and copy them into docs/deck/img.
# Antigravity cannot write outside its own folder in headless mode, so each image is copied from its brain dir.
# Usage: bash docs/deck/gen_art.sh   (needs the image quota to be available)
set -u
cd "$(dirname "$0")/../.."
BRAIN="$HOME/.gemini/antigravity-cli/brain"
OUT=docs/deck/img
LOG=$(mktemp -d)
ST='Flat vector illustration in the friendly style of Canva stock art: rounded shapes, simple characters with minimal faces, soft light tints. Palette strictly: off-white background (#F9FAFB), charcoal (#111827) for outlines and dark shapes, royal blue (#2563EB) and sage green (#6B8F71) as the main colours, with pale tints of those two. No gradients, no photo realism, no clip-art clutter.'
NO='Do not run any shell commands and do not edit files; just generate the image with your image tool and reply with the absolute path where it was saved.'

gen() { # name prompt
  agy -p "$2 $ST $NO" --add-dir "$PWD" --mode accept-edits --print-timeout 4m > "$LOG/$1.out" 2>&1 &
}
gen problem "Generate a 4:3 illustration with no text: a person looking up wide-eyed at a towering, leaning stack of report binders and loose papers taller than they are, a coffee cup and a clock showing it is late."
gen loop    "Generate a 4:3 illustration with no text: a person stamping a large green tick on a rule card, with a curved arrow looping from the stamped card back to a fresh stack of documents."
gen grow    "Generate a 4:3 illustration with no text: a small seedling growing out of a neat stack of paper cards, a gentle sun, tiny sage green hills."
gen road    "Generate a 16:9 illustration with no text: a winding road toward a sunrise with three milestone signs: a document icon, a map pin, a shield with a tick."
gen close   "Generate a 4:3 illustration with no text: a person giving a relaxed thumbs-up next to a laptop showing a green tick and a checklist, a small plant on the desk."
wait
for n in problem loop grow road close; do
  p=$(grep -o "$BRAIN/[^ )\`]*\.jpg" "$LOG/$n.out" | tail -1)
  if [ -n "$p" ] && [ -f "$p" ]; then cp "$p" "$OUT/$n.jpg" && echo "ok   $n"; else echo "FAIL $n (see $LOG/$n.out)"; fi
done
