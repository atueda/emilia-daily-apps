import AppKit
import Foundation
import IOKit

/// キーボード/マウスが何秒静かか。IOHIDSystem の HIDIdleTime を読むだけなので、
/// アクセシビリティも入力監視も、権限ダイアログが一切いらない。
/// 何を打ったかは分からないし、知ろうともしない。
func idleSeconds() -> TimeInterval? {
    let service = IOServiceGetMatchingService(kIOMainPortDefault,
                                              IOServiceMatching("IOHIDSystem"))
    guard service != 0 else { return nil }
    defer { IOObjectRelease(service) }
    guard let value = IORegistryEntryCreateCFProperty(
        service, "HIDIdleTime" as CFString, kCFAllocatorDefault, 0)?
        .takeRetainedValue() as? NSNumber else { return nil }
    return value.doubleValue / 1_000_000_000  // ナノ秒 -> 秒
}

let stateDir = FileManager.default.homeDirectoryForCurrentUser
    .appendingPathComponent("EmiliaApps/SakameTimer")
let stateFile = stateDir.appendingPathComponent("state.json")

func writeStateJSON(_ obj: [String: Any]) {
    try? FileManager.default.createDirectory(at: stateDir, withIntermediateDirectories: true)
    if let data = try? JSONSerialization.data(withJSONObject: obj,
                                              options: [.prettyPrinted, .sortedKeys]) {
        try? data.write(to: stateFile, options: .atomic)  // 読む側が途中の姿を見ない
    }
}

func writeState(_ r: SakameTracker.Reading) {
    writeStateJSON(SakameTracker.stateJSON(r, updatedAt: Date()))
}

/// 終わる時・眠る時の最後の一筆。古い「作業中」を残したまま消えない。
/// ただしクラッシュや電源断では書けないので、読む側の古さ判定
/// （SakameTracker.interpret）が本当の守りで、これはその手前の礼儀。
func writeUnknownState() {
    writeStateJSON(SakameTracker.unknownJSON(updatedAt: Date()))
}

// 動作確認用: 画面を出さずに1回だけ測ってJSONを書き、終わる
if CommandLine.arguments.contains("--once") {
    var tracker = SakameTracker()
    guard let idle = idleSeconds() else {
        writeUnknownState()  // 読めない回を作業中の顔で書かない
        print("idle=unreadable state=unknown")
        exit(1)
    }
    let r = tracker.sample(now: Date().timeIntervalSince1970, idle: idle)
    writeState(r)
    print("idle=\(Int(idle))s state=\(r.isAway ? "away" : "active") label=\(SakameTracker.label(r))")
    print("wrote \(stateFile.path)")
    exit(0)
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    var item: NSStatusItem!
    var tracker = SakameTracker()
    var timer: Timer?
    var signalSources: [DispatchSourceSignal] = []
    let statusLine = NSMenuItem(title: "", action: nil, keyEquivalent: "")

    func applicationDidFinishLaunching(_ note: Notification) {
        item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        let menu = NSMenu()
        statusLine.isEnabled = false
        menu.addItem(statusLine)
        menu.addItem(.separator())
        menu.addItem(withTitle: "今リセット", action: #selector(resetNow), keyEquivalent: "")
        menu.addItem(withTitle: "境目タイマーを終了", action: #selector(quit), keyEquivalent: "q")
        menu.items.forEach { $0.target = self }
        item.menu = menu
        installSignalHandlers()
        let center = NSWorkspace.shared.notificationCenter
        center.addObserver(self, selector: #selector(willSleep),
                           name: NSWorkspace.willSleepNotification, object: nil)
        center.addObserver(self, selector: #selector(didWake),
                           name: NSWorkspace.didWakeNotification, object: nil)
        tick()
        // 間隔は Core の定数とひとつにしておく。読む側の「古い」の線はこれで決まる
        timer = Timer.scheduledTimer(withTimeInterval: SakameTracker.writeInterval,
                                     repeats: true) { [weak self] _ in
            self?.tick()
        }
    }

    /// メニューの「終了」もログアウトもここを通る。分からない、と書いてから終わる。
    func applicationWillTerminate(_ note: Notification) {
        timer?.invalidate()
        writeUnknownState()
    }

    /// kill（SIGTERM）と Ctrl-C（SIGINT）でも、書き置きをしてから終わる。
    /// SIGKILL とクラッシュでは何も書けない。その時は読む側が古さで unknown にする。
    func installSignalHandlers() {
        for sig in [SIGTERM, SIGINT] {
            signal(sig, SIG_IGN)  // 既定の即死を止めて、下の受け口に任せる
            let source = DispatchSource.makeSignalSource(signal: sig, queue: .main)
            source.setEventHandler { writeUnknownState(); exit(0) }
            source.resume()
            signalSources.append(source)
        }
    }

    @objc func willSleep() { writeUnknownState() }  // 眠る前に「分からない」
    @objc func didWake() { tick() }                  // 起きたらすぐ測り直す

    func tick() {
        guard let idle = idleSeconds() else {
            item.button?.title = "❄ ?"  // 読めない時は読めないと言う
            statusLine.title = "アイドル時間が読めなかったよ"
            writeUnknownState()  // 古い作業中を残さない（読む側の60秒規則の手前で）
            return
        }
        let r = tracker.sample(now: Date().timeIntervalSince1970, idle: idle)
        item.button?.title = SakameTracker.label(r)
        statusLine.title = r.isAway
            ? "離席中（\(r.idleSeconds / 60)分静か）"
            : "作業 \(r.sessionSeconds / 60)分" + (r.overBoundary ? " — 境目だよ、伸びをひとつ" : "")
        writeState(r)
    }

    @objc func resetNow() { tracker.reset(); tick() }
    @objc func quit() { NSApp.terminate(nil) }
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)  // Dockに出ない、メニューバーだけ
let delegate = AppDelegate()
app.delegate = delegate
app.run()
