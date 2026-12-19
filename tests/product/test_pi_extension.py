"""Check that the isolated Pi candidate supplies the portable ordinary-task duties."""

from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import build_pi_extension as builder


class PiExtensionTests(unittest.TestCase):
    def test_handoff_describes_only_the_verified_attachment(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "trial copy.mjs"
            cmd = [sys.executable, "-B", builder.__file__, "--output", str(file)]
            receipt = json.loads(subprocess.check_output(cmd))
            self.assertEqual(receipt["file"], file.name)
            self.assertEqual(receipt["sha256"], sha256(file.read_bytes()).hexdigest())
            text = file.read_text(encoding="utf-8")
            for rule in ("user-only Skills", "user delegation", "both Pi and the author", "/skill:name"):
                self.assertIn(rule, text)
            self.assertNotIn(tmp, receipt["recipient"])
            self.assertIn("your local agent", receipt["recipient"])
            self.assertNotIn("pi -e", receipt["recipient"])
            file.write_bytes(b"keep")
            retry = subprocess.run(cmd, capture_output=True)
            self.assertNotEqual(retry.returncode, 0)
            self.assertEqual((retry.stdout, file.read_bytes()), (b"", b"keep"))

            second = file.with_name("second.mjs")
            reader, writer = os.pipe()
            os.close(reader)
            with os.fdopen(writer, "wb") as closed:
                result = subprocess.run([*cmd[:-1], str(second)], stdout=closed, stderr=subprocess.PIPE)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"Created and verified", result.stderr)
            self.assertEqual(sha256(second.read_bytes()).hexdigest(), receipt["sha256"])

    def test_changed_output_fails_readback(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "trial.mjs"
            with patch.object(builder, "write_new_projection", lambda p, data: p.write_bytes(data + b"!")):
                with self.assertRaisesRegex(ValueError, "contents changed"):
                    builder.build(file)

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
                function recover(patch={}, tools=[], flag="once", again=false) {
                  const events = {};
                  register({registerFlag(){}, getFlag:()=>flag, getActiveTools:()=>tools,
                    on(name, fn) {events[name] = fn; return () => delete events[name]}});
                  const user = {role:"user",content:patch.input ?? [{type:"text",text:"Answer once."}]};
                  const message = patch.message ?? {role:"assistant",stopReason:"stop",content:[]};
                  const ctx = {sessionManager:{getSessionFile:()=>undefined, getBranch:()=>[
                    ...(patch.prefix ?? []),
                    {type:"message",message:user}, ...(patch.history ?? []), {type:"message",message}]}};
                  if (patch.legacy) delete ctx.sessionManager.getBranch;
                  events.before_agent_start({systemPrompt:"", messageType:"user", images:patch.images},ctx);
                  if (patch.disabled) flag = "off";
                  if (patch.activated) tools = ["read"];
                  if (again) events.before_agent_start({systemPrompt:"", messageType:"user"},ctx);
                  const end = {outcome:"completed", entries:[], continue:false,
                    context:{llmMessages:[user,message],pendingMessages:[],canContinue:false}, ...patch};
                  const first = events.agent_before_settle?.(end,ctx);
                  if (events.agent_before_settle?.(end,ctx)) throw Error("repeated continuation");
                  return first;
                }
                const failure = {type:"message",id:"e",message:{role:"assistant",stopReason:"error",content:[]}};
                const remove = {type:"context_edit",targetId:"e",replacement:null};
                if (!recover({history:[failure,remove]})?.continue) throw Error("missed recovered empty reply");
                const image = {type:"image",mimeType:"image/png",data:"AA=="};
                const mixed = [{type:"text",text:"Describe this."},image];
                const resent = [];
                for (const history of [[],[failure,remove]]) {
                  if (!recover({history,images:[],input:"Answer once."})?.continue)
                    throw Error("missed text-only reply");
                  for (const [source, input] of Object.entries({
                    attached:{images:[image],input:mixed}, start:{images:[image]}, projected:{input:mixed}
                  })) {
                    if (recover({history,...input})) resent.push((history.length ? "recovered-" : "first-") + source);
                  }
                }
                if (resent.length) throw Error("retried image input: " + resent.join());
                const prefix = [{type:"session_info",name:"Proofread"}];
                if (!recover({prefix})?.continue || !recover({prefix,history:[failure,remove]})?.continue ||
                    recover({prefix:[{type:"custom_message"}]})) throw Error("wrong named session decision");
                const partial = {...failure,message:{...failure.message,content:[{type:"text",text:"draft"}]}};
                for (const history of [[partial,remove], [failure,{...remove,targetId:"other"}],
                    [failure,{...remove,replacement:{}}], [{type:"message",message:{role:"user"}}],
                    [{type:"message",message:{role:"toolResult"}}], [{type:"custom_message"}]]) {
                  if (recover({history})) throw Error("retried after ambiguous history");
                }
                if (recover({legacy:true}) || recover({disabled:true}) || recover({activated:true}) ||
                    recover({outcome:"error"}) || recover({entries:[{}]}) ||
                    recover({message:{role:"assistant",stopReason:"stop"}}) ||
                    recover({message:{role:"assistant",stopReason:"stop",content:[{type:"toolCall"}]}}))
                  throw Error("retried without evidence or authority");
                const silent = {message:{role:"assistant",stopReason:"stop",content:[{type:"thinking"}]}};
                const reply = text => recover({message:{role:"assistant",stopReason:"stop",content:[{type:"text",text}]}});
                if (!reply("\\u034f\\u3164\\ufe0f\\u{e0100}")?.continue || reply("❤\\ufe0f"))
                  throw Error("wrong variation selector decision");
                if (!recover()?.continue || !recover(silent)?.continue || recover({},["write"]) ||
                    recover({},[],"once",true) || [true,false,"false"].some(v=>recover({},[],v)) ||
                    recover({context:{pendingMessages:[{}]}}) ||
                    recover({outcome:"aborted"}) || recover({history:[failure]}) || recover({continue:true}) ||
                    recover({message:{role:"assistant",stopReason:"stop",content:[{type:"text",text:"ok"}]}}))
                  throw Error("wrong empty reply decision");
                const base = "Host instructions.";
                const full = before({systemPrompt: base}).systemPrompt;
                const options = {sections: {neighbor: "Keep"}};
                const result = before({systemPrompt: base, systemPromptOptions: options});
                if (result || options.forceSystemPrompt !== undefined || options.sections.neighbor !== "Keep" ||
                    options.sections.yiyuan_accord !== full.slice(base.length + 2)) throw Error("lost Pi sections");
                const fixed = {sections: {neighbor: "Keep"}, forceSystemPrompt: base};
                const forced = before({systemPrompt: base, systemPromptOptions: fixed});
                if (forced.systemPrompt !== full || fixed.sections.neighbor !== "Keep" ||
                    fixed.sections.yiyuan_accord !== options.sections.yiyuan_accord) throw Error("lost forced section");
                const {readFileSync} = await import("node:fs");
                const [preloaded, previous] = JSON.parse(readFileSync(0, "utf8"));
                const duty = options.sections.yiyuan_accord;
                const quote = "~~~markdown\\n" + duty.split("\\n")[0] + "\\n" +
                    duty.slice(duty.indexOf("## Coordinate in the active Pi session")) + "\\n~~~";
                for (const text of [quote, duty]) {
                  const log = [], ext = load(), opts = {sections: {neighbor: text}};
                  const ctx = {hasUI: true, ui: {notify: msg => log.push(msg)},
                    getSystemPrompt: () => text + "\\n\\n" + opts.sections.yiyuan_accord};
                  const start = () => ext.before_agent_start({systemPrompt: text, systemPromptOptions: opts}, ctx);
                  if (start() || opts.sections.yiyuan_accord !== duty || opts.sections.neighbor !== text)
                    throw Error("quotation suppressed Accord");
                  ext.agent_start({}, ctx);
                  if (log.length) throw Error("quotation mistaken for a second extension");
                  start();
                  ctx.getSystemPrompt = () => duty + "\\n\\n" + duty;
                  ext.agent_start({}, ctx);
                  if (log.length) throw Error("later quotation mistaken for an extension");
                  for (const [state, alert] of [["missing", "missing"], ["missing"], ["overlap", "overlap"],
                                                ["ok"], ["overlap", "overlap"], ["missing", "missing"]]) {
                    const slot = state === "overlap" ? previous : duty;
                    opts.sections.yiyuan_accord = slot;
                    ctx.getSystemPrompt = () => state === "missing" ? "Only sibling text." : slot;
                    if (start() || opts.sections.neighbor !== text || opts.sections.yiyuan_accord !== slot)
                      throw Error("changed neighboring guidance");
                    if (ext.agent_start({}, ctx)) throw Error("replaced peer prompt");
                    if ((alert && !log.shift()?.includes(alert)) || log.length) throw Error("wrong alert on " + state);
                  }
                }
                const translations = ["Chinese source", "[Chinese source](meta-guidance.zh-CN.md)"];
                const legacy = translations.map(link => full.replace("Canonical English guidance. Chinese translation.",
                                               "English translation of the " + link + "."));
                for (const text of [full + "\\n", legacy[0] + "\\nKeep host guidance."]) {
                  const log = [], opts = {sections:{}, forceSystemPrompt:text};
                  if (load().before_agent_start({systemPrompt:text,systemPromptOptions:opts},
                      {hasUI:true,ui:{notify:msg=>log.push(msg)}}) || log.length !== Number(text.endsWith("Keep host guidance.")))
                    throw Error("suffix hid an earlier extension");
                }
                for (const keep of [true, false]) {
                  const ext = load(), opts = {sections:{}}, log = [];
                  const show = () => keep ? "<yiyuan_accord>\\n" + duty + "\\n</yiyuan_accord>" : quote + duty;
                  const ctx = {hasUI:true,ui:{notify:msg=>log.push(msg)},getSystemPrompt:show};
                  ext.before_agent_start({systemPrompt: keep ? duty : base, systemPromptOptions:opts}, ctx);
                  if (!keep) delete opts.sections.yiyuan_accord;
                  opts.forceSystemPrompt = show();
                  ext.agent_start({},ctx);
                  if (log.length !== Number(!keep)) throw Error("fixed prompt lost provenance");
                }
                for (const older of [...legacy, previous]) {
                  // Legacy translations can append a whole copy. A newer peer
                  // checks the section even when only one duty has changed.
                  for (const first of older === previous ? [true] : [true, false]) {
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
                const alerts = [];
                const blocked = load().before_agent_start({systemPrompt: previous, systemPromptOptions: fixed},
                    {hasUI: true, ui: {notify: (_, level) => alerts.push(level)}});
                if (blocked || alerts.join() !== "warning") throw Error("overwrote earlier section");
                console.log(JSON.stringify([full, before({systemPrompt: full}) ?? null,
                    preloaded.map(text => before({systemPrompt: base + "\\n\\n" + text}).systemPrompt)]));
            """
            preloaded = [text.replace("\n", eol) for text in (foundation, inline) for eol in ("\n", "\r\n")]
            previous = wanted.replace(duties["scope"], "Earlier task guidance.")
            run = subprocess.run(["node", "--input-type=module", "-e", script, output.as_uri()],
                                 input=json.dumps([preloaded, previous]), text=True, encoding="utf-8",
                                 capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stderr)
            full, repeat, partials = json.loads(run.stdout)
            self.assertEqual(full, "Host instructions.\n\n" + wanted)
            self.assertIsNone(repeat)
            self.assertEqual(partials, [full.replace(inline, text) for text in preloaded])
            self.assertNotIn("(meta-guidance.zh-CN.md)", full)
            with self.assertRaises(FileExistsError):
                builder.build(output)
