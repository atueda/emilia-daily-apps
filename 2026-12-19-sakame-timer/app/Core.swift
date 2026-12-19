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
    static let writeInterval: TimeInterval = 15    // 状態ファイルは15秒ごとに書き直す
    /// これより古い状態ファイルは「いま」のことではない。
    /// 書き直し4回分（15秒×4＝60秒）待っても新しくならないなら、
    /// スリープか、終了か、落ちたかのどれかで、読む側には区別がつかない。
    /// だから離席（away）と決めつけず、分からない（unknown）にする。
    static let staleAfter: TimeInterval = 60

    /// 読む側から見た在席。active / away は新しいファイルの時だけ言える。
    enum Presence: String, Equatable {
        case active, away, unknown
    }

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
    ///
    /// 状態ファイルの約束（読む側もここに合わせる）:
    /// - 鍵は version / state / session_seconds / idle_seconds / over_50min /
    ///   updated_at の6つ。version は1のまま（鍵は増やしていない）
    /// - state は "active" / "away" / "unknown" のどれか
    /// - 動いている間は writeInterval（15秒）ごとに updated_at を新しくする
    /// - きちんと終了する時は、最後に "unknown" を書いてから終わる
    /// - それでもスリープやクラッシュでは古いファイルが残るので、読む側は
    ///   state をそのまま信じず、必ず interpret で updated_at の古さを見ること
    static func stateJSON(_ r: Reading, updatedAt: Date) -> [String: Any] {
        json(state: r.isAway ? .away : .active,
             sessionSeconds: r.sessionSeconds, idleSeconds: r.idleSeconds,
             overBoundary: r.overBoundary, updatedAt: updatedAt)
    }

    /// 終了の時に書く最後の状態。「止まった」専用の言葉は作らず unknown に寄せる。
    /// 読む側にとって、終了もスリープもクラッシュも「いまは分からない」で同じだから。
    /// 時間の数字も残さない（古い数字をいまのものと読み違えないため）。
    static func unknownJSON(updatedAt: Date) -> [String: Any] {
        json(state: .unknown, sessionSeconds: 0, idleSeconds: 0,
             overBoundary: false, updatedAt: updatedAt)
    }

    private static func json(state: Presence, sessionSeconds: Int, idleSeconds: Int,
                             overBoundary: Bool, updatedAt: Date) -> [String: Any] {
        let f = ISO8601DateFormatter()
        f.timeZone = TimeZone.current
        return [
            "version": 1,
            "state": state.rawValue,
            "session_seconds": sessionSeconds,
            "idle_seconds": idleSeconds,
            "over_50min": overBoundary,
            "updated_at": f.string(from: updatedAt),
        ]
    }

    /// 読む側の判定。ファイルの中身と「いま」だけから決める純粋な関数。
    ///
    /// - updated_at が staleAfter より古ければ、active でも away でも unknown。
    ///   ちょうど staleAfter 秒の時はまだ新しい側に入れる（超えたら古い）
    /// - updated_at が大きく未来（時計がずれている）のも信じずに unknown
    /// - 知らない言葉の state も unknown
    static func interpret(state: String, updatedAt: Date, now: Date,
                          staleAfter threshold: TimeInterval = SakameTracker.staleAfter) -> Presence {
        let age = now.timeIntervalSince(updatedAt)
        guard age <= threshold, age >= -threshold else { return .unknown }
        switch state {
        case "active": return .active
        case "away": return .away
        default: return .unknown
        }
    }

    /// 状態ファイルを読んだ辞書のまま判定する形。
    /// state か updated_at が無い・読めない時は、分からないと言う。
    static func interpret(statusJSON obj: [String: Any], now: Date,
                          staleAfter threshold: TimeInterval = SakameTracker.staleAfter) -> Presence {
        guard let state = obj["state"] as? String,
              let stamp = obj["updated_at"] as? String,
              let updatedAt = ISO8601DateFormatter().date(from: stamp)
        else { return .unknown }
        return interpret(state: state, updatedAt: updatedAt, now: now, staleAfter: threshold)
    }
}
