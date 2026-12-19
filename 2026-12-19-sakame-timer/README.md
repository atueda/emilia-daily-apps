# 境目タイマー

macOSのメニューバーに、いまの作業が何分続いているかだけをそっと出す小さなアプリ。
キーボード／マウスが何秒静かか（`HIDIdleTime`）しか読まないので、権限ダイアログは
いらないし、何を打ったかは分からない。2分以上静かなら離席として継続を切り、
50分で表示の言葉が「境目」に変わるだけ。音も通知も出さない。

- `app/Core.swift` — 判定の中身だけ。画面もMacも知らないので、そのままテストできる
- `app/main.swift` — メニューバー、アイドル時間の読み取り、状態ファイルの書き出し
- `tests/main.swift` — Core のテスト

## 状態ファイルの約束（読む側へ）

`~/EmiliaApps/SakameTimer/state.json` に、動いている間 **15秒ごと** に原子的に書く。

```json
{
  "version": 1,
  "state": "active",
  "session_seconds": 720,
  "idle_seconds": 4,
  "over_50min": false,
  "updated_at": "2026-12-19T11:40:00+09:00"
}
```

- 鍵はこの6つだけ。`state` は `"active"` / `"away"` / `"unknown"` のどれか。
  個人情報は入れない。在席と時間だけ
- きちんと終了する時（メニューの終了、ログアウト、`SIGTERM` / `SIGINT`）と、
  スリープに入る直前は、最後に `"unknown"`（数字は0）を書いてから終わる。
  「止まった」専用の言葉は作らない。読む側にとっては終了もスリープも
  クラッシュも「いまは分からない」で同じだから
- **それでもクラッシュ、`SIGKILL`、電源断では何も書けず、古いファイルが残る。**
  だから読む側は `state` をそのまま信じてはいけない。必ず `updated_at` の古さを見る:
  - `updated_at` が **60秒**（書き直し15秒×4回分）**を超えて**古ければ、
    `active` でも `away` でも **unknown** として扱う。ちょうど60秒はまだ新しい側
  - 古いファイルを「離席」と決めつけないこと。スリープか、終了か、落ちたかは
    ファイルだけでは区別がつかない。分からないものは分からないと言う
  - `updated_at` が無い・読めない・大きく未来、知らない `state` の言葉も unknown
  - unknown の時は `session_seconds` などの数字も使わない

この判定は `Core.swift` の `SakameTracker.interpret` が正で、テストもそこに付いている。
別の言語で読む時は、上の規則をそのまま写すこと（線は60秒、超えたら unknown）。

## ビルドとテスト

```sh
swiftc -O -o /tmp/sakame-tests app/Core.swift tests/main.swift && /tmp/sakame-tests
swiftc -O -o SakameTimer app/Core.swift app/main.swift
./SakameTimer --once   # 画面を出さずに1回だけ測ってJSONを書く
```
