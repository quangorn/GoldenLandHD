// gl_input.js — виртуальное устройство ввода для Golden Land (Frida).
//
// Зачем: движок читает мышь и клавиатуру через DirectInput, и синтетический
// SendInput до него не доходит (клики по кнопкам интерфейса не срабатывают,
// SendKeys тоже игнорируется). Зато видно, что движок опрашивает
// IDirectInputDevice::GetDeviceState каждый кадр (~200 раз/с), а буферное
// чтение (GetDeviceData) не использует — значит достаточно подмешать биты
// кнопок в буфер устройства.
//
// Как работает:
//   1. Находит vtable IDirectInputDevice в .rdata dinput.dll (14 подряд
//      указателей на код dinput.dll), берёт слот 9 = GetDeviceState.
//   2. Ставит Interceptor на эту функцию; на буферах размером 16
//      (DIMOUSESTATE) подмешивает биты кнопок и (опционально) дельты.
//   3. Отдаёт адрес управляющего блока через send({ctl}) — в нём:
//         +0  u32  левая кнопка (1 = нажата, держится)
//         +4  u32  правая
//         +8  u32  средняя
//         +12 i32  дельта X (кадров), +16 i32 дельта Y
//         +20 u32  счётчик команд: ++ -> одиночный клик левой (3 кадра)
//         +24 u32  нажатий было (для проверки)
//
// Управление из второй сессии (числа условные):
//   var ctl = ptr("0x....");
//   ctl.add(20).writeU32(ctl.add(20).readU32() + 1);   // один клик ЛКМ
//   ctl.writeU32(1);                                   // держать ЛКМ
//   ctl.writeU32(0);                                   // отпустить
//
// Курсор двигать отдельно: движок берёт позицию из GetCursorPos, поэтому
// перед кликом навести системный курсор (tools/measure/input.ps1 -Move).

(function () {
  var di = Process.findModuleByName("dinput.dll");
  if (!di) { send({error: "dinput.dll is not loaded"}); return; }

  // Диапазоны секций ищем по факту: код и .rdata лежат в разных страницах.
  // .rdata — самая большая read-only страница dinput.dll (код обычно больше,
  // поэтому ограничиваем сверху и берём максимум в пределах лимита).
  var ranges = di.enumerateRanges("r--");
  var candidates = [];
  for (var i = 0; i < ranges.length; i++) {
    var r = ranges[i];
    if (r.protection.indexOf("x") >= 0) continue;      // только не-код
    if (r.size >= 0x1000 && r.size <= 0x30000) candidates.push(r);
  }

  function isPtrInModule(p) {
    return p.compare(di.base) >= 0 && p.compare(di.base.add(di.size)) < 0;
  }

  // Кандидат: 14 подряд указателей внутрь модуля; vtable лежит в данных,
  // поэтому перебираем все не-кодовые страницы и берём первый найденный.
  var vt = null;
  for (var c = 0; c < candidates.length && !vt; c++) {
    var lo = candidates[c].base, hi = lo.add(candidates[c].size);
    for (var p = lo; p.compare(hi) < 0; p = p.add(4)) {
      var ok = true;
      for (var k = 0; k < 14; k++) {
        var v;
        try { v = p.add(k * 4).readPointer(); } catch (e) { ok = false; break; }
        if (!isPtrInModule(v)) { ok = false; break; }
      }
      if (ok) { vt = p; break; }
    }
  }
  if (!vt) { send({error: "IDirectInputDevice vtable not found"}); return; }

  var gds = vt.add(9 * 4).readPointer();
  var ctl = Memory.alloc(64);
  for (var z = 0; z < 64; z += 4) ctl.add(z).writeU32(0);

  var injectionCount = 0;
  var lastSeq = 0;
  var pendingLeft = 0;

  Interceptor.attach(gds, {
    onEnter: function (a) {
      this.size = a[1].toInt32();
      this.buf = a[2];
    },
    onLeave: function () {
      if (this.size !== 16 || this.buf.isNull()) return;

      var seq = ctl.add(20).readU32();
      if (seq !== lastSeq) { pendingLeft = 3; lastSeq = seq; }

      var held = ctl.readU32() ? true : false;
      var right = ctl.add(4).readU32() ? true : false;
      var mid = ctl.add(8).readU32() ? true : false;
      var dx = ctl.add(12).readS32(), dy = ctl.add(16).readS32();

      var didSomething = false;
      if (pendingLeft > 0 || held) {
        this.buf.add(12).writeU8(this.buf.add(12).readU8() | 0x80);
        didSomething = true;
      }
      if (pendingLeft > 0) pendingLeft--;
      if (right) { this.buf.add(13).writeU8(this.buf.add(13).readU8() | 0x80); didSomething = true; }
      if (mid)   { this.buf.add(14).writeU8(this.buf.add(14).readU8() | 0x80); didSomething = true; }
      if (dx || dy) {
        this.buf.add(0).writeS32(this.buf.add(0).readS32() + dx);
        this.buf.add(4).writeS32(this.buf.add(4).readS32() + dy);
        didSomething = true;
      }
      if (didSomething) {
        injectionCount++;
        ctl.add(24).writeU32(injectionCount);
      }
    }
  });

  send({ctl: ctl.toString(), vtable: vt.toString(), getDeviceState: gds.toString()});
})();
