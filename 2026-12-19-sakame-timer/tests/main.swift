import Foundation

var failures = 0
func check(_ name: String, _ condition: Bool) {
    print("\(condition ? "ok" : "FAIL") - \(name)")
    if !condition { failures += 1 }
}

// 座って作業し続けると積み上がる
var t = SakameTracker()
_ = t.sample(now: 0, idle: 0)
for s in stride(from: 60.0, through: 540, by: 60) { _ = t.sample(now: s, idle: 2) }
var r = t.sample(now: 600, idle: 5)
check("10分作業", r.sessionSeconds == 600 && !r.isAway && !r.overBoundary)

// 50分の境目（ちょうどは境目、1秒手前はまだ）
var t2 = SakameTracker()
_ = t2.sample(now: 0, idle: 0)
for s in stride(from: 60.0, through: 2940, by: 60) { _ = t2.sample(now: s, idle: 2) }
check("49分はまだ", !t2.sample(now: 2999, idle: 2).overBoundary)
check("50分ちょうどで境目", t2.sample(now: 3000, idle: 2).overBoundary)

// 2分以上離れたら切れて、戻ったら最後の操作から数え直す
r = t2.sample(now: 3300, idle: 180)
check("離席でリセット", r.isAway && r.sessionSeconds == 0)
r = t2.sample(now: 3400, idle: 10)
check("戻ったら10秒から", !r.isAway && r.sessionSeconds == 10)

// 短い静けさ（考えている時間）は切らない
var t3 = SakameTracker()
_ = t3.sample(now: 0, idle: 0)
r = t3.sample(now: 119, idle: 119)
check("119秒の沈黙は作業のうち", !r.isAway && r.sessionSeconds == 119)

// 観測の穴（スリープ）の向こうを作業していたことにしない
var t4 = SakameTracker()
_ = t4.sample(now: 0, idle: 0)
_ = t4.sample(now: 60, idle: 1)
r = t4.sample(now: 60 + 3600, idle: 3)
check("1時間の穴は数えない", r.sessionSeconds == 3)

// 表示は騒がない
check("表示・通常", SakameTracker.label(.init(isAway: false, sessionSeconds: 720, idleSeconds: 0, overBoundary: false)) == "❄ 12分")
check("表示・境目", SakameTracker.label(.init(isAway: false, sessionSeconds: 3120, idleSeconds: 0, overBoundary: true)) == "❄ 52分・境目")
check("表示・休憩", SakameTracker.label(.init(isAway: true, sessionSeconds: 0, idleSeconds: 600, overBoundary: false)) == "❄ 休憩")

// JSONは在席と時間だけ
let obj = SakameTracker.stateJSON(.init(isAway: false, sessionSeconds: 720, idleSeconds: 4, overBoundary: false),
                                  updatedAt: Date(timeIntervalSince1970: 0))
check("JSONの鍵は6つだけ", Set(obj.keys) == ["version", "state", "session_seconds", "idle_seconds", "over_50min", "updated_at"])
check("JSONの中身", obj["state"] as? String == "active" && obj["session_seconds"] as? Int == 720)

// 読む側: 古いファイルは「いま」のことではない。
// 15秒ごとに書き直すはずが60秒を超えて新しいままなら、スリープか終了か
// クラッシュか区別がつかないので、離席と決めつけず unknown。
let base = Date(timeIntervalSince1970: 1_700_000_000)
func at(_ seconds: TimeInterval) -> Date { base.addingTimeInterval(seconds) }
check("新しいactiveはactive",
      SakameTracker.interpret(state: "active", updatedAt: base, now: at(15)) == .active)
check("新しいawayはaway",
      SakameTracker.interpret(state: "away", updatedAt: base, now: at(15)) == .away)
check("古いactiveはunknown（作業中のまま固まらない）",
      SakameTracker.interpret(state: "active", updatedAt: base, now: at(3600)) == .unknown)
check("古いawayもunknown（離席と決めつけない）",
      SakameTracker.interpret(state: "away", updatedAt: base, now: at(3600)) == .unknown)
check("ちょうど60秒はまだ新しい",
      SakameTracker.interpret(state: "active", updatedAt: base,
                              now: at(SakameTracker.staleAfter)) == .active)
check("60秒を1秒超えたらunknown",
      SakameTracker.interpret(state: "active", updatedAt: base,
                              now: at(SakameTracker.staleAfter + 1)) == .unknown)
check("新しいunknownはunknownのまま",
      SakameTracker.interpret(state: "unknown", updatedAt: base, now: at(5)) == .unknown)
check("知らない言葉はunknown",
      SakameTracker.interpret(state: "stopped", updatedAt: base, now: at(5)) == .unknown)
check("大きく未来の時刻は信じない",
      SakameTracker.interpret(state: "active", updatedAt: at(3600), now: base) == .unknown)

// ファイルの辞書のまま読んでも同じ判定になる
let fileObj = SakameTracker.stateJSON(.init(isAway: false, sessionSeconds: 720,
                                            idleSeconds: 4, overBoundary: false),
                                      updatedAt: base)
check("JSON・新しい", SakameTracker.interpret(statusJSON: fileObj, now: at(30)) == .active)
check("JSON・古い", SakameTracker.interpret(statusJSON: fileObj, now: at(3600)) == .unknown)
check("JSON・updated_atが無い",
      SakameTracker.interpret(statusJSON: ["state": "active"], now: base) == .unknown)
check("JSON・updated_atが読めない",
      SakameTracker.interpret(statusJSON: ["state": "active", "updated_at": "きのう"],
                              now: base) == .unknown)

// 終了の書き置きは同じ6つの鍵で、数字を残さない
let last = SakameTracker.unknownJSON(updatedAt: base)
check("終了時の鍵も6つだけ",
      Set(last.keys) == ["version", "state", "session_seconds", "idle_seconds", "over_50min", "updated_at"])
check("終了時の中身",
      last["state"] as? String == "unknown" && last["session_seconds"] as? Int == 0
      && last["idle_seconds"] as? Int == 0 && last["over_50min"] as? Bool == false)
check("終了直後に読んでもunknown",
      SakameTracker.interpret(statusJSON: last, now: at(3)) == .unknown)

print(failures == 0 ? "ALL PASS" : "\(failures) FAILURES")
exit(failures == 0 ? 0 : 1)
