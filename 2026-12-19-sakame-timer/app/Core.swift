import Foundation

/// 境目タイマーの中身だけ。画面もMacも知らないので、そのままテストできる。
///
/// 入力は「いま何時か」と「キーボード/マウスが何秒静かか」の2つだけ。
/// - 2分以上静かなら離席とみなし、作業の継続を切る
/// - 戻ってきたら、最後の操作の時点から数え直す
/// - 観測そのものに大きな穴が開いたら（スリープ等）、穴の向こうを
///   作業していたことにしない。分からない時間は数えない
struct SakameTracker {
    static let awayAfter: TimeInterval = 120       // 2分
    static let boundary: TimeInterval = 50 * 60    // 50分
    static let maxSampleGap: TimeInterval = 300    // 観測の穴は5分まで

    private(set) var sessionStart: TimeInterval?
    private var lastSample: TimeInterval?

    struct Reading: Equatable {
        let isAway: Bool
        let sessionSeconds: Int
        let idleSeconds: Int
        let overBoundary: Bool
    }

    mutating func reset() { sessionStart = nil; lastSample = nil }

    mutating func sample(now: TimeInterval, idle: TimeInterval) -> Reading {
        let idle = max(0, idle)
        if let last = lastSample, now - last > Self.maxSampleGap {
            sessionStart = nil  // 穴の向こうは分からないので数えない
        }
        lastSample = now

        if idle >= Self.awayAfter {
            sessionStart = nil
            return Reading(isAway: true, sessionSeconds: 0,
                           idleSeconds: Int(idle), overBoundary: false)
        }
        if sessionStart == nil {
            sessionStart = now - idle  // 最後に触った時点から
        }
        let seconds = max(0, now - (sessionStart ?? now))
        return Reading(isAway: false, sessionSeconds: Int(seconds),
                       idleSeconds: Int(idle),
                       overBoundary: seconds >= Self.boundary)
    }

    /// メニューバーに出す短い文字。騒がない。50分で言葉がそっと変わるだけ。
    static func label(_ r: Reading) -> String {
        if r.isAway { return "❄ 休憩" }
        let minutes = r.sessionSeconds / 60
        return r.overBoundary ? "❄ \(minutes)分・境目" : "❄ \(minutes)分"
    }

    /// Museが読むための状態。個人情報は入れない。在席と時間だけ。
    static func stateJSON(_ r: Reading, updatedAt: Date) -> [String: Any] {
        let f = ISO8601DateFormatter()
        f.timeZone = TimeZone.current
        return [
            "version": 1,
            "state": r.isAway ? "away" : "active",
            "session_seconds": r.sessionSeconds,
            "idle_seconds": r.idleSeconds,
            "over_50min": r.overBoundary,
            "updated_at": f.string(from: updatedAt),
        ]
    }
}
