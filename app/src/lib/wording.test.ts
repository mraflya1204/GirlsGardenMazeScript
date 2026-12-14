// The TypeScript wording against rami/wording.py on the same lines (wording.fixture.json is the
// Python side's output). Run: npm test
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { entry, explainStop, floorOf, natural, voice } from "./wording.ts";

const fixture: { raw: string; time: string; kind: string; text: string; muted: string; natural: string; stop: string[] | null }[] =
  JSON.parse(readFileSync(new URL("./wording.fixture.json", import.meta.url), "utf8"));

// Lines the new window words differently on purpose (the dividers and stop lines read as
// sentences, and the run line formats the Ore with a thousands separator).
const REWORDED = new Set(["divider", "run", "stopped", "error"]);

test("kinds, times and muted tails match the Python wording", () => {
  for (const f of fixture) {
    const e = entry(f.raw);
    assert.equal(e.kind, f.kind, f.raw);
    assert.equal(e.time, f.time, f.raw);
    if (!REWORDED.has(f.kind)) {
      assert.equal(e.text, f.text, f.raw);
      assert.equal(e.muted, f.muted, f.raw);
    }
  }
});

test("natural() matches and leaves no em dash", () => {
  for (const f of fixture) {
    const msg = entry(f.raw).msg;
    assert.equal(natural(msg), f.natural, f.raw);
    assert.ok(!natural(msg).includes("—"), f.raw);
  }
});

test("stop reasons: asked or a problem, as in Python", () => {
  for (const f of fixture.filter((x) => x.stop)) {
    const [kind] = explainStop(entry(f.raw).msg.slice(9));
    assert.equal(kind, f.stop![0], f.raw);
  }
});

test("nothing RAMI says has an em dash", () => {
  for (const f of fixture) {
    const line = voice(entry(f.raw));
    if (line) assert.ok(!line.text.includes("—"), f.raw);
  }
});

test("route lines become floors; retries don't count twice", () => {
  assert.equal(floorOf("click Explore at (1687, 945) (pressed (1683, 940))"), "battle");
  assert.equal(floorOf("[dry-run] would click Explore at (1687, 945)"), "battle");
  assert.equal(floorOf("click Explore at (1687, 945) (pressed (1683, 940), try 2)"), null);
  assert.equal(floorOf("event node selected"), "event");
  assert.equal(floorOf("risky battle node selected"), "risky");
  assert.equal(floorOf("battle battle node selected"), "battle");
  assert.equal(floorOf("keeping highlighted node (risky)"), "risky");
  assert.equal(floorOf("keeping highlighted node (other)"), "other");
  assert.equal(floorOf("screen: select_route"), null);
});

test("run results and dividers read as sentences", () => {
  assert.equal(entry("02:26:19  === run 1 finished — Tatsumiya Ore final total: 1394 ===").text,
    "Run 1 finished · 1,394 Tatsumiya Ore");
  assert.equal(voice(entry("02:26:19  === run 2 finished — Tatsumiya Ore final total: 1394 ===")).text,
    "Run 2 clear! +1,394 Ore. Way better than you'd do♡");
  assert.equal(voice(entry("02:26:20  STOPPED: stop requested (Stop button or stop.sh)")).text,
    "Ehh, done already? Fine~ You owe me♡");
  assert.equal(voice(entry("02:26:21  STOPPED: unrecognised screen — screenshot: unknown/x.png")).text,
    "What even is this screen? You fix it~");
  assert.equal(voice(entry("02:26:21  STOPPED: unrecognised screen — screenshot: unknown/x.png"))!.tip,
    "I didn't recognise this screen. Close any pop-up or go back to a Maze Dive screen, then press Start. A screenshot was saved.");
});
