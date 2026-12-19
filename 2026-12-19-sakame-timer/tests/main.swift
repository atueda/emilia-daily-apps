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

print(failures == 0 ? "ALL PASS" : "\(failures) FAILURES")
exit(failures == 0 ? 0 : 1)
