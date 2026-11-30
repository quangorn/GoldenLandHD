// gl_load.js — load save slot 0 from inside the process (Frida).
//
// The engine registers a command executor: *(client.dll+0x1112f0)+0x94 is the
// executor object, vtable slot +0x10 takes (this, "command", 1). "game_load 0"
// loads slot 0 exactly like the Load menu does, so no mouse input is needed
// (the engine reads raw DirectInput and ignores synthetic clicks).
//
// Attach to a running GoldenLand.exe (spawn mode leaves the process paused and
// the REA wrapper cannot resume it), then load this script. It reports the
// result code and the current surface size.
//
// Recovered from the 2026-11-13 session; the original file was lost with the
// deleted project folder.

(function () {
  var out = {};
  try {
    var mod = Process.findModuleByName("client.dll");
    if (!mod) {
      send({ error: "client.dll is not loaded" });
      return;
    }
    var base = mod.base;
    out.base = base.toString();

    var dev = base.add(0x10fd04).readPointer();
    out.w = dev.add(0x46b8).readU32();
    out.h = dev.add(0x46bc).readU32();

    var holder = base.add(0x1112f0).readPointer();
    var executor = holder.add(0x94).readPointer();
    var vtable = executor.readPointer();
    var method = vtable.add(0x10).readPointer();

    var call = new NativeFunction(method, "int", ["pointer", "pointer", "int"], "thiscall");
    out.load = call(executor, Memory.allocUtf8String("game_load 0"), 1);
    send(out);
  } catch (e) {
    out.error = e.toString();
    send(out);
  }
})();
