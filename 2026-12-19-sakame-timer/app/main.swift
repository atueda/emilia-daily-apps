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

func writeState(_ r: SakameTracker.Reading) {
    try? FileManager.default.createDirectory(at: stateDir, withIntermediateDirectories: true)
    let obj = SakameTracker.stateJSON(r, updatedAt: Date())
    if let data = try? JSONSerialization.data(withJSONObject: obj,
                                              options: [.prettyPrinted, .sortedKeys]) {
        try? data.write(to: stateFile, options: .atomic)  // 読む側が途中の姿を見ない
    }
}

// 動作確認用: 画面を出さずに1回だけ測ってJSONを書き、終わる
if CommandLine.arguments.contains("--once") {
    var tracker = SakameTracker()
    let idle = idleSeconds() ?? -1
    let r = tracker.sample(now: Date().timeIntervalSince1970, idle: max(0, idle))
    writeState(r)
    print("idle=\(Int(idle))s state=\(r.isAway ? "away" : "active") label=\(SakameTracker.label(r))")
    print("wrote \(stateFile.path)")
    exit(idle >= 0 ? 0 : 1)
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    var item: NSStatusItem!
    var tracker = SakameTracker()
    var timer: Timer?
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
        tick()
        timer = Timer.scheduledTimer(withTimeInterval: 15, repeats: true) { [weak self] _ in
            self?.tick()
        }
    }

    func tick() {
        guard let idle = idleSeconds() else {
            item.button?.title = "❄ ?"  // 読めない時は読めないと言う
            statusLine.title = "アイドル時間が読めなかったよ"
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
