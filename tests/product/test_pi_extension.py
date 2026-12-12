"""Check that the isolated Pi candidate supplies the portable ordinary-task duties."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import build_pi_extension as builder


class PiExtensionTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js is required to load a Pi extension")
    def test_native_event_preserves_existing_guidance_and_does_not_duplicate_it(self):
        source = (builder.ROOT / builder.ENTRY_SOURCE).read_bytes()
        _, duties = builder.compose_entry(source)
        foundation = (builder.ROOT / builder.FOUNDATION_SOURCE).read_text(encoding="utf-8").strip()
        inline = foundation.replace("[Chinese translation](meta-guidance.zh-CN.md)", "Chinese translation")
        self.assertIn("Canonical English guidance. Chinese translation.", inline)
        wanted = "\n\n".join([inline, *(duties[k] for k in ("scope", "action", "verification")),
                              builder.NATIVE_CAPABILITIES.strip()])
        with tempfile.TemporaryDirectory(prefix="accord-pi-test-") as tmp:
            output = Path(tmp) / "entry.mjs"
            entry = Path(tmp) / "coordination.md"
            marker = b"<!-- accord:host-entry -->\n"
            entry.write_bytes(source.replace(marker, marker + b"x" * 10000 + b"\n", 1))
            with patch.object(builder, "ENTRY_SOURCE", entry):
                builder.build(output)
            script = """
                const register = (await import(process.argv[1])).default;
                function load() {
                  const events = {};
                  register({on(name, fn) {events[name] = fn}});
                  return events;
                }
                const before = load().before_agent_start;
                const base = "Host instructions.";
                const full = before({systemPrompt: base}).systemPrompt;
                const options = {sections: {neighbor: "Keep"}};
                const result = before({systemPrompt: base, systemPromptOptions: options});
                if (result || options.forceSystemPrompt !== undefined || options.sections.neighbor !== "Keep" ||
                    options.sections.yiyuan_accord !== full.slice(base.length + 2)) throw Error("lost Pi sections");
                const forced = before({systemPrompt: base, systemPromptOptions: {...options, sections: {}, forceSystemPrompt: base}});
                if (forced.systemPrompt !== full) throw Error("lost forced prompt");
                for (const link of ["Chinese source", "[Chinese source](meta-guidance.zh-CN.md)"]) {
                  const older = full.replace("Canonical English guidance. Chinese translation.",
                                             "English translation of the " + link + ".");
                  for (const first of [true, false]) {
                    const alerts = [], ext = load();
                    const ctx = {hasUI: true, ui: {notify: (_, level) => alerts.push(level)},
                                 getSystemPrompt: () => first ? older : full + older};
                    for (let turn = 0; turn < 2; turn++) {
                      const out = ext.before_agent_start({systemPrompt: first ? older : base}, ctx);
                      if (first && out) throw Error("mixed guidance");
                      ext.agent_start({}, ctx);
                    }
                    if (alerts.join() !== "warning") throw Error("missing or noisy warning");
                  }
                }
                const {readFileSync} = await import("node:fs");
                const preloaded = JSON.parse(readFileSync(0, "utf8"));
                console.log(JSON.stringify([full, before({systemPrompt: full}) ?? null,
                    preloaded.map(text => before({systemPrompt: base + "\\n\\n" + text}).systemPrompt)]));
            """
            preloaded = [text.replace("\n", eol) for text in (foundation, inline) for eol in ("\n", "\r\n")]
            run = subprocess.run(["node", "--input-type=module", "-e", script, output.as_uri()],
                                 input=json.dumps(preloaded), text=True, encoding="utf-8",
                                 capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stderr)
            full, repeat, partials = json.loads(run.stdout)
            self.assertEqual(full, "Host instructions.\n\n" + wanted)
            self.assertIsNone(repeat)
            self.assertEqual(partials, [full.replace(inline, text) for text in preloaded])
            self.assertNotIn("(meta-guidance.zh-CN.md)", full)
            with self.assertRaises(FileExistsError):
                builder.build(output)
